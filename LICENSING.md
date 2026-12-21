# Licensing

This repository holds three kinds of material, under different terms. This page explains which is which. It's a plain-language summary, not legal advice; the license files themselves govern.

## 1. Code: MIT License

The website and scripts written for this project are licensed under the [MIT License](LICENSE), copyright Amanda Paccha:

- `index.html`, `year.js`, `trends.js`, `map.js`
- `scripts/`
- the project's own documentation and templates (`README.md`, `CONTRIBUTING.md`, `docs/`, `.github/`), except where a file says otherwise

## 2. Original writing and data curation: CC BY 4.0

Amanda Paccha's original summaries and data curation are licensed under the [Creative Commons Attribution 4.0 International License](LICENSE-DATA.txt) (CC BY 4.0). This covers:

- the plain-language summaries and key points in `data/resolution-details.json`
- the plain-English titles, notes and the category, subcategory and grade-level classifications in `data/resolutions.csv`
- the selection, arrangement and structure of `data/resolutions.csv`, `data/votes.csv`, `data/members.csv` and `data/meta.json`

The facts themselves (resolution numbers, dates, results, vote counts, who holds which seat) are public record. Nobody owns them, and this license doesn't claim them.

**How to credit:** "CEC District 2 Resolution Tracker by Amanda Paccha, licensed under CC BY 4.0, https://github.com/amandapacchacommunity/cecd2-tracker". Say if you changed anything.

## 3. Not covered by either license

These belong to others, or are reserved, and **are not licensed by this project**:

| Material | Owner and terms |
|---|---|
| Resolution documents, NYCPS responses, minutes and meeting videos linked from the site (for example, the Google Drive files referenced by `doc` and `resp` in `data/resolution-details.json`) | CEC District 2, NYC Public Schools or their authors. The site only links to them. |
| Content of cecd2.net and schools.nyc.gov | Their publishers |
| `data/schools.csv` and `data/map-shapes.json`, built by `scripts/build-map-data.py` from NYC Open Data | Derived from City of New York datasets and subject to the [NYC Open Data Terms of Use](https://opendata.cityofnewyork.us/overview/#termsofuse). The project claims no rights in the underlying data. |
| The Amanda Paccha name, logo (`assets/amanda-paccha-mark.svg`) and "by Amanda Paccha" badge | All rights reserved. They identify the author and aren't licensed for reuse, even when you reuse the code. Please remove them from a fork or copy. |

## Contributions

By contributing, you agree that your contribution is licensed under the same terms as the part of the project it changes: MIT for code and documentation, CC BY 4.0 for summaries and data curation. See [CONTRIBUTING.md](CONTRIBUTING.md).
