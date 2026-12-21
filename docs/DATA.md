# Data guide

Everything the site shows comes from the files in `data/`. This guide describes each file, the values it allows and the checks every change must pass. If you're adding or correcting data, read [CONTRIBUTING.md](../CONTRIBUTING.md) first for the sourcing rules.

## Files at a glance

| File | Edited by hand? | What it holds |
|---|---|---|
| `resolutions.csv` | Yes | One row per resolution: date, title, topic, grade level, result, vote totals |
| `votes.csv` | Yes | One row per resolution: each member's vote |
| `members.csv` | Yes | One row per council member: name, role, seat, committees |
| `resolution-details.json` | Yes | Plain-language summaries of published resolutions |
| `meta.json` | Yes | Next meeting, last-updated date, footer links |
| `schools.csv` | **No**, generated | District 2 schools for the School map |
| `map-shapes.json` | **No**, generated | District and borough outlines for the School map |

Generated files are rebuilt only by `python3 scripts/build-map-data.py`, about once a year. Don't edit them by hand; fix the script or the source data instead.

## `resolutions.csv`

Columns, in this order: `number,date,title,category,subcategory,grade_level,result,yes,no,abstain,absent,notes`

| Column | Rule |
|---|---|
| `number` | The council's resolution number. Whole number, unique, rows in ascending order. Gaps are allowed when the council's records skip a number; say so in `notes` (see #305). |
| `date` | Date of the vote, `YYYY-MM-DD`, a real calendar date. |
| `title` | A short, neutral, plain-English description of what the resolution asks for. See [Writing neutrally](#writing-neutrally). |
| `category` | Exactly one of: `Admissions & Enrollment`, `Academics & Programs`, `Equity & Inclusion`, `Health & Safety`, `Operations & Facilities`, `Governance & Admin` |
| `subcategory` | Free text, but reuse an existing one when it fits. A subcategory appears as a "thread" on the Trends tab once it has two or more resolutions. |
| `grade_level` | Exactly one of: `All grades`, `Elementary (K–5)`, `Middle school`, `High school`, `Middle & high school`, `Council & parent leadership` (note the en dash in `K–5`) |
| `result` | Exactly one of: `Passed`, `Failed`, `Passed (tally pending)`, `Pending` |
| `yes`, `no`, `abstain`, `absent` | Whole numbers when the result is `Passed` or `Failed`. **Leave all four blank** when the result is `Passed (tally pending)` or `Pending`. |
| `notes` | Optional. Facts only, such as a re-vote, a rescinded resolution or a gap in the records. |

**Counting rules**

- `absent` counts members marked `Excused`. Members marked `Not seated` weren't on the council yet and aren't counted anywhere.
- `yes + no + abstain + absent` can't exceed 12, the number of voting seats.
- Passing takes **7 yes votes**, a majority of the 12 voting seats, not just more yes than no. So `result` is `Passed` exactly when `yes` is 7 or more, and `Failed` when it's 6 or fewer.

## `votes.csv`

Columns: `number`, then one column per member, named with the member's `key` from `members.csv`.

- Exactly one row for each row in `resolutions.csv`, with the same numbers in the same order.
- Each cell is exactly one of: `Yes`, `No`, `Abstain`, `Excused`, `Not seated`, `Not posted`.
- Use `Not posted` when the council published totals but not how each member voted. A row can be all `Not posted` (see #305–#313).
- When a row has any value other than `Not posted`, the counts must match the totals in `resolutions.csv`: `Yes` = `yes`, `No` = `no`, `Abstain` = `abstain`, `Excused` = `absent`.

## `members.csv`

Columns: `key,name,officer_role,seat,committees,liaison_schools,notes`

- `key` is unique and matches a column in `votes.csv`. Every `votes.csv` member column has a `members.csv` row, and the other way round.
- Record members only in their public role, as published by the council. Use `Not identified` or `Not published` rather than guessing.
- Never add contact details, photos or anything about a member's private life.

## `resolution-details.json`

An object keyed by resolution number (as a string). Each entry has:

| Field | Rule |
|---|---|
| `summary` | Required. One or two sentences on what the resolution does, written from the council's own resolution document. |
| `points` | Required. A list of short strings: the resolution's main asks, in the document's order. |
| `doc` | Optional. Google Drive file ID of the council's published resolution document (linked from [cecd2.net/passed-resolutions](https://www.cecd2.net/passed-resolutions)). |
| `resp` | Optional. Google Drive file ID of the NYC Public Schools response, when one is published. |

- Every key must be a number that exists in `resolutions.csv`.
- Only published resolutions get an entry. Failed resolutions aren't published, so they have none.
- Summaries **leave out member names and votes**; those live in `votes.csv`.

## `meta.json`

| Field | Rule |
|---|---|
| `last_updated` | `YYYY-MM-DD`, the day the data last changed. Shown in the site footer. |
| `next_meeting.label` | The meeting's title as the council publishes it. |
| `next_meeting.date` | Exactly `Weekday, Month D, YYYY · H:MM AM` or `PM`, for example `Wednesday, January 20, 2027 · 6:30 PM`. The weekday must match the date. The countdown and the timeline's "Next meeting" pin read this as New York time. |
| `next_meeting.place` | As published by the council. |
| `next_meeting.zoom` | Link as published by the council. |
| `next_meeting.note` | Optional. Facts only. |
| `speaker_signup`, `links[].url` | `https://` or `mailto:` links. |

Only enter a meeting date that an official CECD2 source lists (cecd2.net or an official council notice). If sources disagree, don't pick one: leave the previous value and open an issue labeled `needs-verification`.

## Writing neutrally

The tracker records what the council did. It doesn't judge it.

- Describe what a resolution **asks for or does**, using the council's own terms where they're clear: "Affirms…", "Calls on NYCPS to…", "Rescinds #248".
- No adjectives that judge (*controversial*, *common-sense*, *harmful*, *landmark*), no guesses about motives and no outside commentary.
- Treat every topic the same way, whichever side of a debate a resolution is on.
- Plain English: short sentences, everyday words, acronyms spelled out on first use where it helps.

## Validation checklist

Every change to `data/` must pass these checks. Until an automated check is added, reviewers check them by hand.

**Structure**
1. Every CSV has exactly the header shown above, is UTF-8 and parses cleanly. Existing files use Windows (CRLF) line endings; either kind is accepted.
2. JSON files parse.

**`resolutions.csv`**
3. `number` is a unique whole number, rows ascending.
4. `date` is a valid `YYYY-MM-DD` date.
5. `category`, `grade_level` and `result` use only the allowed values.
6. Tallies are whole numbers for `Passed`/`Failed` and blank for `Passed (tally pending)`/`Pending`.
7. `yes + no + abstain + absent` ≤ 12.
8. `Passed` ⇔ `yes` ≥ 7; `Failed` ⇔ `yes` ≤ 6.

**`votes.csv` and `members.csv`**
9. Same resolution numbers, in the same order, as `resolutions.csv`.
10. Member columns match `members.csv` keys exactly; keys are unique.
11. Every vote uses an allowed value.
12. Unless a row is all `Not posted`, its counts match the totals (rule above).

**`resolution-details.json`**
13. Every key is a resolution number in `resolutions.csv` whose result isn't `Failed`.
14. Every entry has a non-empty `summary` and a non-empty list of `points`.
15. No entry contains a council member's full name.

**`meta.json`**
16. `last_updated` is a valid `YYYY-MM-DD` date.
17. `next_meeting.date` matches the required format and its weekday matches its date.
18. Links are `https://` or `mailto:`.

**Generated files**
19. `schools.csv` and `map-shapes.json` change only together with a run of `scripts/build-map-data.py`, and the PR says so.

**Every data PR, checked by the reviewer**
20. Each new or changed fact links to an official source (see [CONTRIBUTING.md](../CONTRIBUTING.md#accepted-sources)).
21. New titles, notes and summaries follow [Writing neutrally](#writing-neutrally).
