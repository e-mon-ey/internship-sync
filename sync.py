"""
Sync Simplify's Summer 2027 internship list into Eric's Notion "Opportunity Tracker".

- Adds new, open, matching roles as "To research" (with Posted date, link, location).
- Updates "Still open" on rows it added before, and moves them to "Closed" when
  Simplify marks them inactive (only if you haven't started on them yet).

Needs two environment variables (set as GitHub Actions secrets):
  NOTION_TOKEN        - your Notion integration's secret
  NOTION_DATABASE_ID  - the Opportunity Tracker database id
"""

import datetime as dt
import os
import re
import sys

import requests

LISTINGS_URL = (
    "https://raw.githubusercontent.com/SimplifyJobs/Summer2027-Internships/"
    "dev/.github/scripts/listings.json"
)
TERM = "Summer 2027"

# ---- Your rules (edit freely) -------------------------------------------------
# Roles at these companies arrive with Priority = "High". Everything else arrives
# with Priority blank, so it shows up in the "Inbox (new, unrated)" view for you to rate.
HIGH_PRIORITY_COMPANIES = [
    c.strip() for c in os.environ.get("PRIORITY_COMPANIES", "").split(",") if c.strip()
]  # comma-separated list, kept in the PRIORITY_COMPANIES GitHub secret
# Roles at these companies are never added.
SKIP_COMPANIES = []

# Fit score (1-5) rules. Each role starts from its lane's base score, then gets bonuses.
FIT_BASE = {
    "Product (PM)": 3, "Hardware / EPM": 3, "Experience & themed": 3,
    "BizOps & strategy": 3, "Data & analytics": 2,
}
FIT_BONUS_WORDS = (  # +1 if the title or company mentions any of these
    r"aviation|aerospace|airline|rail|transport|mobility|autonomous|vehicle|drone|"
    r"theme park|ride|entertainment|experience|creative|design|hardware|robot|"
    r"outdoor|ski|travel|\bai\b|operations|strategy"
)
FIT_BONUS_PLACES = r"\b(UT|CO|MT|ID|WY)\b|Salt Lake|Denver|Boulder|Bozeman|Park City|Remote"  # +1
# A HIGH_PRIORITY_COMPANIES match adds +2. Scores are capped at 5.
# -------------------------------------------------------------------------------
MAX_NEW_PER_RUN = 25
MAX_AGE_DAYS = 21  # only add roles posted in the last 3 weeks

NOTION_TOKEN = os.environ["NOTION_TOKEN"]
DATABASE_ID = os.environ["NOTION_DATABASE_ID"]
HEADERS = {
    "Authorization": f"Bearer {NOTION_TOKEN}",
    "Notion-Version": "2022-06-28",
    "Content-Type": "application/json",
}

# Titles we want, by lane (first match wins).
LANES = [
    ("Hardware / EPM", r"program manag|hardware product|technical program|\bepm\b|\btpm\b"),
    ("Product (PM)", r"product manag|\bapm\b|product owner|product intern|product strategy"),
    ("BizOps & strategy", r"strategy|operations|bizops|business analyst|merchandis|supply chain|planning|go-to-market|\bgtm\b|consult"),
    ("Data & analytics", r"data analyst|analytics|business intelligence|insights"),
    ("Experience & themed", r"creative|experience|guest|ride|show"),
]
EXCLUDE = r"machine learning|research (intern|scientist)|data scientist|software engineer|developer|\bswe\b|phd|mba|master'?s|security engineer|firmware"
US_STATES = set(
    "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV "
    "NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split()
)
# Lanes in priority order: when there are more matches than MAX_NEW_PER_RUN, these win.
LANE_PRIORITY = {name: i for i, (name, _) in enumerate(LANES)}


def notion(method, path, **kw):
    r = requests.request(method, f"https://api.notion.com/v1/{path}", headers=HEADERS, timeout=60, **kw)
    if r.status_code >= 300:
        print("Notion error", r.status_code, r.text[:500], file=sys.stderr)
        r.raise_for_status()
    return r.json()


def existing_rows():
    """Map Simplify ID -> (page id, status); collect known links and company+role pairs."""
    by_id, links, cursor = {}, set(), None
    while True:
        body = {"page_size": 100}
        if cursor:
            body["start_cursor"] = cursor
        data = notion("POST", f"databases/{DATABASE_ID}/query", json=body)
        for page in data["results"]:
            props = page["properties"]
            sid = "".join(t["plain_text"] for t in props.get("Simplify ID", {}).get("rich_text", []))
            status = (props.get("Status", {}).get("status") or {}).get("name")
            link = props.get("Link", {}).get("url")
            if sid:
                by_id[sid] = (page["id"], status, props.get("Fit", {}).get("number"))
            if link:
                links.add(link.split("?")[0])
            company = "".join(t["plain_text"] for t in props.get("Company", {}).get("rich_text", []))
            role = "".join(t["plain_text"] for t in props.get("Role", {}).get("title", []))
            links.add(pair_key(company, role))
        if not data.get("has_more"):
            return by_id, links
        cursor = data["next_cursor"]


