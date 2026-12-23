# Data corrections log

Every change to published data that corrects an earlier value is recorded here, so anyone can see what changed, why, and on what source. Additions (a new resolution, a tally the council has now published) aren't corrections and aren't listed. Git history has the full detail of each change.

Source levels refer to the [source hierarchy](DATA.md#source-hierarchy): 1 is a final, formally approved official record, and 5 is an undocumented historical entry.

## Corrections

### 2026-12-22 · #287 vote corrected to the approved minutes

| | Before | After |
|---|---|---|
| Result and totals | Failed, 4–6–0, 2 absent | Failed, 5–5–0, 2 absent |
| Tal Maisel Shay | No | Yes |
| Source | None documented (level 5). The value has been in the tracker since it was first published (commit `ae00657`, 2026-12-03). | Approved minutes of the Oct 22, 2025 meeting (level 1): "Failed 5-5-0", with Maisel Shay under "Yes". The minutes state "Approved by the Council on November 19, 2025". [Minutes](https://drive.google.com/file/d/1SjF4HKUgcSiZHjTkllBR_6vU2K_14IpF/view) |

- **History:** the conflict was found on 2026-12-22 while checking vote records. PR #12 first flagged it, with Maisel Shay marked `Conflicting records` and the earlier totals kept. The maintainer then confirmed the approved minutes as the authoritative source.
- **Unchanged:** the result is "Failed" either way, because 5 yes is below the 7 needed to pass.
- **Pull request:** #14

### 2026-12-22 · "Excused" relabeled "Absent" (18 resolutions)

| | Before | After |
|---|---|---|
| Members who didn't vote | `Excused` | `Absent` |
| Source | The tracker's own label (level 5) | Council resolution documents ("Absent") and approved minutes ("Absent/Excused") (level 1) |

- **What changed:** the wording only. The same members, totals and results.
- **Why:** the council's vote records don't say whether an absence was excused.
- **Pull request:** #12

## Open discrepancies (not corrected)

These are disclosed in the data and left unresolved until an authoritative clarification is published.

- **#286:** the council's resolution document contradicts itself. Its header says 10–0–0 with 2 absent; its voting record lists Erin Khar and Sabena Serinese as abstaining and "Absent: None". The approved Oct 22, 2025 minutes give 10–0–0, with Khar under "Absent/Excused" and Serinese's row blank. Both members are marked `Conflicting records`, and the published tally is kept. Flagged in PR #12.
