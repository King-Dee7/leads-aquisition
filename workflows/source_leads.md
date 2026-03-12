# Workflow: Source Leads

## Objective
Find target prospects matching your ICP and write them to the Google Sheets "Leads" tab, ready for email verification.

## How It Works
Apollo's free plan gives you full access to their web UI for searching and exporting leads — the API search is paid-only. So the flow is:
1. Search on Apollo (or any other source) using the web UI
2. Export as CSV
3. Run the import script to push leads into Google Sheets

## Step 1: Find Leads

### Option A: Apollo Web UI (recommended)
1. Go to [app.apollo.io](https://app.apollo.io) and log in
2. Go to **Search > People**
3. Apply your ICP filters:
   - **Job Titles**: Owner, Founder, CEO, Practice Owner, Studio Owner
   - **# Employees**: 1-20 (small businesses feel the pain most)
   - **Location**: United States (or wherever you're targeting)
   - **Industry**: Beauty & Wellness / Health & Medical / Real Estate / Home Services / etc.
4. Click **Export** (top right) and download as CSV
5. Move the CSV into `.tmp/` (e.g. `.tmp/apollo_export.csv`)

### Option B: Niche Databases (higher quality)
Use AI to find pre-filtered directories for your niche:
- Ask Claude: "What are the top membership directories or association databases for [industry]?"
- Examples: local chamber of commerce websites, Yelp/Google Maps exports, industry association member lists
- Export or copy to a CSV with columns: First Name, Last Name, Company, Title, Email

### Option C: LinkedIn
- Use LinkedIn's people search with filters (title, industry, company size)
- Manually copy leads into a CSV or paste directly into the sheet

## Step 2: Import to Google Sheets

```bash
python tools/apollo_search.py --csv .tmp/apollo_export.csv
```

The script handles Apollo's default column names automatically. For CSVs from other sources, make sure the columns are named: `First Name`, `Last Name`, `Company`, `Title`, `Email` (case-insensitive, extras are ignored).

## Expected Output
- New rows added to the "Leads" sheet
- Columns populated: First Name, Last Name, Company, Title, Email
- Email Status, Icebreaker, Draft columns left blank (filled by later tools)

## Quality Tips
- Target 1-20 employee companies — solo operators and small teams feel manual process pain most
- Prioritize decision-makers (Owner, Founder) — they can say yes without approval chains
- Niche databases and Apollo's filtered exports beat generic searches for reply rates
- Aim for at least 200 leads per batch before running verification

## Edge Cases
- CSV has wrong column names: rename headers to match expected names before importing
- Many leads missing emails: normal — the verify step will catch these, and you can enrich separately
- Duplicate leads: check the sheet before importing a second batch from the same source
