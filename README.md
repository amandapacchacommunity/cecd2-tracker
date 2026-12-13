# CEC District 2 Resolution Tracker

<a href="https://amandapacchacommunity.github.io/resume2026/portfolio.html"><img src="assets/amanda-paccha-mark.svg" alt="Amanda Paccha logo" width="24" height="24" align="absmiddle"></a> by [Amanda Paccha](https://amandapacchacommunity.github.io/resume2026/portfolio.html). See more of my work in the [portfolio](https://amandapacchacommunity.github.io/resume2026/portfolio.html).

An independent tracker of resolutions and votes by Manhattan's Community Education Council District 2 (CECD2), with notes on which grade levels each resolution covers.

It's a single web page (`index.html`) that reads its data from the CSV files in `data/`. To update the site, edit the data files; you don't need to touch the page.

## Turn on the website (one time)

1. In this repo on GitHub, go to **Settings → Pages**.
2. Under **Build and deployment**, set **Source** to *Deploy from a branch*, pick **main** and **/ (root)**, then click **Save**.
3. After a minute or two, the site is live at `https://amandapacchacommunity.github.io/cecd2-tracker/`.

## Monthly update (about 20 minutes)

After each council meeting, once the minutes are posted:

1. **`data/resolutions.csv`**: add one row per new resolution. Fill in the number, date (`YYYY-MM-DD`), a plain-English title, category, subcategory, grade level, result, and the yes/no/abstain/absent totals.
2. **`data/votes.csv`**: add one row per resolution with each member's vote: `Yes`, `No`, `Abstain`, `Excused`, `Not seated` or `Not posted`.
3. **`data/meta.json`**: update the next meeting and `last_updated`. Keep the date in the form `Tuesday, December 15, 2026 · 6:30 PM`: the countdown and the timeline's "Next meeting" pin read it (as New York time).

The School year tab, which is the landing page (a timeline of the school year with every resolution on the day it was voted on, a "today" marker and the next meeting) and the Trends tab (topics over time, vote margins and topic threads) update on their own from these same files. If someone has the page open when you commit a new resolution, the School year tab shows a "Refresh to see them" note within a few minutes. A subcategory shows up as a "thread" once it has two or more resolutions.

### School map

The School map tab shows the District 2 schools the council covers: public elementary, middle and K–8 schools, plus 6–12 schools for their middle grades. It reads `data/schools.csv` and `data/map-shapes.json`. Both are built from public NYC Open Data by `scripts/build-map-data.py`. Run it about once a year, when new School Quality Reports come out:

```
python3 scripts/build-map-data.py
```

You can edit these files right on GitHub: open the file, click the pencil icon, make the change, then click **Commit changes**. The site refreshes on its own within a few minutes.

### Allowed values

| Column | Values |
|---|---|
| `category` | Admissions & Enrollment, Academics & Programs, Equity & Inclusion, Health & Safety, Operations & Facilities, Governance & Admin |
| `grade_level` | All grades, Elementary (K–5), Middle school, High school, Middle & high school, Council & parent leadership |
| `result` | Passed, Failed, Passed (tally pending), Pending |

Subcategories are free text. Reuse existing ones where they fit, for example *Gifted & Talented*, *Literacy*, *Phones & screens*, *Immigration* or *Class size*.

## Handy links to share

- Resolutions that apply to elementary grades (all-grades plus elementary-specific): `…/cecd2-tracker/?grade=elementary`
- A single resolution: `…/cecd2-tracker/#309`
- The school map: `…/cecd2-tracker/#school-map`
- The school-year view: `…/cecd2-tracker/#school-year` (add `?year=2025-26` for an earlier year)

## Sources

- [cecd2.net](https://www.cecd2.net/): passed resolutions, members, voting results
- `data/resolution-details.json`: plain-language summaries of each published resolution, written from the council's own resolution documents (linked from [cecd2.net/passed-resolutions](https://www.cecd2.net/passed-resolutions)). They leave out member names and votes. Failed resolutions aren't published, so they have no summary.
- [Council minutes, 2026–27](https://drive.google.com/drive/folders/1Nmkp57h4DTiYmljJLd9XRcPnNfSxxOXs)
- [Meeting videos](https://www.youtube.com/CECDistrict2)

## Independence

This is an independent project, not an organization. It isn't affiliated with, endorsed by or run on behalf of CEC District 2, NYC Public Schools, any school, PTA or parent association, or any city or state agency, and it takes no positions on resolutions. It's not an official record, so check the council's own minutes and voting results before citing anything.
