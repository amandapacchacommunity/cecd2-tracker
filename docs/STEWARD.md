# Tracker Steward

Tracker Steward is a small automated helper that keeps track of what the tracker is waiting for. It reads the tracker's own data and turns gaps into GitHub issues that people can act on. **It never changes the data.** Every item asks a person to check an official source, and any change still goes through a pull request with a source link and review.

It's `scripts/steward.py` (Python standard library only), run by `.github/workflows/steward.yml`.

## What it does

**A. Meeting date watch.** When the next meeting in `data/meta.json` has passed (three hours after it starts, the same moment the site switches to "Date to come"), or no date is set, the Steward opens one issue: *Next meeting date needed*, labeled `needs-verification`. The issue links the council's meetings page and asks for a date only once an official source lists one. When a pull request updates the date, the issue closes automatically.

**C. Open items digest.** One issue, *What the tracker is waiting for*, lists:

- resolutions listed as passed whose final tally isn't recorded yet
- resolutions not yet voted on
- passed resolutions with no NYC Public Schools response recorded
- passed resolutions without a plain-language summary
- resolutions with totals but no individual votes posted (for information)
- open meeting-date issues

The digest describes gaps in **the tracker's records**. It doesn't comment on the council, NYC Public Schools or any resolution.

## Keeping noise down

- **One issue per need.** Each issue carries a hidden marker. The Steward finds its own issues by that marker and never opens a second one for the same thing.
- **People stay in charge.** If a person closes a Steward issue, it isn't reopened or recreated for the same meeting date or digest.
- **No notification noise.** The digest is edited in place, and only when the list actually changes. Edits don't send notifications. A run with nothing new makes no changes at all.
- **Nobody is assigned.** Issues are left unassigned so anyone can pick them up.
- **No duplicates on errors.** If it can't read the existing issues, it creates nothing.

## Modes

| Mode | What happens | Permission needed |
|---|---|---|
| `report` (current) | Reads the data and existing issues, then writes what it *would* do to the workflow's job summary. Makes no changes. | `issues: read` |
| `apply` | Opens, edits and closes the issues described above. | `issues: write` |

The workflow runs in **report mode only**: daily, on demand from the Actions tab, and on pull requests that change the Steward. Apply mode is a separate change that needs the maintainer's approval.

Run it yourself (report only):

```
python3 scripts/steward.py
```

Without a GitHub token it can't see existing issues, so it reports that it would create nothing.

## Turning it off

Actions tab → *Tracker Steward* → **Disable workflow**. Nothing else depends on it.
