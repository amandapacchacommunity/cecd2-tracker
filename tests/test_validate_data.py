"""Tests for scripts/validate_data.py.

Run from the repository root:

    python3 -m unittest discover -s tests -v           # run the tests
    python3 tests/test_validate_data.py --report       # print the rule-by-rule test report

Everything except the last test uses an invented data set: made-up members and
resolutions, written to a temporary folder. Each "deliberate error" changes one
thing and checks that the validator reports exactly the expected rule, and nothing else.
"""
from __future__ import annotations

import csv
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("validate_data", ROOT / "scripts" / "validate_data.py")
V = importlib.util.module_from_spec(spec)
sys.modules["validate_data"] = V
spec.loader.exec_module(V)

TODAY = "2026-12-21"

# ---------------------------------------------------------------- invented data set

KEYS = ["Avery", "Brooks", "Chen", "Diaz", "Evans", "Frost", "Gray", "Hale", "Ito", "Jones", "Khan", "Lund"]
FIRST = ["Morgan", "Riley", "Jordan", "Casey", "Taylor", "Quinn", "Rowan", "Sasha", "Devon", "Emery", "Harper", "Kai"]


def base() -> dict:
    """A small, valid data set that exercises every legitimate 'missing information' case."""
    members = [{"key": k, "name": f"{f} {k}", "officer_role": "Member", "seat": "Not identified",
                "committees": "", "liaison_schools": "Not published", "notes": ""} for k, f in zip(KEYS, FIRST)]
    res = [
        # Unanimous, everything posted.
        dict(number="101", date="2026-09-10", title="Ask schools to publish phone policies before the year starts",
             category="Health & Safety", subcategory="Phones & screens", grade_level="All grades",
             result="Passed", yes="12", no="0", abstain="0", absent="0", notes=""),
        # 6-0 still fails: passing takes 7. Two members not yet seated, one recused.
        dict(number="102", date="2026-09-10", title="Request a study of afterschool program capacity",
             category="Academics & Programs", subcategory="Afterschool", grade_level="Elementary (K–5)",
             result="Failed", yes="6", no="0", abstain="1", absent="2", notes="6 yes wasn't enough: passing takes 7."),
        # Totals published, individual votes not.
        dict(number="103", date="2026-10-15", title="Support translated family notices", category="Equity & Inclusion",
             subcategory="Parent voice", grade_level="All grades", result="Passed", yes="8", no="2", abstain="1",
             absent="1", notes=""),
        # Totals published, only some individual votes posted.
        dict(number="104", date="2026-10-15", title="Ask for a bus route review", category="Operations & Facilities",
             subcategory="Transportation", grade_level="Middle school", result="Passed", yes="7", no="3",
             abstain="2", absent="0", notes=""),
        # Passed, final tally not yet published.
        dict(number="105", date="2026-11-18", title="Request updated class size reporting",
             category="Governance & Admin", subcategory="Class size", grade_level="All grades",
             result="Passed (tally pending)", yes="", no="", abstain="", absent="", notes="Listed as passed."),
        # Not yet voted.
        dict(number="106", date="2026-11-18", title="Propose a literacy family night", category="Academics & Programs",
             subcategory="Literacy", grade_level="Elementary (K–5)", result="Pending", yes="", no="", abstain="",
             absent="", notes=""),
    ]
    votes = {
        "101": ["Yes"] * 12,
        "102": ["Yes"] * 6 + ["Abstain"] + ["Absent"] * 2 + ["Recused (conflict of interest)"] + ["Not seated"] * 2,
        "103": ["Not posted"] * 12,
        "104": ["Yes"] * 5 + ["No"] * 2 + ["Not posted"] * 5,
        "105": ["Not posted"] * 12,
        "106": ["Not posted"] * 12,
    }
    details = {
        "101": {"summary": "Asks schools to explain phone rules to families before school starts.",
                "points": ["Publish the policy in August", "Translate it"],
                "doc": "1AbCdEfGhIjKlMnOpQrStUvWxYz012345", "resp": "1ZyXwVuTsRqPoNmLkJiHgFeDcBa543210"},
        "103": {"summary": "Supports translating family notices.", "points": ["Translate notices"],
                "doc": "1AbCdEfGhIjKlMnOpQrStUvWxYz0123ab", "resp": ""},
        "104": {"summary": "Asks for a review of bus routes.", "points": ["Review routes"]},
        "105": {"summary": "Asks for clearer class size reports.", "points": ["Report by grade"]},
    }
    meta = {
        "last_updated": "2026-12-01",
        "next_meeting": {"label": "January Calendar Meeting", "date": "Wednesday, January 20, 2027 · 6:30 PM",
                         "place": "Example Hall", "zoom": "https://example.com/zoom", "note": ""},
        "speaker_signup": "https://example.com/speak",
        "links": [{"label": "Council website", "url": "https://example.com/"},
                  {"label": "Email the council", "url": "mailto:council@example.com"}],
    }
    schools = [dict(dbn="02M999", name="P.S. 999 Example School", type="Elementary", number="999", grades="K–5",
                    grade_count="6", address="1 Example Street", neighborhood="Example", enrollment="300",
                    building="M999", lat="40.7", lon="-74.0")]
    shapes = {"district": [], "manhattan": [], "sources": {}}
    return {"members": members, "res": res, "votes": votes, "details": details, "meta": meta,
            "schools": schools, "shapes": shapes, "raw": {}, "missing": [], "eol": "\r\n"}