def pair_key(company, role):
    """Company + role, normalised, so the same job from two sources isn't added twice."""
    return "pair:" + re.sub(r"[^a-z0-9]", "", f"{company}|{role}".lower())


def matches(company, names):
    return any(re.search(rf"\b{re.escape(n)}\b", company, re.I) for n in names)


def lane_for(title):
    t = title.lower()
    if re.search(EXCLUDE, t):
        return None
    for lane, pattern in LANES:
        if re.search(pattern, t):
            return lane
    return None


def fit_score(job, lane):
    title, company = job.get("title", ""), job.get("company_name", "")
    places = ", ".join(job.get("locations") or [])
    score = FIT_BASE.get(lane, 2)
    if re.search(FIT_BONUS_WORDS, f"{title} {company}", re.I):
        score += 1
    if re.search(FIT_BONUS_PLACES, places, re.I):
        score += 1
    if matches(company, HIGH_PRIORITY_COMPANIES):
        score += 2
    return max(1, min(5, score))


def is_us(locations):
    for loc in locations:
        loc = (loc or "").strip()
        low = loc.lower()
        if "canada" in low or "uk" in low.split(", ")[-1:]:
            continue
        if "remote" in low and ("us" in low or "usa" in low or "united states" in low or low == "remote"):
            return True
        parts = [p.strip() for p in loc.split(",")]
        if len(parts) >= 2 and parts[1].upper() in US_STATES:
            return True
    return False


def text(value):
    return {"rich_text": [{"text": {"content": value[:1900]}}]}


def main():
    listings = requests.get(LISTINGS_URL, timeout=60).json()
    by_id, links = existing_rows()
    cutoff = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=MAX_AGE_DAYS)
    added = closed = 0

    # Newest first, then PM / program management / strategy ahead of analytics.
    listings.sort(key=lambda j: (-(j.get("date_posted") or 0)))
    listings.sort(key=lambda j: LANE_PRIORITY.get(lane_for(j.get("title", "")) or "", 99))

    for job in listings:
        if TERM not in (job.get("terms") or []) or not job.get("is_visible", True):
            continue
        sid = job["id"]

        # Keep rows we added before in sync with Simplify's open/closed flag.
        if sid in by_id:
            page_id, status, fit = by_id[sid]
            props = {"Still open": {"checkbox": bool(job.get("active"))}}
            if fit is None and lane_for(job.get("title", "")):
                props["Fit"] = {"number": fit_score(job, lane_for(job["title"]))}
            if not job.get("active") and status in ("To research", "Ready to apply"):
                props["Status"] = {"status": {"name": "Closed"}}
                closed += 1
            notion("PATCH", f"pages/{page_id}", json={"properties": props})
            continue

        if not job.get("active") or added >= MAX_NEW_PER_RUN:
            continue
        posted = dt.datetime.fromtimestamp(job.get("date_posted", 0), dt.timezone.utc)
        if posted < cutoff:
            continue
        lane = lane_for(job.get("title", ""))
        if not lane or not is_us(job.get("locations") or []):
            continue
        company = job.get("company_name", "")
        if matches(company, SKIP_COMPANIES):
            continue
        if (job.get("url") or "").split("?")[0] in links or pair_key(company, job["title"]) in links:
            continue

        props = {
            "Role": {"title": [{"text": {"content": job["title"][:200]}}]},
            "Company": text(job.get("company_name", "")),
            "Status": {"status": {"name": "To research"}},
            "Type": {"select": {"name": "Internship"}},
            "Lane": {"select": {"name": lane}},
            "Source": {"select": {"name": "Simplify"}},
            "Posted": {"date": {"start": posted.date().isoformat()}},
            "Location": text(", ".join(job.get("locations") or [])),
            "Simplify ID": text(sid),
            "Still open": {"checkbox": True},
            "Fit": {"number": fit_score(job, lane)},
        }
        if job.get("url"):
            props["Link"] = {"url": job["url"]}
        if matches(company, HIGH_PRIORITY_COMPANIES):
            props["Priority"] = {"select": {"name": "High"}}
        links.add(pair_key(company, job["title"]))
        notion("POST", "pages", json={"parent": {"database_id": DATABASE_ID}, "properties": props})
        added += 1

    print(f"Added {added} new roles, marked {closed} closed.")


if __name__ == "__main__":
    main()
