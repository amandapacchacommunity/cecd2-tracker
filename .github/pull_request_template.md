## What this changes

<!-- One or two sentences. Link the issue it fixes, if there is one: "Fixes #12". -->

## Kind of change

- [ ] Data: new resolution, votes or summary
- [ ] Data: correction
- [ ] Next meeting details (`meta.json`)
- [ ] Website or code
- [ ] Documentation

## Sources (required for data changes)

<!-- One official link per changed fact: cecd2.net, council minutes or resolution documents, a meeting video with timestamp, schools.nyc.gov or NYC Open Data. The "Source links" check looks for at least one such link here; links inside this hidden note don't count. -->

-

## Checklist

**Data changes**
- [ ] Every new or changed fact has an official source listed above.
- [ ] I followed the [data guide](https://github.com/amandapacchacommunity/cecd2-tracker/blob/main/docs/DATA.md): allowed values, `YYYY-MM-DD` dates, and tallies blank for "tally pending".
- [ ] `resolutions.csv` and `votes.csv` still have the same resolution numbers, and the totals match the members' votes (unless they're all `Not posted`).
- [ ] Titles, notes and summaries are neutral and factual, and summaries leave out member names and votes.
- [ ] I didn't edit `schools.csv` or `map-shapes.json` by hand.
- [ ] I updated `last_updated` in `meta.json`.
- [ ] The **Data checks** pass (or I ran `python3 scripts/validate_data.py` myself).

**Website or code changes**
- [ ] I tested locally (`python3 -m http.server`) on the tabs I changed, in light and dark mode, and on a narrow screen.
- [ ] Keyboard and screen reader access still work, and nothing relies on color alone.
- [ ] I bumped the `?v=` version on any changed script in `index.html`.
- [ ] No new dependencies, tracking or third-party scripts (or I discussed them in an issue first).

**Everyone**
- [ ] No personal information about students, families, staff or other contributors.
- [ ] I agree my contribution is licensed as described in [LICENSING.md](https://github.com/amandapacchacommunity/cecd2-tracker/blob/main/LICENSING.md).