def csv_text(header: list[str], rows: list[dict], eol: str) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=header, lineterminator=eol)
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def write(ds: dict, folder: Path) -> Path:
    data = folder / "data"
    data.mkdir()
    eol = ds["eol"]
    files = {
        "resolutions.csv": csv_text(V.HEADERS["resolutions.csv"], ds["res"], eol),
        "members.csv": csv_text(V.HEADERS["members.csv"], ds["members"], eol),
        "votes.csv": csv_text(["number"] + KEYS, [dict(number=n, **dict(zip(KEYS, v))) for n, v in ds["votes"].items()], eol),
        "schools.csv": csv_text(V.HEADERS["schools.csv"], ds["schools"], eol),
        "resolution-details.json": json.dumps(ds["details"], ensure_ascii=False, indent=1),
        "meta.json": json.dumps(ds["meta"], ensure_ascii=False, indent=2),
        "map-shapes.json": json.dumps(ds["shapes"]),
    }
    files.update(ds["raw"])
    for name, content in files.items():
        if name in ds["missing"]:
            continue
        path = data / name
        if isinstance(content, bytes):
            path.write_bytes(content)
        else:
            path.write_text(content, encoding="utf-8", newline="")
    return data


def run(ds: dict, changed: list[str] | None = None, body: str | None = None) -> V.Report:
    with tempfile.TemporaryDirectory() as tmp:
        data = write(ds, Path(tmp))
        report = V.Report()
        V.check_data(data, report, V.dt.date.fromisoformat(TODAY))
        if changed is not None:
            V.check_pull_request(changed, body, report)
        return report


def rules_of(report: V.Report, kind: str) -> set[int]:
    return {f.rule for f in report.findings if f.kind == kind}


def row(ds: dict, number: str) -> dict:
    return next(r for r in ds["res"] if r["number"] == number)


# ---------------------------------------------------------------- deliberate errors
# (id, what's wrong, change to the valid data set, expected kind, expected rules)


def m(fn):
    def apply(ds):
        fn(ds)
        return ds
    return apply


def _replace_header(ds):
    text = csv_text(V.HEADERS["resolutions.csv"], ds["res"], ds["eol"])
    ds["raw"]["resolutions.csv"] = text.replace("subcategory,", "", 1)


