# Tracker Steward

Tracker Steward is a small automated helper that keeps track of what the tracker hasn't recorded yet. It reads the tracker's own data and turns gaps into GitHub issues that people can act on. **It never changes the data.** Every item asks a person to check an official source, and any change still goes through a pull request with a source link and review.

It's `scripts/steward.py` (Python standard library only), run by `.github/workflows/steward.yml`.

## What it does

**A. Meeting date watch (daily).** When the next meeting in `data/meta.json` has passed (three hours after it starts, the same moment the site switches to "Date to come"), or no date is set, the Steward opens one issue: *Next meeting date needed*, labeled `needs-verification`. The issue says the date may not have been announced yet, or may have been announced and not yet added. It links the council's meetings page and asks for a date only once an official source lists one. When a pull request updates the date, the issue closes automatically.

**C. Open items digest (weekly, Mondays).** One issue, *Open items in the tracker's records*, keeps two kinds of gaps apart:

- **Not recorded in the tracker.** The tracker doesn't have it, but it may already be published:
  - final vote totals for resolutions listed as passed
  - results for resolutions recorded as not yet voted on
  - NYC Public Schools responses
  - plain-language summaries (work for the tracker only)
- **Not published, according to the tracker's records:** vote totals were published but individual votes weren't. Nothing to do unless they're published later.

It also lists open meeting-date issues.

"Not recorded" never means "not published". The digest describes gaps in **the tracker's records** and doesn't comment on the council, NYC Public Schools or any resolution.

## Keeping noise down

- **One issue per need.** Each issue carries a hidden marker. The Steward finds its own issues by that marker and never opens a second one for the same thing.
- **People stay in charge.** If a person closes a Steward issue, it isn't reopened, and no new one opens for the same need while that need continues.
- **Old issues don't hide new needs.** A closed issue only stands for the need it was opened for. Once that need is met (for example, an upcoming date is added), the Steward adds a hidden note to the issue, so the next time a date is needed it opens a new issue. Each passed meeting date is a separate need. If a person closes the digest, a new digest opens only when an item appears that the closed one didn't list.
- **No notification noise.** The digest is edited in place at most once a week, and only when the list actually changes. Edits and hidden notes don't send notifications. A run with nothing new makes no changes at all.
- **Nobody is assigned.** Issues are left unassigned so anyone can pick them up.
- **No duplicates on errors.** If it can't read the existing issues, it creates nothing.

## Modes

| Mode | What happens | Permission needed |
|---|---|---|
| `report` (current) | Reads the data and existing issues, then writes what it *would* do to the workflow's job summary. Makes no changes. | `issues: read` |
| `apply` | Opens, edits and closes the issues described above. | `issues: write` |

The workflow runs in **report mode only**. The meeting watch runs daily (11:23 UTC) and the digest weekly (Mondays, 11:47 UTC). Running it by hand from the Actions tab, or on a pull request that changes the Steward, runs both. Apply mode is a separate change that needs the maintainer's approval.

Run it yourself (report only):

```
python3 scripts/steward.py                 # both functions
python3 scripts/steward.py --only digest   # one function
```

Without a GitHub token it can't see existing issues, so it reports that it would create nothing.

## Turning it off

Actions tab → *Tracker Steward* → **Disable workflow**. Nothing else depends on it.
