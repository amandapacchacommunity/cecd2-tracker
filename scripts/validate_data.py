"""Check the tracker's data files against the rules in docs/DATA.md.

Run from the repository root:

    python3 scripts/validate_data.py                 # check the data
    python3 scripts/validate_data.py --rules         # also list every rule and whether it passed

Pull request checks (run by .github/workflows/validate-data.yml) add:

    --changed-files FILE   list of files the pull request changes, one per line
    --pr-body-file FILE    the pull request description
    --check data|sources   which group of findings decides the exit code
    --github               also print GitHub annotations and a job summary

Findings come in three kinds, so a missing source is never confused with broken data:

    problem   the data breaks a rule and the site may show something wrong (rules 1-18).
              Must be fixed.
    source    the change doesn't link an official source (rule 20). Must be fixed by
              adding a link to the pull request description; the data itself is fine.
    review    something a person should look at, such as a generated file that changed
              (rule 19) or a word that may not be neutral (rule 21). Never blocks a change.

Exit code: 0 if the selected check found nothing that must be fixed, 1 if it did,
2 if the script couldn't run (for example, a missing folder).

Only the Python standard library is used, so there is nothing to install.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import io
import json
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

# ---------------------------------------------------------------- rules

RULES: dict[int, str] = {
    1: "Every CSV file has the expected columns, is UTF-8 and reads cleanly",
    2: "JSON files can be read",
    3: "Resolution numbers are unique whole numbers, in ascending order",
    4: "Resolution dates are real dates written YYYY-MM-DD",
    5: "Category, grade level and result use only the allowed values",
    6: "Vote totals are whole numbers for Passed/Failed, and blank for pending results",
    7: "Yes + no + abstain + absent is 12 or less",
    8: "Passed means 7 or more yes votes; Failed means 6 or fewer",
    9: "votes.csv has the same resolutions, in the same order, as resolutions.csv",
    10: "Member columns in votes.csv match the keys in members.csv, and keys are unique",
    11: "Every member's vote uses an allowed value",
    12: "Members' votes agree with the vote totals",
    13: "Every summary belongs to a resolution that exists and didn't fail",
    14: "Every summary has a summary sentence and a list of points",
    15: "Summaries don't name council members",
    16: "last_updated is a real date written YYYY-MM-DD",
    17: "The next meeting date has the right format, and its weekday matches the date",
    18: "Links are https:// or mailto: links",
    19: "Generated map files change only by running scripts/build-map-data.py",
    20: "Every data change links an official source",
    21: "Titles, notes and summaries are written neutrally",
}
DATA_RULES = range(1, 19)  # rules a "problem" can come from

SEATS = 12
PASS_THRESHOLD = 7

CATEGORIES = ["Admissions & Enrollment", "Academics & Programs", "Equity & Inclusion",
              "Health & Safety", "Operations & Facilities", "Governance & Admin"]
GRADE_LEVELS = ["All grades", "Elementary (K–5)", "Middle school", "High school",
                "Middle & high school", "Council & parent leadership"]
RESULTS_WITH_TALLY = ["Passed", "Failed"]
RESULTS_WITHOUT_TALLY = ["Passed (tally pending)", "Pending"]
RESULTS = RESULTS_WITH_TALLY + RESULTS_WITHOUT_TALLY
VOTES = ["Yes", "No", "Abstain", "Absent", "Recused (conflict of interest)", "Not seated", "Not posted", "Conflicting records"]
# Values that mean "this member's vote isn't known": the totals can be higher than the members counted.
UNKNOWN_VOTES = ["Not posted", "Conflicting records"]
TALLY_COLUMNS = ["yes", "no", "abstain", "absent"]
# Which member vote counts toward which total. "Recused (conflict of interest)", "Not seated", "Not posted" and
# "Conflicting records" count toward none. A recusal is not an abstention or an absence.
VOTE_TO_TOTAL = {"Yes": "yes", "No": "no", "Abstain": "abstain", "Absent": "absent"}

HEADERS = {
    "resolutions.csv": ["number", "date", "title", "category", "subcategory", "grade_level",
                        "result", "yes", "no", "abstain", "absent", "notes"],
    "members.csv": ["key", "name", "officer_role", "seat", "committees", "liaison_schools", "notes"],
    "schools.csv": ["dbn", "name", "type", "number", "grades", "grade_count", "address",
                    "neighborhood", "enrollment", "building", "lat", "lon"],
}
GENERATED = ["schools.csv", "map-shapes.json"]
HAND_EDITED = ["resolutions.csv", "votes.csv", "members.csv", "resolution-details.json", "meta.json"]

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]
MEETING_DATE = re.compile(
    r"(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday), (" + "|".join(MONTHS) +
    r") ([1-9]|[12][0-9]|3[01]), (\d{4}) · ([1-9]|1[0-2]):([0-5][0-9]) (AM|PM)")
EXAMPLE_MEETING_DATE = "Wednesday, January 20, 2027 · 6:30 PM"
DRIVE_ID = re.compile(r"[A-Za-z0-9_-]{20,}")

# Official sources (CONTRIBUTING.md, "Accepted sources"). Google Drive is where the council
# posts minutes and resolution documents; YouTube is where it posts meeting videos.
OFFICIAL_SOURCE_HOSTS = ["cecd2.net", "schools.nyc.gov", "data.cityofnewyork.us",
                         "opendata.cityofnewyork.us", "drive.google.com", "docs.google.com",
                         "youtube.com", "youtu.be"]
URL = re.compile(r"https?://[^\s)\]>\"']+", re.IGNORECASE)

# Words that usually judge rather than describe (docs/DATA.md, "Writing neutrally").
# Only ever a "review" finding: a person decides.
NON_NEUTRAL_WORDS = ["controversial", "common-sense", "commonsense", "common sense", "harmful",
                     "landmark", "historic", "radical", "extreme", "extremist", "dangerous",
                     "shameful", "disgraceful", "outrageous", "misguided", "so-called", "woke",
                     "divisive", "reckless", "sensible", "unfortunately", "fortunately", "sadly",
                     "thankfully", "finally", "attack on", "brave", "heroic", "ridiculous",
                     "absurd", "wonderful", "terrible"]


# ---------------------------------------------------------------- findings

@dataclass
class Finding:
    kind: str          # "problem", "source" or "review"
    rule: int
    file: str          # path shown to the contributor, e.g. "data/resolutions.csv"
    message: str       # what's wrong, in plain words
    fix: str = ""      # what to do about it
    line: int | None = None


@dataclass
class Report:
    findings: list[Finding] = field(default_factory=list)
    checked: set[int] = field(default_factory=set)   # rules that were actually run
    incomplete: set[str] = field(default_factory=set)  # files with rows that couldn't be read

    def add(self, kind: str, rule: int, file: str, message: str, fix: str = "",
            line: int | None = None) -> None:
        self.findings.append(Finding(kind, rule, file, message, fix, line))

    def of(self, *kinds: str) -> list[Finding]:
        return [f for f in self.findings if f.kind in kinds]

    def rule_status(self, rule: int) -> str:
        if rule not in self.checked:
            return "not checked"
        kinds = {f.kind for f in self.findings if f.rule == rule}
        if "problem" in kinds:
            return "FAILED"
        if "source" in kinds:
            return "SOURCE NEEDED"
        if "review" in kinds:
            return "passed, review notes"
        return "passed"


def where(line: int | None = None, number: str | None = None) -> str:
    """A location a person can find: 'line 12 (resolution #309)'."""
    parts = []
    if line:
        parts.append(f"line {line}")
    if number:
        parts.append(f"resolution #{number}")
    if not parts:
        return ""
    return parts[0] + (f" ({parts[1]})" if len(parts) > 1 else "")


def quote_list(values: list[str]) -> str:
    return ", ".join(f'"{v}"' for v in values)


# ---------------------------------------------------------------- reading files

def read_csv(path: Path, name: str, expected: list[str] | None, report: Report
             ) -> tuple[list[str], list[tuple[int, dict[str, str]]]] | None:
    """Read a CSV file. Returns (header, [(line, row), ...]) or None if it can't be used.

    If some rows can't be read, the file is added to report.incomplete so that checks
    comparing it with other files are skipped instead of reporting knock-on errors."""
    shown = f"data/{name}"
    if not path.exists():
        report.add("problem", 1, shown, "This file is missing.",
                   "Restore it from the main branch.")
        return None
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        line = raw[:exc.start].count(b"\n") + 1
        report.add("problem", 1, shown,
                   "The file isn't saved as UTF-8 text, so some characters (like – or é) can't be read.",
                   "Save it again as \"CSV UTF-8\". On GitHub, editing in the browser does this for you.",
                   line)
        return None
    rows: list[tuple[int, dict[str, str]]] = []
    try:
        reader = csv.reader(io.StringIO(text, newline=""), strict=True)
        header = next(reader, None)
        if header is None:
            report.add("problem", 1, shown, "The file is empty.", "Restore it from the main branch.")
            return None
        header = [h.strip() for h in header]
        if expected is not None and header != expected:
            missing = [c for c in expected if c not in header]
            extra = [c for c in header if c not in expected]
            detail = []
            if missing:
                detail.append(f"missing {quote_list(missing)}")
            if extra:
                detail.append(f"unexpected {quote_list(extra)}")
            if not detail:
                detail.append("the columns are in a different order")
            report.add("problem", 1, shown,
                       f"The first row (the column names) isn't right: {'; '.join(detail)}.",
                       f"The first row must be exactly: {','.join(expected)}", 1)
            return None
        for values in reader:
            line = reader.line_num
            if not any(v.strip() for v in values):
                continue  # blank line
            if len(values) != len(header):
                report.add("problem", 1, shown,
                           f"This row has {len(values)} values but the file has {len(header)} columns. "
                           "A missing or extra comma, or a comma inside text without quotation marks, "
                           "usually causes this.",
                           "Put text that contains a comma inside \"double quotes\", and check the "
                           "row has one value per column. Other checks that compare this file with "
                           "the others were skipped until this is fixed.", line)
                report.incomplete.add(name)
                continue
            rows.append((line, dict(zip(header, (v.strip() for v in values)))))
    except csv.Error:
        report.add("problem", 1, shown,
                   "The file can't be read as a table. A quotation mark that's opened but never closed "
                   "usually causes this.", "Check the quotation marks on this line and the lines above it.",
                   getattr(reader, "line_num", None))
        return None
    return header, rows


def read_json(path: Path, name: str, report: Report):
    shown = f"data/{name}"
    if not path.exists():
        report.add("problem", 2, shown, "This file is missing.", "Restore it from the main branch.")
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except UnicodeDecodeError:
        report.add("problem", 2, shown, "The file isn't saved as UTF-8 text.",
                   "Save it again as UTF-8.")
    except json.JSONDecodeError as exc:
        report.add("problem", 2, shown,
                   "The file can't be read because of a punctuation mistake. A missing or extra comma, "
                   "quotation mark or bracket usually causes this.",
                   "Check the punctuation on this line and the line before it.", exc.lineno)
    return None


def is_whole(value: str) -> bool:
    return value.isdigit()


def is_iso_date(value: str) -> bool:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return False
    try:
        dt.date.fromisoformat(value)
    except ValueError:
        return False
    return True


# ---------------------------------------------------------------- data checks (rules 1-18, 21)

def check_resolutions(rows: list[tuple[int, dict[str, str]]], report: Report) -> None:
    f = "data/resolutions.csv"
    seen: dict[int, int] = {}
    previous: int | None = None
    for line, r in rows:
        num = r["number"]
        at = where(line, num if is_whole(num) else None)

        # Rule 3
        if not is_whole(num):
            report.add("problem", 3, f, f'Line {line}: the resolution number "{num}" isn\'t a whole number.',
                       "Use the council's number without # or other characters, for example 309.", line)
        else:
            n = int(num)
            if n in seen:
                report.add("problem", 3, f,
                           f"Line {line}: resolution #{n} appears twice (also on line {seen[n]}).",
                           "Keep one row per resolution. If the council re-voted, the re-vote has its own number.",
                           line)
            else:
                seen[n] = line
                if previous is not None and n < previous:
                    report.add("problem", 3, f,
                               f"Line {line}: resolution #{n} comes after #{previous}. Rows must be in "
                               "number order.", f"Move this row so it comes before #{previous}.", line)
                previous = n if previous is None else max(previous, n)

        # Rule 4
        if not is_iso_date(r["date"]):
            report.add("problem", 4, f,
                       f'{at.capitalize()}: the date "{r["date"]}" isn\'t a real date written as YYYY-MM-DD.',
                       "Write the date of the vote like 2027-01-20.", line)

        # Rule 5
        for column, allowed in (("category", CATEGORIES), ("grade_level", GRADE_LEVELS), ("result", RESULTS)):
            if r[column] not in allowed:
                hint = ""
                close = [a for a in allowed if a.lower() == r[column].lower() or
                         a.replace("–", "-") == r[column]]
                if close:
                    hint = f' Did you mean "{close[0]}"?'
                report.add("problem", 5, f,
                           f'{at.capitalize()}: "{r[column]}" isn\'t an allowed {column.replace("_", " ")}.{hint}',
                           f"Use exactly one of: {quote_list(allowed)}.", line)

        # Rule 21 (review only), and a title is required
        for column in ("title", "notes"):
            flag_wording(r[column], f, line, f"the {column} of {at}", report)
        if not r["title"]:
            report.add("problem", 5, f, f"{at.capitalize()}: the title is blank.",
                       "Add a short, neutral description of what the resolution asks for.", line)

        # Rules 6-8
        tallies = {c: r[c] for c in TALLY_COLUMNS}
        if r["result"] in RESULTS_WITH_TALLY:
            bad = [c for c, v in tallies.items() if not is_whole(v)]
            if bad:
                blank = all(tallies[c] == "" for c in bad)
                report.add("problem", 6, f,
                           f'{at.capitalize()}: the result is "{r["result"]}" but '
                           + (f"the {', '.join(bad)} total{'s are' if len(bad) > 1 else ' is'} blank."
                              if blank else
                              "these totals aren't whole numbers: " + ", ".join(f'{c} is "{tallies[c]}"' for c in bad) + "."),
                           'Fill in all four totals (use 0 for none). If the council hasn\'t published the '
                           'totals yet, set the result to "Passed (tally pending)" and leave them blank.', line)
                continue
            counts = {c: int(v) for c, v in tallies.items()}
            total = sum(counts.values())
            if total > SEATS:
                report.add("problem", 7, f,
                           f"{at.capitalize()}: the totals add up to {total} "
                           f"({counts['yes']} yes + {counts['no']} no + {counts['abstain']} abstain + "
                           f"{counts['absent']} absent), but the council has only {SEATS} voting seats.",
                           "Check the totals against the council's record. Members not yet seated "
                           "aren't counted.", line)
            if r["result"] == "Passed" and counts["yes"] < PASS_THRESHOLD:
                report.add("problem", 8, f,
                           f'{at.capitalize()}: the result is "Passed" but it has only {counts["yes"]} yes '
                           f"votes. Passing takes {PASS_THRESHOLD} yes votes, a majority of the {SEATS} seats.",
                           "Check the result and the yes count against the council's record.", line)
            if r["result"] == "Failed" and counts["yes"] >= PASS_THRESHOLD:
                report.add("problem", 8, f,
                           f'{at.capitalize()}: the result is "Failed" but it has {counts["yes"]} yes votes, '
                           f"which is enough to pass ({PASS_THRESHOLD} needed).",
                           "Check the result and the yes count against the council's record.", line)
        elif r["result"] in RESULTS_WITHOUT_TALLY:
            filled = [c for c, v in tallies.items() if v != ""]
            if filled:
                report.add("problem", 6, f,
                           f'{at.capitalize()}: the result is "{r["result"]}" but some totals are filled in '
                           f"({', '.join(filled)}).",
                           'If the council has published the final totals, change the result to "Passed" or '
                           '"Failed". Otherwise leave all four totals blank.', line)



def check_members(rows, report: Report) -> list[str]:
    f = "data/members.csv"
    keys: list[str] = []
    for line, r in rows:
        if not r["key"]:
            report.add("problem", 10, f, f"Line {line}: the member's key is blank.",
                       "Use the member's last name, the same as their column in votes.csv.", line)
            continue
        if r["key"] in keys:
            report.add("problem", 10, f, f'Line {line}: the key "{r["key"]}" is used for two members.',
                       'Make each key unique, for example by adding a first initial.', line)
        keys.append(r["key"])
    return keys


def check_votes(header: list[str], vote_rows, res_rows, member_keys: list[str], report: Report) -> None:
    f = "data/votes.csv"
    # Rule 1 for votes.csv: first column is "number"
    if not header or header[0] != "number":
        report.add("problem", 1, f, 'The first column must be "number".',
                   "Restore the column names from the main branch.", 1)
        return
    columns = header[1:]

    # Rule 10
    dupes = sorted({c for c in columns if columns.count(c) > 1})
    for c in dupes:
        report.add("problem", 10, f, f'The member column "{c}" appears more than once.',
                   "Keep one column per member.", 1)
    for c in columns:
        if c not in member_keys:
            report.add("problem", 10, f,
                       f'The column "{c}" doesn\'t match any member key in members.csv.',
                       "Use the member's key exactly as it appears in members.csv (check spelling "
                       "and capitals), or add the member to members.csv.", 1)
    for k in member_keys:
        if k not in columns:
            report.add("problem", 10, "data/members.csv",
                       f'Member "{k}" has no column in votes.csv.',
                       f'Add a "{k}" column to votes.csv, with "Not seated" for votes before they joined.')

    # Rule 9
    res_numbers = [r["number"] for _, r in res_rows]
    vote_numbers = [r["number"] for _, r in vote_rows]
    missing = [n for n in res_numbers if n not in vote_numbers]
    extra = [n for n in vote_numbers if n not in res_numbers]
    for n in missing:
        report.add("problem", 9, f, f"Resolution #{n} is in resolutions.csv but has no row here.",
                   'Add a row for it. If the council hasn\'t published how each member voted, '
                   'use "Not posted" for every member.')
    for n in extra:
        line = next(l for l, r in vote_rows if r["number"] == n)
        report.add("problem", 9, f, f"Line {line}: resolution #{n} has votes but isn't in resolutions.csv.",
                   "Add it to resolutions.csv, or remove this row if the number is a mistake.", line)
    if not missing and not extra and res_numbers != vote_numbers:
        report.add("problem", 9, f, "The rows aren't in the same order as resolutions.csv.",
                   "Sort the rows by resolution number.")

    # Rules 11 and 12
    totals = {r["number"]: r for _, r in res_rows}
    for line, v in vote_rows:
        num = v["number"]
        at = where(line, num)
        values = {c: v[c] for c in columns if c in v}
        bad = {c: x for c, x in values.items() if x not in VOTES}
        for c, x in bad.items():
            close = [a for a in VOTES if a.lower() == x.lower()]
            hint = f' Did you mean "{close[0]}"?' if close else ""
            report.add("problem", 11, f,
                       f'{at.capitalize()}: {c}\'s vote "{x}" isn\'t an allowed value.{hint}',
                       f"Use exactly one of: {quote_list(VOTES)}.", line)
        if bad or num not in totals:
            continue
        r = totals[num]
        if "Conflicting records" in values.values() and not totals[num]["notes"].strip():
            report.add("problem", 11, f,
                       f'{at.capitalize()}: a member is marked "Conflicting records", but the resolution has no '
                       "notes explaining the conflict.",
                       "In resolutions.csv notes, say what each official record shows, with the source. "
                       "Don't pick one account over the other.", line)
        recorded = [x for x in values.values() if x not in UNKNOWN_VOTES]
        if not recorded:
            continue  # nothing published per member yet: nothing to compare
        if r["result"] in RESULTS_WITHOUT_TALLY:
            if any(x in VOTE_TO_TOTAL for x in recorded):
                if r["result"] == "Pending":
                    report.add("review", 12, f,
                               f'{at.capitalize()}: members\' votes are recorded, but the result is "Pending".',
                               "If the vote has happened, update the result and totals in resolutions.csv.",
                               line)
                else:
                    report.add("review", 12, f,
                               f"{at.capitalize()}: members' votes are recorded but the totals are still "
                               "pending.",
                               "If the council has now published the final totals, add them to "
                               "resolutions.csv.", line)
            continue
        if not all(is_whole(r[c]) for c in TALLY_COLUMNS):
            continue  # already reported under rule 6
        counted = {t: 0 for t in TALLY_COLUMNS}
        for x in recorded:
            if x in VOTE_TO_TOTAL:
                counted[VOTE_TO_TOTAL[x]] += 1
        expected = {t: int(r[t]) for t in TALLY_COLUMNS}
        partial = len(recorded) < len(values)  # some members "Not posted" or "Conflicting records"
        label = {"yes": "Yes", "no": "No", "abstain": "Abstain", "absent": "Absent"}
        for t in TALLY_COLUMNS:
            if (counted[t] > expected[t]) if partial else (counted[t] != expected[t]):
                report.add("problem", 12, f,
                           f'{at.capitalize()}: {counted[t]} member{"s are" if counted[t] != 1 else " is"} '
                           f'marked "{label[t]}", but resolutions.csv gives {expected[t]} for "{t}".'
                           + (" (Some members are \"Not posted\" or \"Conflicting records\", so there can be fewer here, but not more.)"
                              if partial else ""),
                           f'Check each member\'s vote and the "{t}" total against the council\'s record. '
                           '"absent" counts members marked "Absent"; "Recused (conflict of interest)" and "Not seated" members aren\'t counted.',
                           line)


def member_names(rows) -> list[str]:
    return [r["name"] for _, r in rows if r.get("name")]


def check_details(details, res_rows, names: list[str], report: Report) -> None:
    f = "data/resolution-details.json"
    if not isinstance(details, dict):
        report.add("problem", 14, f, "The file must be a list of summaries keyed by resolution number, "
                   'like {"309": {"summary": ..., "points": [...]}}.', "Restore its shape from the main branch.")
        return
    results = {r["number"]: r["result"] for _, r in res_rows}
    for key, entry in details.items():
        label = f"Summary for #{key}"
        # Rule 13
        if key not in results:
            report.add("problem", 13, f, f"{label}: there's no resolution #{key} in resolutions.csv.",
                       "Check the number, or add the resolution to resolutions.csv first.")
        elif results[key] == "Failed":
            report.add("problem", 13, f,
                       f"{label}: resolution #{key} failed. Failed resolutions aren't published, so they don't "
                       "get a summary.", "Remove this summary, or correct the result if it actually passed.")
        # Rule 14
        if not isinstance(entry, dict):
            report.add("problem", 14, f, f"{label} isn't in the expected form.",
                       'Each entry needs "summary" (text) and "points" (a list of text).')
            continue
        summary, points = entry.get("summary"), entry.get("points")
        if not isinstance(summary, str) or not summary.strip():
            report.add("problem", 14, f, f'{label}: "summary" is missing or blank.',
                       "Add one or two sentences on what the resolution does, from the council's document.")
        if (not isinstance(points, list) or not points or
                not all(isinstance(p, str) and p.strip() for p in points)):
            report.add("problem", 14, f, f'{label}: "points" must be a list with at least one non-blank item.',
                       'Write it like "points": ["First ask", "Second ask"].')
        for k in ("doc", "resp"):
            # Blank means "not published yet" (the site shows "NYCPS response pending").
            if k in entry and entry[k] != "" and not (isinstance(entry[k], str) and DRIVE_ID.fullmatch(entry[k])):
                report.add("problem", 14, f,
                           f'{label}: "{k}" should be a Google Drive file ID (the long code in the file\'s '
                           "link), not a full link or other text.",
                           "Copy just the part between /d/ and /view in the Drive link.")
        unknown = sorted(set(entry) - {"summary", "points", "doc", "resp"})
        if unknown:
            report.add("review", 14, f, f"{label}: has fields the site doesn't use: {quote_list(unknown)}.",
                       "Remove them unless the site is being changed to show them.")
        # Rule 15
        parts = [summary] if isinstance(summary, str) else []
        if isinstance(points, list):
            parts += [p for p in points if isinstance(p, str)]
        text = " ".join(parts)
        for name in names:
            if name and re.search(r"\b" + re.escape(name) + r"\b", text, re.IGNORECASE):
                report.add("problem", 15, f,
                           f"{label} names a council member ({name}). Summaries leave out members' names "
                           "and votes; those are in votes.csv.",
                           'Describe the council\'s action instead, for example "the council".')
        # Rule 21 (review only)
        flag_wording(text, f, None, label.lower(), report)


def check_meta(meta, report: Report, today: dt.date) -> None:
    f = "data/meta.json"
    if not isinstance(meta, dict):
        report.add("problem", 16, f, "The file isn't in the expected form.", "Restore it from the main branch.")
        return
    # Rule 16
    lu = meta.get("last_updated")
    if not isinstance(lu, str) or not is_iso_date(lu):
        report.add("problem", 16, f, '"last_updated" is missing.' if lu in (None, "") else
                   f'"last_updated" is "{lu}", which isn\'t a real date written as YYYY-MM-DD.',
                   "Write the day the data changed, like 2027-01-21.")
    elif dt.date.fromisoformat(lu) > today + dt.timedelta(days=1):
        report.add("review", 16, f, f'"last_updated" ({lu}) is in the future.',
                   "Use the day the data actually changed.")

    # Rule 17
    nm = meta.get("next_meeting")
    if not isinstance(nm, dict):
        report.add("problem", 17, f, '"next_meeting" is missing.',
                   'Restore the "next_meeting" section from the main branch.')
        nm = {}
    date = nm.get("date", "")
    if date in ("", None):
        # Legitimate: the council hasn't posted the next date. The site shows "Date to come".
        report.add("review", 17, f, "No next meeting date is set, so the site shows \"Date to come\".",
                   "Add the date once an official CECD2 source lists it.")
    elif not isinstance(date, str) or not MEETING_DATE.fullmatch(date):
        report.add("problem", 17, f,
                   f'The next meeting date "{date}" isn\'t in the required form. The countdown reads it, '
                   "so it must match exactly.",
                   f'Write it like "{EXAMPLE_MEETING_DATE}" (weekday, month day, year, then · and the time).')
    else:
        m = MEETING_DATE.fullmatch(date)
        try:
            day = dt.date(int(m[4]), MONTHS.index(m[2]) + 1, int(m[3]))
        except ValueError:
            report.add("problem", 17, f, f'The next meeting date "{date}" isn\'t a real date.',
                       "Check the day of the month.")
        else:
            actual = day.strftime("%A")
            if actual != m[1]:
                report.add("problem", 17, f,
                           f'The next meeting date says "{m[1]}", but {m[2]} {int(m[3])}, {m[4]} is a {actual}.',
                           "Check the date against the council's meetings page, then fix the weekday or the date.")
            elif day < today:
                report.add("review", 17, f,
                           f"The next meeting ({day.isoformat()}) has passed, so the site says the next date "
                           "will be posted soon.",
                           "Update it once an official CECD2 source lists the next meeting.")

    # Rule 18
    zoom_label = "the next meeting's Zoom link"
    links: list[tuple[str, object]] = [("the speaker sign-up link", meta.get("speaker_signup")),
                                       (zoom_label, nm.get("zoom"))]
    for i, link in enumerate(meta.get("links") or []):
        label = link.get("label") if isinstance(link, dict) else ""
        links.append((f'footer link {i + 1}' + (f' ("{label}")' if label else ""),
                      link.get("url") if isinstance(link, dict) else link))
    for name, url in links:
        if name == zoom_label and url in ("", None):
            report.add("review", 18, f, "No Zoom link is set for the next meeting.",
                       "Add it once the council publishes it.")
            continue
        if not isinstance(url, str) or not re.fullmatch(r"(https://|mailto:)\S+", url):
            shown_url = "blank" if url in (None, "") else f'"{url}"'
            report.add("problem", 18, f, f"{name[0].upper() + name[1:]} is {shown_url}, but links must start with https:// or mailto:.",
                       'If the council published an "http://" link, use "https://" with the same address.')


def check_generated(data_dir: Path, report: Report) -> None:
    """Rule 1/2 for generated files: they must at least read cleanly, since the School map uses them."""
    read_csv(data_dir / "schools.csv", "schools.csv", HEADERS["schools.csv"], report)
    shapes = read_json(data_dir / "map-shapes.json", "map-shapes.json", report)
    if shapes is not None and not (isinstance(shapes, dict) and {"district", "manhattan"} <= set(shapes)):
        report.add("problem", 2, "data/map-shapes.json",
                   'The file is missing its "district" or "manhattan" outlines.',
                   "Rebuild it with: python3 scripts/build-map-data.py")


def flag_wording(text: str, file: str, line: int | None, what: str, report: Report) -> None:
    if not text:
        return
    for word in NON_NEUTRAL_WORDS:
        if re.search(r"(?<![\w-])" + re.escape(word) + r"(?![\w-])", text, re.IGNORECASE):
            report.add("review", 21, file,
                       f'The word "{word}" in {what} may read as an opinion.',
                       "If it judges the resolution rather than describing it, reword it. See "
                       '"Writing neutrally" in docs/DATA.md. If it\'s the council\'s own wording, it can stay.',
                       line)


def check_data(data_dir: Path, report: Report, today: dt.date | None = None) -> None:
    today = today or dt.date.today()
    report.checked.update(DATA_RULES)
    report.checked.add(21)

    res = read_csv(data_dir / "resolutions.csv", "resolutions.csv", HEADERS["resolutions.csv"], report)
    mem = read_csv(data_dir / "members.csv", "members.csv", HEADERS["members.csv"], report)
    votes = read_csv(data_dir / "votes.csv", "votes.csv", None, report)
    details = read_json(data_dir / "resolution-details.json", "resolution-details.json", report)
    meta = read_json(data_dir / "meta.json", "meta.json", report)
    check_generated(data_dir, report)

    res_rows = res[1] if res else []
    mem_rows = mem[1] if mem else []
    if res:
        check_resolutions(res_rows, report)
    keys = check_members(mem_rows, report) if mem else []
    # Comparisons between files only make sense when every row of each file could be read.
    whole = not report.incomplete
    if votes and res and mem and whole:
        check_votes(votes[0], votes[1], res_rows, keys, report)
    if details is not None and res and mem and whole:
        check_details(details, res_rows, member_names(mem_rows), report)
    elif details is not None and not whole:
        report.add("review", 13, "data/resolution-details.json",
                   "Summaries weren't compared with the resolutions, because a file above has rows that "
                   "couldn't be read.", "Fix the problems above; this check runs again automatically.")
    if meta is not None:
        check_meta(meta, report, today)


# ---------------------------------------------------------------- pull request checks (rules 19, 20)

def data_files_changed(changed: list[str]) -> tuple[list[str], list[str]]:
    hand = [p for p in changed if p in {f"data/{n}" for n in HAND_EDITED}]
    gen = [p for p in changed if p in {f"data/{n}" for n in GENERATED}]
    return hand, gen


def strip_comments(markdown: str) -> str:
    """Drop <!-- template hints --> so the template's own examples don't count as sources."""
    return re.sub(r"<!--.*?-->", "", markdown, flags=re.DOTALL)


def official_links(markdown: str) -> list[str]:
    found = []
    for url in URL.findall(strip_comments(markdown)):
        host = re.sub(r"^https?://", "", url, flags=re.IGNORECASE).split("/")[0].split(":")[0].lower()
        if any(host == h or host.endswith("." + h) for h in OFFICIAL_SOURCE_HOSTS):
            found.append(url)
    return found


def check_pull_request(changed: list[str], pr_body: str | None, report: Report) -> None:
    report.checked.update({19, 20})
    hand, gen = data_files_changed(changed)

    # Rule 19 (review): a person confirms the script produced them.
    if gen:
        body = pr_body or ""
        mentioned = "build-map-data" in body
        report.add("review", 19, gen[0],
                   f"This change updates generated map data ({', '.join(gen)})."
                   + ("" if mentioned else " The description doesn't say it was rebuilt with the script."),
                   "These files must come from running python3 scripts/build-map-data.py, not hand edits. "
                   "Say so in the description; the reviewer will re-run the script to confirm.")

    # Rule 20 (source): hand-edited data needs an official link in the description.
    if hand and pr_body is not None and not official_links(pr_body):
        report.add("source", 20, hand[0],
                   f"This change edits {', '.join(hand)} but the pull request description doesn't link "
                   "an official source. The data may be right; it just can't be checked yet.",
                   "Edit the pull request description and add a link for each changed fact, from "
                   "cecd2.net, the council's minutes or resolution documents (Google Drive), a meeting "
                   "video on YouTube with a timestamp, schools.nyc.gov or NYC Open Data. "
                   "This check runs again when you save the description.")


# ---------------------------------------------------------------- output

KIND_TITLES = {
    "problem": ("Data problems: must be fixed", "These would make the site show something wrong or break it."),
    "source": ("Source needed", "The data itself passed. A reviewer needs an official link to check it."),
    "review": ("For the reviewer", "Not errors. Things a person should look at. They don't block the change."),
}


def format_finding(f: Finding) -> str:
    loc = f.file + (f", line {f.line}" if f.line else "")
    out = f"  - [{loc}] {f.message}\n"
    if f.fix:
        out += f"      What to do: {f.fix}\n"
    out += f"      (Rule {f.rule}: {RULES[f.rule]})\n"
    return out


def render_text(report: Report, show_rules: bool) -> str:
    out = ["CEC District 2 tracker: data check", "=" * 35]
    problems, sources, reviews = report.of("problem"), report.of("source"), report.of("review")
    if not problems and not sources:
        out.append("All checks passed." + (f" {len(reviews)} note(s) for the reviewer below." if reviews else ""))
    else:
        bits = []
        if problems:
            bits.append(f"{len(problems)} data problem(s)")
        if sources:
            bits.append("a source link is needed")
        out.append("Needs attention: " + " and ".join(bits) + ".")
    for kind in ("problem", "source", "review"):
        items = report.of(kind)
        if not items:
            continue
        title, sub = KIND_TITLES[kind]
        out += ["", f"{title} ({len(items)})", sub]
        out += [format_finding(f).rstrip("\n") for f in sorted(items, key=lambda x: (x.file, x.line or 0, x.rule))]
    if show_rules:
        out += ["", "Rules", "-----"]
        for n, text in RULES.items():
            out.append(f"  {n:>2}. {report.rule_status(n):<22} {text}")
    out.append("")
    out.append("Rules and allowed values: docs/DATA.md. Help with sources: CONTRIBUTING.md.")
    return "\n".join(out) + "\n"


def escape_annotation(text: str) -> str:
    return text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def emit_github(report: Report, kinds: tuple[str, ...]) -> None:
    level = {"problem": "error", "source": "error", "review": "notice"}
    for f in report.findings:
        if f.kind not in kinds:
            continue
        props = f"file={f.file}" + (f",line={f.line}" if f.line else "")
        title = {"problem": "Data problem", "source": "Source needed", "review": "For the reviewer"}[f.kind]
        msg = f.message + (f" What to do: {f.fix}" if f.fix else "")
        print(f"::{level[f.kind]} {props},title={title} (rule {f.rule})::{escape_annotation(msg)}")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        lines = ["## Data check", ""]
        for kind in kinds:
            items = report.of(kind)
            title, sub = KIND_TITLES[kind]
            icon = {"problem": "❌", "source": "🔗", "review": "📝"}[kind]
            if not items:
                continue
            lines += [f"### {icon} {title} ({len(items)})", sub, ""]
            for f in items:
                loc = f"`{f.file}`" + (f", line {f.line}" if f.line else "")
                lines.append(f"- {loc}: {f.message}" + (f" **What to do:** {f.fix}" if f.fix else ""))
            lines.append("")
        lines += ["| Rule | Result |", "|---|---|"]
        for n, text in RULES.items():
            if n in report.checked:
                lines.append(f"| {n}. {text} | {report.rule_status(n)} |")
        with open(summary, "a", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")


# ---------------------------------------------------------------- main

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Check the tracker's data files against docs/DATA.md.")
    ap.add_argument("--data-dir", default="data", help="folder with the data files (default: data)")
    ap.add_argument("--changed-files", help="file listing the paths a pull request changes, one per line")
    ap.add_argument("--pr-body-file", help="file holding the pull request description")
    ap.add_argument("--check", choices=["all", "data", "sources"], default="all",
                    help="which findings decide the exit code (default: all)")
    ap.add_argument("--rules", action="store_true", help="list every rule and whether it passed")
    ap.add_argument("--github", action="store_true", help="print GitHub annotations and a job summary")
    ap.add_argument("--today", help=argparse.SUPPRESS)  # YYYY-MM-DD, for tests
    args = ap.parse_args(argv)

    data_dir = Path(args.data_dir)
    if not data_dir.is_dir():
        print(f"Can't find the data folder '{data_dir}'. Run this from the repository's top folder.",
              file=sys.stderr)
        return 2
    report = Report()
    today = dt.date.fromisoformat(args.today) if args.today else None

    if args.check in ("all", "data"):
        check_data(data_dir, report, today)
    if args.changed_files:
        changed = [l.strip() for l in Path(args.changed_files).read_text(encoding="utf-8").splitlines() if l.strip()]
        body = Path(args.pr_body_file).read_text(encoding="utf-8") if args.pr_body_file else None
        check_pull_request(changed, body, report)
        if args.check == "data":   # rule 20 belongs to the sources check
            report.findings = [f for f in report.findings if f.kind != "source"]
            report.checked.discard(20)
        if args.check == "sources":  # rule 19 notes are shown by the data check
            report.findings = [f for f in report.findings if f.kind == "source"]
            report.checked.discard(19)

    blocking = {"all": ("problem", "source"), "data": ("problem",), "sources": ("source",)}[args.check]
    shown = {"all": ("problem", "source", "review"), "data": ("problem", "review"), "sources": ("source",)}[args.check]
    report.findings = [f for f in report.findings if f.kind in shown]
    sys.stdout.write(render_text(report, args.rules))
    if args.github:
        emit_github(report, shown)
    return 1 if any(f.kind in blocking for f in report.findings) else 0


if __name__ == "__main__":
    sys.exit(main())