def _latin1(ds):
    text = csv_text(V.HEADERS["resolutions.csv"], ds["res"], ds["eol"]).replace("Ask for a bus", "Ask for a café bus")
    ds["raw"]["resolutions.csv"] = text.encode("latin-1", errors="replace")


def _unquoted_comma(ds):
    text = csv_text(V.HEADERS["resolutions.csv"], ds["res"], ds["eol"])
    ds["raw"]["resolutions.csv"] = text.replace("Ask for a bus route review", "Ask for a bus route review, again")


def _stray_quote(ds):
    text = csv_text(V.HEADERS["resolutions.csv"], ds["res"], ds["eol"])
    ds["raw"]["resolutions.csv"] = text.replace("Ask for a bus route review", '"Ask for a bus route review')


def _vote(ds, number, index, value):
    ds["votes"][number][index] = value


ERRORS = [
    # Rule 1
    ("1a", "resolutions.csv is missing a column", m(_replace_header), "problem", {1}),
    ("1b", "resolutions.csv saved in a non-UTF-8 encoding", m(_latin1), "problem", {1}),
    ("1c", "a title contains a comma without quotation marks", m(_unquoted_comma), "problem", {1}),
    ("1d", "a title with an opening quotation mark that's never closed", m(_stray_quote), "problem", {1}),
    ("1e", "schools.csv has the wrong columns",
     m(lambda ds: ds["raw"].__setitem__("schools.csv", "dbn,name\r\n02M999,Example\r\n")), "problem", {1}),
    ("1f", "votes.csv is missing", m(lambda ds: ds["missing"].append("votes.csv")), "problem", {1}),
    # Rule 2
    ("2a", "meta.json has a trailing comma",
     m(lambda ds: ds["raw"].__setitem__("meta.json", json.dumps(ds["meta"])[:-1] + ",}")), "problem", {2}),
    ("2b", "map-shapes.json lost its district outline",
     m(lambda ds: ds["shapes"].pop("district")), "problem", {2}),
    # Rule 3
    ("3a", "the same resolution number twice",
     m(lambda ds: row(ds, "104").__setitem__("number", "103")), "problem", {3, 9, 13}),
    ("3b", 'a resolution number written "#107"',
     m(lambda ds: (row(ds, "106").__setitem__("number", "#107"),
                   ds["votes"].__setitem__("#107", ds["votes"].pop("106")))), "problem", {3}),
    ("3c", "rows out of number order",
     m(lambda ds: (ds["res"].insert(0, ds["res"].pop(2)),
                   ds.__setitem__("votes", {k: ds["votes"][k] for k in ["103", "101", "102", "104", "105", "106"]}))),
     "problem", {3}),
    # Rule 4
    ("4a", "a date that doesn't exist (February 30)",
     m(lambda ds: row(ds, "101").__setitem__("date", "2026-02-30")), "problem", {4}),
    ("4b", "a date written 10/15/2026", m(lambda ds: row(ds, "103").__setitem__("date", "10/15/2026")), "problem", {4}),
    # Rule 5
    ("5a", "a misspelled category", m(lambda ds: row(ds, "101").__setitem__("category", "Health and Safety")),
     "problem", {5}),
    ("5b", "a grade level typed with a hyphen instead of an en dash",
     m(lambda ds: row(ds, "102").__setitem__("grade_level", "Elementary (K-5)")), "problem", {5}),
    ("5c", 'result written "passed" in lower case', m(lambda ds: row(ds, "101").__setitem__("result", "passed")),
     "problem", {5}),
    ("5d", "a blank title", m(lambda ds: row(ds, "101").__setitem__("title", "")), "problem", {5}),
    # Rule 6
    ("6a", '"Passed" with the totals left blank',
     m(lambda ds: row(ds, "103").update(yes="", no="", abstain="", absent="")), "problem", {6}),
    ("6b", 'a total written as a word ("seven")', m(lambda ds: row(ds, "104").__setitem__("yes", "seven")),
     "problem", {6}),
    ("6c", '"Passed (tally pending)" with totals filled in',
     m(lambda ds: row(ds, "105").update(yes="9", no="0", abstain="0", absent="3")), "problem", {6}),
    # Rule 7
    ("7", "totals adding up to 13", m(lambda ds: row(ds, "103").__setitem__("absent", "2")), "problem", {7}),
    # Rule 8
    ("8a", '"Passed" with only 6 yes votes', m(lambda ds: row(ds, "103").update(yes="6", no="4")), "problem", {8}),
    ("8b", '"Failed" with 7 yes votes',
     m(lambda ds: (row(ds, "103").update(result="Failed", yes="7", no="3"), ds["details"].pop("103"))),
     "problem", {8}),
    # Rule 9
    ("9a", "a resolution with no row in votes.csv", m(lambda ds: ds["votes"].pop("104")), "problem", {9}),
    ("9b", "votes for a resolution that doesn't exist",
     m(lambda ds: ds["votes"].__setitem__("199", ["Not posted"] * 12)), "problem", {9}),
    ("9c", "votes.csv rows in a different order",
     m(lambda ds: ds.__setitem__("votes", dict(reversed(list(ds["votes"].items()))))), "problem", {9}),
    # Rule 10
    ("10a", "a member column misspelled in votes.csv",
     m(lambda ds: ds["members"][0].__setitem__("key", "Averry")), "problem", {10}),
    ("10b", "two members with the same key",
     m(lambda ds: ds["members"].append(dict(ds["members"][0], name="Another Avery"))), "problem", {10}),
    # Rule 11
    ("11a", 'a vote recorded as "Excused"', m(lambda ds: _vote(ds, "101", 0, "Excused")), "problem", {11}),
    ("11b", 'a vote recorded as "yes" in lower case', m(lambda ds: _vote(ds, "101", 0, "yes")), "problem", {11}),
    ("11c", '"Conflicting records" with no notes explaining the conflict',
     m(lambda ds: (_vote(ds, "101", 0, "Conflicting records"), row(ds, "101").__setitem__("notes", ""))), "problem", {11}),
    # Rule 12
    ("12a", "member votes don't match the totals (all posted)", m(lambda ds: _vote(ds, "101", 0, "No")),
     "problem", {12}),
    ("12b", "more posted Yes votes than the yes total (partly posted)",
     m(lambda ds: [_vote(ds, "104", i, "Yes") for i in (7, 8, 9)]), "problem", {12}),
    ("12c", '"Absent" count doesn\'t match "absent"', m(lambda ds: _vote(ds, "102", 10, "Absent")),
     "problem", {12}),
    # Rule 13
    ("13a", "a summary for a resolution that doesn't exist",
     m(lambda ds: ds["details"].__setitem__("999", {"summary": "x", "points": ["y"]})), "problem", {13}),
    ("13b", "a summary for a failed resolution",
     m(lambda ds: ds["details"].__setitem__("102", {"summary": "x", "points": ["y"]})), "problem", {13}),
    # Rule 14
    ("14a", "a blank summary", m(lambda ds: ds["details"]["101"].__setitem__("summary", " ")), "problem", {14}),
    ("14b", "an empty list of points", m(lambda ds: ds["details"]["101"].__setitem__("points", [])), "problem", {14}),
    ("14c", "a full Drive link instead of the file ID",
     m(lambda ds: ds["details"]["101"].__setitem__("doc", "https://drive.google.com/file/d/1AbC/view")),
     "problem", {14}),
    # Rule 15
    ("15", "a summary that names a council member",
     m(lambda ds: ds["details"]["104"].__setitem__("summary", "Riley Brooks asks for a review of bus routes.")),
     "problem", {15}),
    # Rule 16
    ("16a", 'last_updated written "Dec 1"', m(lambda ds: ds["meta"].__setitem__("last_updated", "Dec 1")),
     "problem", {16}),
    ("16b", "last_updated in month 13", m(lambda ds: ds["meta"].__setitem__("last_updated", "2026-13-01")),
     "problem", {16}),
    ("16c", "last_updated missing", m(lambda ds: ds["meta"].pop("last_updated")), "problem", {16}),
    # Rule 17
    ("17a", "meeting date without a weekday",
     m(lambda ds: ds["meta"]["next_meeting"].__setitem__("date", "January 20, 2027 · 6:30 PM")), "problem", {17}),
    ("17b", "meeting date with the wrong weekday",
     m(lambda ds: ds["meta"]["next_meeting"].__setitem__("date", "Tuesday, January 20, 2027 · 6:30 PM")),
     "problem", {17}),
    ("17c", "meeting date that doesn't exist (February 30)",
     m(lambda ds: ds["meta"]["next_meeting"].__setitem__("date", "Tuesday, February 30, 2027 · 6:30 PM")),
     "problem", {17}),
    ("17d", "next_meeting section missing", m(lambda ds: ds["meta"].pop("next_meeting")), "problem", {17}),
    # Rule 18
    ("18a", "an http:// Zoom link",
     m(lambda ds: ds["meta"]["next_meeting"].__setitem__("zoom", "http://example.com/zoom")), "problem", {18}),
    ("18b", "a footer link without https://",
     m(lambda ds: ds["meta"]["links"][0].__setitem__("url", "www.example.com")), "problem", {18}),
]

