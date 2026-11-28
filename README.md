# Internship sync: Simplify to Notion

Every morning, this adds new Summer 2027 PM, program management, strategy/ops and analytics
internships from Simplify's GitHub list to your Notion **Opportunity Tracker**. It also marks
the ones it added as closed when Simplify does.

## One-time setup (about 10 minutes)

1. **Make a Notion integration.** Go to notion.so/my-integrations, click *New integration*,
   name it "Internship sync" and copy its secret. Keep it private.
2. **Share the tracker with it.** Open Opportunity Tracker in Notion, click **...**, choose
   *Connections*, and add "Internship sync".
3. **Make a private GitHub repo** (e.g. `internship-sync`) and upload `sync.py` and the
   `.github/workflows/sync.yml` file, keeping that folder path.
4. **Add two secrets.** In the repo, go to *Settings*, then *Secrets and variables*, then *Actions*:
   - `NOTION_TOKEN`: the secret from step 1
   - `NOTION_DATABASE_ID`: `4264fbc0034781e8b90fdb1cd808ed65`
5. **Test it.** Open the *Actions* tab, choose *Sync internships to Notion*, and click *Run workflow*.

## Tuning
- `MAX_AGE_DAYS` and `MAX_NEW_PER_RUN` in `sync.py` set how far back to look and how many roles
  to add per run.
- The `LANES` patterns decide which job titles count for each lane. Add words such as
  "aviation" or "theme" to catch more.
- For Summer 2028, change `TERM` and `LISTINGS_URL` to the Summer 2028 repo once Simplify
  publishes it (usually around mid-2027).
