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

- `absent` counts members marked `Absent`. Members marked `Recused (conflict of interest)` or `Not seated` aren't counted anywhere. (`Not seated` members weren't on the council yet.)
- `yes + no + abstain + absent` can't exceed 12, the number of voting seats.
- Passing takes **7 yes votes**, a majority of the 12 voting seats, not just more yes than no. So `result` is `Passed` exactly when `yes` is 7 or more, and `Failed` when it's 6 or fewer.

## `votes.csv`

Columns: `number`, then one column per member, named with the member's `key` from `members.csv`.

- Exactly one row for each row in `resolutions.csv`, with the same numbers in the same order.
- Each cell is exactly one of: `Yes`, `No`, `Abstain`, `Absent`, `Recused (conflict of interest)`, `Not seated`, `Not posted`, `Conflicting records`.
- Use `Absent` when the council's vote record lists the member as absent, or under a combined "Absent/Excused" heading. The tracker doesn't record whether an absence was excused: vote records don't say, so the tracker doesn't infer it. (A meeting's roll call in the minutes may.)
- Use `Recused (conflict of interest)` only when the council's record says the member didn't vote because of a conflict of interest, and quote the record's wording in `notes` (see #311). A recusal isn't an abstention or an absence, and it counts toward no total.
- Use `Conflicting records` when official records disagree about how a member voted. It counts toward no total, and the resolution's `notes` must say what each record shows (see [Discrepancies and gaps](#discrepancies-and-gaps)).
- Use `Not posted` when the council published totals but not how each member voted. A row can be all `Not posted` (see #305–#313).
- When every member's vote is posted, the counts must match the totals in `resolutions.csv`: `Yes` = `yes`, `No` = `no`, `Abstain` = `abstain`, `Absent` = `absent`.
- When only some members' votes are posted (the rest `Not posted`), the counts can be lower than the totals but never higher.
- While the result is `Passed (tally pending)` or `Pending`, there are no totals to compare, so member votes aren't checked against them. If member votes are recorded for such a resolution, the check adds a note asking whether the totals can now be filled in.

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
| `doc` | Optional. Google Drive file ID of the council's published resolution document (linked from [cecd2.net/passed-resolutions](https://www.cecd2.net/passed-resolutions)): just the long code between `/d/` and `/view` in the link, not the whole link. |
| `resp` | Optional. Google Drive file ID of the NYC Public Schools response. Leave it blank (`""`) until a response is published; the site then shows "NYCPS response pending". |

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

## Source hierarchy

When sources differ, they're weighed in this order, most authoritative first:

1. **Final, formally approved official records**, such as minutes that state "Approved by the Council on …", or a resolution document marked as passed with its vote.
2. **Official documents whose approval status is unconfirmed**, such as council or NYC Public Schools documents that don't say whether they're final.
3. **Draft records**, such as minutes marked "DRAFT". Always labeled provisional in `notes` when used.
4. **Secondary or independently recorded information**, such as a meeting video watched by a contributor, or notes taken at a meeting. It can point to an official record but isn't cited in place of one (see [CONTRIBUTING](../CONTRIBUTING.md#accepted-sources)).
5. **Undocumented historical entries**: values already in the tracker whose source wasn't recorded.

- **A higher source corrects a lower one:** update the published data to the higher source, cite it in `notes`, and log the old and new values in [CORRECTIONS.md](CORRECTIONS.md).
- **Sources at the same level conflict**, especially two official records (levels 1 and 2): don't choose. Keep and disclose the discrepancy as described below, until an authoritative clarification is published.

## Discrepancies and gaps

A standing rule for everyone, including the maintainer: **discrepancies, unclear voting statuses and missing source documents are stated openly, never settled by assumption.**

- **Official records disagree** (for example a resolution document and the minutes, or two parts of one document): record what each says in `notes`, with where it says it. Don't choose one. Mark the affected members `Conflicting records`. Change the record only when an authoritative clarification is published, and cite it.
- **A status is unclear** (absent or excused? abstained or didn't vote?): use the wording of the record. Don't upgrade, downgrade or reinterpret it. If the record doesn't say, the tracker doesn't either.
- **No source document is linked** for a fact: say in `notes` where the fact comes from (for example "Votes from the council's approved minutes of …"). If the source can't be identified, say that instead.
- **Provisional and approved records are different.** Draft minutes can point to a fact, but cite the approved version. If only a draft exists, say so in `notes`.
- **Every correction leaves an audit trail.** When published data changes because a better source was found, add an entry to [CORRECTIONS.md](CORRECTIONS.md) with the date, the record, the old and new values, the source of each and its level in the [source hierarchy](#source-hierarchy), and the pull request. Git history keeps the full detail; the log makes it easy to find.
- Every recorded fact should be traceable to an official record, and the tracker's notes describe records, not opinions about them.

## Validation checklist

Every change to `data/` must pass these checks. `scripts/validate_data.py` runs them automatically on every pull request (see [Automatic checks](#automatic-checks)); you can also run it yourself.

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
11. Every vote uses an allowed value, and any `Conflicting records` vote is explained in the resolution's notes.
12. Member votes agree with the totals: exactly when all are known, never more than the totals when some are `Not posted` or `Conflicting records`, and not compared while the tally is pending.

**`resolution-details.json`**
13. Every key is a resolution number in `resolutions.csv` whose result isn't `Failed`.
14. Every entry has a non-empty `summary` and a non-empty list of `points`; `doc` and `resp`, when filled in, are Drive file IDs, not full links.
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

## Automatic checks

`scripts/validate_data.py` checks rules 1–18 and 21 against the files, and rules 19–20 against a pull request. It needs only Python 3, with nothing to install:

```
python3 scripts/validate_data.py --rules
```

It reports three kinds of finding, so a missing source is never confused with broken data:

| Kind | Rules | Meaning | Blocks merging? |
|---|---|---|---|
| **Data problem** | 1–18 | The data breaks a rule, so the site could show something wrong. | Yes, in the **Data checks** check |
| **Source needed** | 20 | A data file changed, but the pull request description has no link to an official source. The data may be fine. | Yes, in the separate **Source links** check. Add a link to the description and it runs again. |
| **For the reviewer** | 12, 14, 16–19, 21 | Not an error: a note for a person, such as a meeting date that has passed, a generated file that changed, or a word that may not be neutral. | No |

Information the council hasn't published yet is never an error: blank totals while a result is `Passed (tally pending)` or `Pending`, `Not posted` member votes, a blank `resp`, or no next meeting date (the site then shows "Date to come").

The wording check (rule 21) looks for words that often judge rather than describe, like *controversial* or *common-sense*. It only adds a note, because the council's own wording may use them. A reviewer still reads every title and summary.

Source links count when they point to cecd2.net, schools.nyc.gov, NYC Open Data (data.cityofnewyork.us or opendata.cityofnewyork.us), Google Drive or Docs (where the council posts minutes and resolutions), or YouTube (meeting videos). The check confirms that a link exists. The reviewer confirms it supports the change.

To run the tests for the checker itself: `python3 -m unittest discover -s tests -v`