# Pull request checks: (id, what's wrong, change, files changed, description, kind, rules)
PR_ERRORS = [
    ("19", "generated map data changed", None, ["data/schools.csv"], "Updated schools.", "review", {19}),
    ("20a", "data changed, no source link", None, ["data/resolutions.csv"], "Added #107.", "source", {20}),
    ("20b", "data changed, source only inside the template's hidden hint", None, ["data/votes.csv"],
     "<!-- e.g. https://www.cecd2.net/passed-resolutions -->\n- ", "source", {20}),
    ("20c", "data changed, only a news link", None, ["data/meta.json"],
     "Source: https://news.example.com/story", "source", {20}),
    ("20d", "data changed, empty description", None, ["data/resolution-details.json"], "", "source", {20}),
    ("21", 'a title with the word "controversial"',
     m(lambda ds: row(ds, "101").__setitem__("title", "Controversial plan on phone policies")),
     [], "", "review", {21}),
]


# ---------------------------------------------------------------- tests

class DeliberateErrors(unittest.TestCase):
    def test_each_error_is_reported_under_its_rule_only(self):
        for eid, what, change, kind, rules in ERRORS:
            with self.subTest(eid=eid, what=what):
                report = run(change(base()))
                self.assertEqual(rules_of(report, kind), rules, [f.message for f in report.findings])
                self.assertEqual(rules_of(report, "source"), set())

    def test_pull_request_findings(self):
        for eid, what, change, changed, body, kind, rules in PR_ERRORS:
            with self.subTest(eid=eid, what=what):
                ds = change(base()) if change else base()
                report = run(ds, changed, body)
                self.assertEqual(rules_of(report, kind), rules)
                self.assertEqual(rules_of(report, "problem"), set(), "must not be reported as broken data")

    def test_messages_are_plain(self):
        """Every message says where, what and what to do, without programming jargon."""
        jargon = ["None", "Traceback", "KeyError", "ValueError", "dict", "NoneType", "str(", "list["]
        for eid, what, change, kind, rules in ERRORS:
            for f in run(change(base())).findings:
                with self.subTest(eid=eid, message=f.message):
                    self.assertTrue(f.fix, "every finding needs a 'what to do'")
                    for word in jargon:
                        self.assertNotIn(word, f.message + f.fix)
                    self.assertTrue(f.file.startswith("data/"))


