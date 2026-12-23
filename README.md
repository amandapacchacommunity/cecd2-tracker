# CEC District 2 Resolution Tracker

<a href="https://amandapacchacommunity.github.io/resume2026/portfolio.html"><img src="assets/amanda-paccha-mark.svg" alt="Amanda Paccha logo" width="24" height="24" align="absmiddle"></a> by [Amanda Paccha](https://amandapacchacommunity.github.io/resume2026/portfolio.html). See more of my work in the [portfolio](https://amandapacchacommunity.github.io/resume2026/portfolio.html).

An independent tracker of resolutions and votes by Manhattan's Community Education Council District 2 (CECD2), with notes on which grade levels each resolution covers.

It's a single web page (`index.html`) that reads its data from the CSV files in `data/`. To update the site, edit the data files; you don't need to touch the page.

**Live site:** https://amandapacchacommunity.github.io/cecd2-tracker/

**Found a mistake or have something to add?** Corrections and verified public data are welcome. See [Contributing](#contributing).

## Turn on the website (one time)

1. In this repo on GitHub, go to **Settings → Pages**.
2. Under **Build and deployment**, set **Source** to *Deploy from a branch*, pick **main** and **/ (root)**, then click **Save**.
3. After a minute or two, the site is live at `https://amandapacchacommunity.github.io/cecd2-tracker/`.

## Monthly update (about 20 minutes)

After each council meeting, once the minutes are posted:

1. **`data/resolutions.csv`**: add one row per new resolution. Fill in the number, date (`YYYY-MM-DD`), a plain-English title, category, subcategory, grade level, result, and the yes/no/abstain/absent totals. `absent` counts members marked `Absent`; leave all four totals blank while the tally is pending.
2. **`data/votes.csv`**: add one row per resolution with each member's vote: `Yes`, `No`, `Abstain`, `Absent`, `Recused (conflict of interest)`, `Not seated` or `Not posted`.
3. **`data/meta.json`**: update the next meeting and `last_updated`. Keep the date in the form `Tuesday, December 15, 2026 · 6:30 PM`: the countdown and the timeline's "Next meeting" pin read it (as New York time). Use only a date an official CECD2 source lists, such as the council's [meetings page](https://www.cecd2.net/meetings).
4. Check the change against the [validation checklist](docs/DATA.md#validation-checklist).
5. Make the changes as a pull request (see below), with a link to the official source for each change in its description, for example the minutes or [cecd2.net/passed-resolutions](https://www.cecd2.net/passed-resolutions). Merge it once the **Data checks** and **Source links** checks pass.

The School year tab, which is the landing page (a timeline of the school year with every resolution on the day it was voted on, a "today" marker and the next meeting) and the Trends tab (topics over time, vote margins and topic threads) update on their own from these same files. If someone has the page open when you commit a new resolution, the School year tab shows a "Refresh to see them" note within a few minutes. A subcategory shows up as a "thread" once it has two or more resolutions.

### School map

The School map tab shows the District 2 schools the council covers: public elementary, middle and K–8 schools, plus 6–12 schools for their middle grades. It reads `data/schools.csv` and `data/map-shapes.json`. Both are built from public NYC Open Data by `scripts/build-map-data.py`. Run it about once a year, when new School Quality Reports come out:

```
python3 scripts/build-map-data.py
```

You can edit these files right on GitHub: open the file, click the pencil icon and make the change. Then choose **Create a new branch for this commit and start a pull request** (GitHub may call it **Propose changes**) rather than committing to `main`. On the pull request page, add your source links to the description. The two automatic checks run within a minute; when both pass, click **Merge pull request**. The site refreshes on its own within a few minutes of the merge. Every update then has a public record of what changed and where it came from.

### Allowed values

| Column | Values |
|---|---|
| `category` | Admissions & Enrollment, Academics & Programs, Equity & Inclusion, Health & Safety, Operations & Facilities, Governance & Admin |
| `grade_level` | All grades, Elementary (K–5), Middle school, High school, Middle & high school, Council & parent leadership |
| `result` | Passed, Failed, Passed (tally pending), Pending |

Subcategories are free text. Reuse existing ones where they fit, for example *Gifted & Talented*, *Literacy*, *Phones & screens*, *Immigration* or *Class size*.

The [data guide](docs/DATA.md) describes every file and column, the counting rules (passing takes 7 yes votes of 12 seats) and the full validation checklist every data change must pass.

## Handy links to share

- Resolutions that apply to elementary grades (all-grades plus elementary-specific): `…/cecd2-tracker/?grade=elementary`
- A single resolution: `…/cecd2-tracker/#309`
- The school map: `…/cecd2-tracker/#school-map`
- The school-year view: `…/cecd2-tracker/#school-year` (add `?year=2025-26` for an earlier year)

## Sources

- [cecd2.net](https://www.cecd2.net/): passed resolutions, members, voting results, [meeting schedule](https://www.cecd2.net/meetings)
- `data/resolution-details.json`: plain-language summaries of each published resolution, written from the council's own resolution documents (linked from [cecd2.net/passed-resolutions](https://www.cecd2.net/passed-resolutions)). They leave out member names and votes. Failed resolutions aren't published, so they have no summary.
- [Council minutes, 2026–27](https://drive.google.com/drive/folders/1Nmkp57h4DTiYmljJLd9XRcPnNfSxxOXs)
- [Meeting videos](https://www.youtube.com/CECDistrict2)

## Contributing

You don't need to code to help. The most useful contributions are corrections and verified public data.

- **Spotted a mistake?** Open a [data correction](https://github.com/amandapacchacommunity/cecd2-tracker/issues/new?template=1-data-correction.yml) with a link to the official record.
- **Have new data?** Open a [new resolution data](https://github.com/amandapacchacommunity/cecd2-tracker/issues/new?template=2-new-resolution.yml) issue, or send a pull request.
- **Website problem or idea?** Open an [issue](https://github.com/amandapacchacommunity/cecd2-tracker/issues/new/choose).
- **Looking for something to do?** The [Tracker Steward](docs/STEWARD.md) reports information the tracker hasn't recorded yet, such as final tallies. Each item needs an official source before it's added.

Every fact needs an official source: cecd2.net, the council's minutes or resolution documents, meeting videos, schools.nyc.gov or NYC Open Data. Please read [CONTRIBUTING.md](CONTRIBUTING.md) and the [Code of Conduct](CODE_OF_CONDUCT.md) first. Security problems go to [SECURITY.md](SECURITY.md), not a public issue.

## Independence

This is an independent project, not an organization. It isn't affiliated with, endorsed by or run on behalf of CEC District 2, NYC Public Schools, any school, PTA or parent association, or any city or state agency, and it takes no positions on resolutions. It's not an official record, so check the council's own minutes and voting results before citing anything.

## License

- **Code** (the website and scripts): [MIT License](LICENSE)
- **Original summaries and data curation** by Amanda Paccha: [CC BY 4.0](LICENSE-DATA.txt)
- **Not covered:** the council's documents, minutes and videos, NYC Open Data, and the Amanda Paccha name, logo and badge

See [LICENSING.md](LICENSING.md) for exactly what each license covers and how to credit the project.
