# internship-sync

A little script that pulls new internships from Simplify's Summer 2027 list on GitHub into my Notion job tracker every morning. New ones show up in Notion already sorted and scored, and the ones that close get marked closed.

It runs on GitHub Actions once a day (about 7:17 AM Eastern), and you can also kick it off by hand from the Actions tab.

## What it does
Each run:

1. **Grabs the listings.** It downloads Simplify's `listings.json` straight from their [Summer2027-Internships](https://github.com/SimplifyJobs/Summer2027-Internships) repo (a plain GET to `raw.githubusercontent.com`, no API key needed).
2. **Reads what's already in Notion.** It queries my Opportunity Tracker database through the Notion API (`POST /v1/databases/{id}/query`, paging 100 at a time) so it knows what it's added before.
3. **Filters.** A role only gets added if it's open, posted in the last 21 days, in the US (or US remote), and its title fits one of my "lanes": Product (PM), Hardware / EPM, BizOps & strategy, Data & analytics, or Experience & themed. Stuff like SWE, ML research, data scientist, PhD and MBA roles gets skipped.
4. **Checks for duplicates.** It compares the job link and a cleaned up company + role name against everything in the tracker, so if I already added the same job from somewhere else it doesn't show up twice.
5. **Scores fit from 1 to 5.** Each lane has a base score, then it gets +1 for words I care about (aviation, theme park, hardware, outdoor, design and so on), +1 for places I'd want to live (Utah, Colorado, Montana, remote...), and +2 if it's one of the companies on my priority list. Those also get Priority = High.
6. **Adds new rows** with `POST /v1/pages`: role, company, location, posted date, link, lane, fit, status "To research". It caps at 25 new roles a run, PM and program management first.
7. **Keeps old rows in sync** with `PATCH /v1/pages/{id}`: updates "Still open", and if Simplify marks a role closed and I haven't started on it yet, it moves it to Closed. Anything I'm already working on, it leaves alone.

## Files
- [`sync.py`](sync.py): everything. The settings I tweak most are at the top (fit rules, lanes, `MAX_NEW_PER_RUN`, `MAX_AGE_DAYS`). My priority companies list lives in a GitHub secret so it isn't public.
- [`.github/workflows/sync.yml`](.github/workflows/sync.yml): the daily schedule.

## Setting it up yourself
You'll need a Notion database with matching properties (Role, Company, Status, Type, Lane, Source, Posted, Location, Link, Simplify ID, Still open, Fit, Priority). Then:

1. Make a Notion integration at notion.so/my-integrations and copy its secret.
2. Open your database in Notion, go to **...** > *Connections*, and add the integration.
3. Fork this repo. In *Settings* > *Secrets and variables* > *Actions*, add:
   - `NOTION_TOKEN`: the integration secret
   - `NOTION_DATABASE_ID`: your database's ID (it's in the database URL)
   - `PRIORITY_COMPANIES` (optional): a comma-separated list of companies you care most about, like `Adobe, Figma, Apple`
4. Go to the *Actions* tab, pick *Sync internships to Notion*, and hit *Run workflow* to test it.

For Summer 2028, change `TERM` and `LISTINGS_URL` once Simplify puts up the new repo (usually around mid-2027).

## Tech
Python, requests, Notion API, GitHub Actions, Simplify's public internship data.