class ValidAndIncompleteData(unittest.TestCase):
    """Information that's legitimately missing or pending must never be an error."""

    def assertClean(self, report, allowed_review: set[int] = frozenset()):
        self.assertEqual(report.of("problem", "source"), [], [f.message for f in report.findings])
        self.assertLessEqual(rules_of(report, "review"), set(allowed_review))

    def test_base_data_has_no_findings_at_all(self):
        report = run(base())
        self.assertEqual(report.findings, [])

    def test_all_rules_checked(self):
        report = run(base(), ["data/resolutions.csv"], "https://www.cecd2.net/")
        self.assertEqual(report.checked, set(V.RULES))

    def test_totals_published_but_member_votes_not(self):
        ds = base()
        self.assertEqual(ds["votes"]["103"], ["Not posted"] * 12)
        self.assertClean(run(ds))

    def test_some_member_votes_posted(self):
        self.assertClean(run(base()))  # #104: 5 Yes + 2 No posted of 7-3-2-0

    def test_tally_pending_and_pending_have_blank_totals(self):
        ds = base()
        self.assertEqual(row(ds, "105")["yes"], "")
        self.assertEqual(row(ds, "106")["yes"], "")
        self.assertClean(run(ds))

    def test_tally_pending_with_member_votes_is_only_a_note(self):
        ds = base()
        ds["votes"]["105"] = ["Yes"] * 9 + ["Absent"] * 3
        self.assertClean(run(ds), {12})
        self.assertEqual(rules_of(run(ds), "review"), {12})

    def test_pending_with_member_votes_is_only_a_note(self):
        ds = base()
        ds["votes"]["106"] = ["Yes"] * 12
        self.assertEqual(rules_of(run(ds), "review"), {12})
        self.assertClean(run(ds), {12})

    def test_not_seated_members_are_not_counted(self):
        self.assertClean(run(base()))  # #102: 2 Absent + 1 Recused (conflict of interest) + 2 Not seated, absent=2

    def test_recusal_is_not_an_abstention_or_an_absence(self):
        ds = base()  # #102: abstain=1, absent=2, plus one recused member
        self.assertClean(run(ds))
        for total in ("abstain", "absent"):
            with self.subTest(total=total):
                bumped = base()
                row(bumped, "102")[total] = str(int(row(bumped, "102")[total]) + 1)
                self.assertIn(12, rules_of(run(bumped), "problem"))

    def test_conflicting_records_with_notes_is_accepted_and_not_counted(self):
        ds = base()
        _vote(ds, "101", 0, "Conflicting records")
        row(ds, "101")["notes"] = "Conflicting records: the document and the minutes differ for one member."
        self.assertClean(run(ds))  # 11 Yes counted against a total of 12: allowed, one vote is unresolved

    def test_conflicting_records_cannot_exceed_totals(self):
        ds = base()
        _vote(ds, "101", 0, "Conflicting records")
        _vote(ds, "101", 1, "No")
        row(ds, "101")["notes"] = "Conflicting records: example."
        self.assertIn(12, rules_of(run(ds), "problem"))

    def test_six_yes_failing_is_correct(self):
        self.assertEqual(row(base(), "102")["result"], "Failed")
        self.assertClean(run(base()))

    def test_no_nycps_response_yet(self):
        self.assertEqual(base()["details"]["103"]["resp"], "")
        self.assertClean(run(base()))

    def test_no_next_meeting_date_yet(self):
        ds = base()
        ds["meta"]["next_meeting"]["date"] = ""
        self.assertClean(run(ds), {17})

    def test_next_meeting_has_passed(self):
        ds = base()
        ds["meta"]["next_meeting"]["date"] = "Tuesday, December 15, 2026 · 6:30 PM"
        report = run(ds)
        self.assertClean(report, {17})
        self.assertEqual(rules_of(report, "review"), {17})

    def test_no_zoom_link_yet(self):
        ds = base()
        ds["meta"]["next_meeting"]["zoom"] = ""
        self.assertClean(run(ds), {18})

    def test_gap_in_resolution_numbers(self):
        ds = base()
        ds["res"] = [r for r in ds["res"] if r["number"] != "102"]
        ds["votes"].pop("102")
        self.assertClean(run(ds))

    def test_unix_line_endings(self):
        ds = base()
        ds["eol"] = "\n"
        self.assertClean(run(ds))

    def test_utf8_with_byte_order_mark(self):
        ds = base()
        ds["raw"]["resolutions.csv"] = "﻿" + csv_text(V.HEADERS["resolutions.csv"], ds["res"], "\r\n")
        self.assertClean(run(ds))

    def test_blank_line_at_end(self):
        ds = base()
        ds["raw"]["resolutions.csv"] = csv_text(V.HEADERS["resolutions.csv"], ds["res"], "\r\n") + "\r\n\r\n"
        self.assertClean(run(ds))

    def test_quotation_marks_inside_a_title(self):
        ds = base()
        row(ds, "101")["title"] = 'Ask schools to explain the "phone pouch" policy'
        self.assertClean(run(ds))

    def test_quoted_comma_in_title(self):
        ds = base()
        row(ds, "101")["title"] = "Phones, screens and schools"
        self.assertClean(run(ds))

    def test_neutral_word_inside_a_longer_word_is_not_flagged(self):
        ds = base()
        row(ds, "101")["notes"] = "Historically, the council voted on this each fall."
        self.assertClean(run(ds))
        self.assertEqual(run(ds).findings, [])

    def test_source_link_variants_accepted(self):
        for body in ["Source: https://www.cecd2.net/passed-resolutions",
                     "Minutes p.4: https://drive.google.com/file/d/abc/view",
                     "Video at 1:12:30: https://youtu.be/abc?t=4350",
                     "https://data.cityofnewyork.us/resource/dnpx-dfnc.json",
                     "See (https://www.schools.nyc.gov/get-involved)."]:
            with self.subTest(body=body):
                self.assertClean(run(base(), ["data/resolutions.csv"], body))

    def test_lookalike_domain_is_not_a_source(self):
        report = run(base(), ["data/resolutions.csv"], "https://cecd2.net.example.com/fake")
        self.assertEqual(rules_of(report, "source"), {20})

    def test_changes_outside_data_need_no_source(self):
        self.assertClean(run(base(), ["README.md", "year.js", "docs/DATA.md"], ""))

    def test_generated_files_rebuilt_with_script_is_only_a_note(self):
        report = run(base(), ["data/schools.csv", "data/map-shapes.json"],
                     "Ran python3 scripts/build-map-data.py for the new reports.")
        self.assertClean(report, {19})


class CommandLine(unittest.TestCase):
    def cli(self, ds: dict, *args: str, changed=None, body=None):
        with tempfile.TemporaryDirectory() as tmp:
            data = write(ds, Path(tmp))
            argv = ["--data-dir", str(data), "--today", TODAY, *args]
            if changed is not None:
                (Path(tmp) / "changed.txt").write_text("\n".join(changed), encoding="utf-8")
                argv += ["--changed-files", str(Path(tmp) / "changed.txt")]
            if body is not None:
                (Path(tmp) / "body.md").write_text(body, encoding="utf-8")
                argv += ["--pr-body-file", str(Path(tmp) / "body.md")]
            summary = Path(tmp) / "summary.md"
            old = os.environ.get("GITHUB_STEP_SUMMARY")
            os.environ["GITHUB_STEP_SUMMARY"] = str(summary)
            out = io.StringIO()
            try:
                with redirect_stdout(out):
                    code = V.main(argv)
            finally:
                if old is None:
                    os.environ.pop("GITHUB_STEP_SUMMARY", None)
                else:
                    os.environ["GITHUB_STEP_SUMMARY"] = old
            return code, out.getvalue(), summary.read_text(encoding="utf-8") if summary.exists() else ""

    def test_clean_data_exits_0(self):
        code, out, _ = self.cli(base(), "--rules")
        self.assertEqual(code, 0)
        self.assertIn("All checks passed.", out)

    def test_data_problem_fails_data_check_only(self):
        ds = ERRORS[0][2](base())
        self.assertEqual(self.cli(ds, "--check", "data")[0], 1)
        self.assertEqual(self.cli(ds, "--check", "sources", changed=["data/resolutions.csv"],
                                  body="https://www.cecd2.net/")[0], 0)

    def test_missing_source_fails_sources_check_only(self):
        args = dict(changed=["data/resolutions.csv"], body="No link here.")
        code, out, _ = self.cli(base(), "--check", "data", **args)
        self.assertEqual(code, 0)
        self.assertNotIn("Source needed", out)
        code, out, _ = self.cli(base(), "--check", "sources", **args)
        self.assertEqual(code, 1)
        self.assertIn("Source needed", out)
        self.assertIn("The data may be right", out)

    def test_review_notes_never_fail(self):
        ds = base()
        ds["meta"]["next_meeting"]["date"] = ""
        code, out, _ = self.cli(ds, "--check", "all", changed=["data/schools.csv"], body="")
        self.assertEqual(code, 0)
        self.assertIn("For the reviewer", out)

    def test_github_annotations_and_summary(self):
        code, out, summary = self.cli(ERRORS[0][2](base()), "--check", "data", "--github")
        self.assertEqual(code, 1)
        self.assertIn("::error file=data/resolutions.csv,line=1,title=Data problem (rule 1)::", out)
        self.assertIn("## Data check", summary)
        self.assertIn("| 1. Every CSV file", summary)

    def test_missing_data_folder_exits_2(self):
        err = io.StringIO()
        with redirect_stdout(io.StringIO()), redirect_stderr(err):
            self.assertEqual(V.main(["--data-dir", "/nonexistent-folder-for-test"]), 2)
        self.assertIn("Run this from the repository's top folder", err.getvalue())


class RealRepositoryData(unittest.TestCase):
    def test_current_data_passes(self):
        report = V.Report()
        V.check_data(ROOT / "data", report)
        self.assertEqual(report.of("problem"), [], [f.message for f in report.of("problem")])


# ---------------------------------------------------------------- test report

def print_report() -> None:
    print("# Data validation test report\n")
    print("## Deliberate errors\n")
    print("| ID | Rule | Deliberate error | Expected | Detected | Message shown |")
    print("|---|---|---|---|---|---|")
    detected = {}
    for eid, what, change, kind, rules in ERRORS:
        report = run(change(base()))
        ok = rules_of(report, kind) == rules and not report.of("source")
        msg = next((f.message for f in report.findings if f.kind == kind), "")
        for r in rules:
            detected.setdefault(r, []).append(ok)
        print(f"| {eid} | {', '.join(map(str, sorted(rules)))} | {what} | {kind} | {'yes' if ok else 'NO'} | {msg} |")
    for eid, what, change, changed, body, kind, rules in PR_ERRORS:
        ds = change(base()) if change else base()
        report = run(ds, changed, body)
        ok = rules_of(report, kind) == rules and not report.of("problem")
        msg = next((f.message for f in report.findings if f.kind == kind), "")
        for r in rules:
            detected.setdefault(r, []).append(ok)
        print(f"| {eid} | {', '.join(map(str, sorted(rules)))} | {what} | {kind} | {'yes' if ok else 'NO'} | {msg} |")
    print("\n## Rules\n")
    print("| Rule | Description | Valid data | Deliberate errors detected |")
    print("|---|---|---|---|")
    clean = run(base(), ["data/resolutions.csv"], "https://www.cecd2.net/")
    for n, text in V.RULES.items():
        d = detected.get(n, [])
        print(f"| {n} | {text} | {clean.rule_status(n)} | {sum(d)} of {len(d)} |")


if __name__ == "__main__":
    if "--report" in sys.argv:
        print_report()
    else:
        unittest.main()
