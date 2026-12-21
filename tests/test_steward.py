"""Tests for scripts/steward.py. Invented data and a fake GitHub only; no network.

Run from the repository root:  python3 -m unittest discover -s tests -v
"""
from __future__ import annotations

import datetime as dt
import hashlib
import importlib.util
import io
import os
import sys
import tempfile
import unittest
import unittest.mock
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))


def load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


S = load("steward", ROOT / "scripts" / "steward.py")
T = load("test_validate_data_fixtures", ROOT / "tests" / "test_validate_data.py")

UTC = dt.UTC
BEFORE = dt.datetime(2026, 12, 21, 17, 0, tzinfo=UTC)          # Jan 20 meeting is upcoming
AFTER = dt.datetime(2027, 1, 25, 17, 0, tzinfo=UTC)            # Jan 20 meeting has passed


class FakeGitHub:
    """Stands in for the GitHub API: keeps issues in memory and records every write."""

    def __init__(self, issues=None):
        self.store = {i["number"]: dict(i) for i in (issues or [])}
        self.writes: list[tuple] = []

    def issues(self):
        return [dict(i) for i in self.store.values()]

    def create(self, title, body, labels):
        n = max(self.store, default=0) + 1
        self.store[n] = {"number": n, "title": title, "body": body, "state": "open", "labels": labels}
        self.writes.append(("create", n))
        return n

    def edit(self, number, **fields):
        self.store[number].update(fields)
        self.writes.append(("edit", number, tuple(sorted(fields))))


def gaps(ds=None, now=BEFORE, meeting_date=None):
    ds = ds or T.base()
    if meeting_date is not None:
        ds["meta"]["next_meeting"]["date"] = meeting_date
    with tempfile.TemporaryDirectory() as tmp:
        data = T.write(ds, Path(tmp))
        return S.find_gaps(data, now)


def issue(n, body, state="open", title="t", pr=False):
    i = {"number": n, "title": title, "body": body, "state": state}
    if pr:
        i["pull_request"] = {}
    return i


def kinds(actions, target):
    return [a.kind for a in actions if a.target == target]


class ReadingTheData(unittest.TestCase):
    def test_gaps_in_invented_data(self):
        g = gaps()
        self.assertEqual([r["number"] for r in g.tally_pending], ["105"])
        self.assertEqual([r["number"] for r in g.vote_pending], ["106"])
        self.assertEqual([r["number"] for r in g.no_response], ["103", "104", "105"])  # blank or no "resp"
        self.assertEqual([r["number"] for r in g.no_summary], [])
        self.assertEqual([r["number"] for r in g.votes_not_posted], ["103"])

    def test_passed_without_summary(self):
        ds = T.base()
        ds["details"].pop("104")
        self.assertEqual([r["number"] for r in gaps(ds).no_summary], ["104"])

    def test_meeting_states(self):
        self.assertEqual(gaps(now=BEFORE).meeting.status, "upcoming")
        self.assertEqual(gaps(now=AFTER).meeting.status, "passed")
        self.assertEqual(gaps(meeting_date="").meeting.status, "missing")
        self.assertEqual(gaps(meeting_date="January 20, 2027").meeting.status, "unreadable")

    def test_meeting_passes_three_hours_after_start_like_the_site(self):
        # 6:30 PM New York on Jan 20, 2027 is 23:30 UTC; the site switches 3 hours later.
        self.assertEqual(gaps(now=dt.datetime(2027, 1, 21, 2, 29, tzinfo=UTC)).meeting.status, "upcoming")
        self.assertEqual(gaps(now=dt.datetime(2027, 1, 21, 2, 31, tzinfo=UTC)).meeting.status, "passed")

    def test_real_repository_data_reads(self):
        g = S.find_gaps(ROOT / "data", BEFORE)
        self.assertIn(g.meeting.status, {"upcoming", "passed", "missing", "unreadable"})


class Planning(unittest.TestCase):
    def test_nothing_to_do_but_first_digest(self):
        a = S.plan(gaps(), [])
        self.assertEqual(kinds(a, "meeting"), ["none"])
        self.assertEqual(kinds(a, "digest"), ["create"])

    def test_meeting_passed_opens_one_issue(self):
        a = S.plan(gaps(now=AFTER), [])
        self.assertEqual(kinds(a, "meeting"), ["create"])
        create = next(x for x in a if x.target == "meeting")
        self.assertIn("tracker-steward:meeting-date:2027-01-20", create.body)
        self.assertEqual(create.labels, ["needs-verification"])

    def test_no_duplicate_when_already_open(self):
        open_one = issue(7, S.marker(S.MARK_MEETING, "2027-01-20"))
        self.assertEqual(kinds(S.plan(gaps(now=AFTER), [open_one]), "meeting"), ["none"])

    def test_issue_closed_by_a_person_is_not_reopened_or_recreated(self):
        closed = issue(7, S.marker(S.MARK_MEETING, "2027-01-20"), state="closed")
        self.assertEqual(kinds(S.plan(gaps(now=AFTER), [closed]), "meeting"), ["none"])

    def test_new_stale_date_supersedes_old_issue(self):
        old = issue(7, S.marker(S.MARK_MEETING, "2026-12-15"))
        a = S.plan(gaps(now=AFTER), [old])
        self.assertEqual(sorted(kinds(a, "meeting")), ["close", "create"])

    def test_closes_when_meeting_is_upcoming_again(self):
        open_one = issue(7, S.marker(S.MARK_MEETING, "2027-01-20"))
        a = S.plan(gaps(now=BEFORE), [open_one])
        self.assertEqual([(x.kind, x.number) for x in a if x.target == "meeting"], [("close", 7)])

    def test_missing_date_issue(self):
        a = S.plan(gaps(meeting_date=""), [])
        m = next(x for x in a if x.target == "meeting")
        self.assertEqual(m.kind, "create")
        self.assertIn("no date is set", m.title)

    def test_digest_unchanged_means_no_edit(self):
        g = gaps()
        _, body = S.digest_issue(g, [])
        self.assertEqual(kinds(S.plan(g, [issue(3, body)]), "digest"), ["none"])

    def test_digest_changed_means_one_edit(self):
        g = gaps()
        old = issue(3, S.marker(S.MARK_DIGEST) + "\nold list")
        a = [x for x in S.plan(g, [old]) if x.target == "digest"]
        self.assertEqual([(x.kind, x.number) for x in a], [("update", 3)])

    def test_digest_closed_by_a_person_is_respected_while_nothing_is_new(self):
        g = gaps()
        _, body = S.digest_issue(g, [])
        closed = issue(3, body, state="closed")
        self.assertEqual(kinds(S.plan(g, [closed]), "digest"), ["none"])

    def test_closed_digest_does_not_hide_a_new_item(self):
        g = gaps()
        _, body = S.digest_issue(g, [])
        items = S.digest_items(g)
        self.assertTrue(items)
        dropped = body.replace(items[0] + " ", "").replace(" " + items[0], "").replace(items[0], "")
        closed = issue(3, dropped, state="closed")
        a = [x for x in S.plan(g, [closed]) if x.target == "digest"]
        self.assertEqual([x.kind for x in a], ["create"])
        self.assertIn(items[0], a[0].reason)

    def test_closed_digest_without_item_list_does_not_hide_items(self):
        closed = issue(3, S.marker(S.MARK_DIGEST), state="closed")
        self.assertEqual(kinds(S.plan(gaps(), [closed]), "digest"), ["create"])

    def test_closed_issue_for_an_earlier_date_does_not_hide_a_later_one(self):
        closed = issue(7, S.marker(S.MARK_MEETING, "2026-12-15"), state="closed")
        self.assertEqual(kinds(S.plan(gaps(now=AFTER), [closed]), "meeting"), ["create"])

    def test_resolved_issue_does_not_hide_the_same_kind_of_need_later(self):
        closed = issue(7, S.marker(S.MARK_MEETING, "none") + "\n" + S.marker(S.MARK_RESOLVED), state="closed")
        self.assertEqual(kinds(S.plan(gaps(meeting_date=""), [closed]), "meeting"), ["create"])

    def test_person_closed_issue_is_marked_resolved_once_the_need_is_met(self):
        closed = issue(7, S.marker(S.MARK_MEETING, "none"), state="closed")
        a = [x for x in S.plan(gaps(now=BEFORE), [closed]) if x.target == "meeting"]
        self.assertEqual([(x.kind, x.number) for x in a], [("resolve", 7), ("none", None)])
        self.assertIn(S.MARK_RESOLVED, a[0].body)

    def test_pull_requests_with_the_marker_are_ignored(self):
        pr = issue(9, S.marker(S.MARK_DIGEST), pr=True)
        self.assertEqual(kinds(S.plan(gaps(), [pr]), "digest"), ["create"])

    def test_unreadable_issue_list_creates_nothing(self):
        a = S.plan(gaps(now=AFTER), None)
        self.assertTrue(all(x.kind == "none" for x in a))


class Applying(unittest.TestCase):
    def test_second_run_makes_no_changes(self):
        gh = FakeGitHub()
        g = gaps(now=AFTER)
        S.apply(S.plan(g, gh.issues()), gh, g)
        first = list(gh.writes)
        self.assertEqual([w[0] for w in first], ["create", "create"])
        digest = gh.store[2]
        self.assertIn("#1: ", digest["body"], "the digest lists the watch issue opened in the same run")
        S.apply(S.plan(g, gh.issues()), gh, g)
        self.assertEqual(gh.writes, first, "a repeat run must not create or edit anything")

    def test_full_cycle(self):
        gh = FakeGitHub()
        S.apply(S.plan(gaps(now=AFTER), gh.issues()), gh, gaps(now=AFTER))  # meeting passed: issue + digest
        meeting = next(i for i in gh.store.values() if S.MARK_MEETING in i["body"])
        S.apply(S.plan(gaps(now=AFTER), gh.issues()), gh, gaps(now=AFTER))  # repeat: no change
        S.apply(S.plan(gaps(now=BEFORE), gh.issues()), gh, gaps(now=BEFORE))  # date updated: closed
        self.assertEqual(gh.store[meeting["number"]]["state"], "closed")
        digest = next(i for i in gh.store.values() if S.MARK_DIGEST in i["body"])
        self.assertIn("### Open meeting-date issues\nNone.", digest["body"])
        self.assertEqual(sum(1 for i in gh.store.values() if S.MARK_DIGEST in i["body"]), 1)

    def test_closed_no_date_issue_blocks_only_its_own_episode(self):
        """A person closes the "no date" issue. While no date is set, nothing reopens. After a
        date is added and later removed again, that's a new need and gets a new issue."""
        gh = FakeGitHub()
        none_g = gaps(meeting_date="")
        S.apply(S.plan(none_g, gh.issues()), gh, none_g, ("meeting",))
        first = next(i for i in gh.store.values() if S.MARK_MEETING in i["body"])
        gh.edit(first["number"], state="closed")                     # closed by a person
        S.apply(S.plan(none_g, gh.issues()), gh, none_g, ("meeting",))
        self.assertEqual(sum(1 for i in gh.store.values() if S.MARK_MEETING in i["body"]), 1)
        up = gaps(now=BEFORE)                                         # a date is added
        S.apply(S.plan(up, gh.issues()), gh, up, ("meeting",))
        self.assertIn(S.MARK_RESOLVED, gh.store[first["number"]]["body"])
        self.assertEqual(gh.store[first["number"]]["state"], "closed")
        S.apply(S.plan(none_g, gh.issues()), gh, none_g, ("meeting",))  # removed again later
        meeting = [i for i in gh.store.values() if S.MARK_MEETING in i["body"]]
        self.assertEqual(len(meeting), 2)
        self.assertEqual(meeting[-1]["state"], "open")

    def test_auto_closed_issue_is_marked_resolved(self):
        gh = FakeGitHub()
        S.apply(S.plan(gaps(now=AFTER), gh.issues()), gh, gaps(now=AFTER))
        S.apply(S.plan(gaps(now=BEFORE), gh.issues()), gh, gaps(now=BEFORE))
        meeting = next(i for i in gh.store.values() if S.MARK_MEETING in i["body"])
        self.assertEqual(meeting["state"], "closed")
        self.assertIn(S.MARK_RESOLVED, meeting["body"])

    def test_only_runs_the_chosen_function(self):
        for only, expect in (("meeting", {"meeting"}), ("digest", {"digest"})):
            with self.subTest(only=only):
                gh = FakeGitHub()
                g = gaps(now=AFTER)
                S.apply(S.plan(g, gh.issues()), gh, g, (only,))
                made = {"meeting" if S.MARK_MEETING in i["body"] else "digest" for i in gh.store.values()}
                self.assertEqual(made, expect)

    def test_issues_are_unassigned(self):
        gh = FakeGitHub()
        S.apply(S.plan(gaps(now=AFTER), gh.issues()), gh, gaps(now=AFTER))
        self.assertTrue(all("assignees" not in i for i in gh.store.values()))


class ReportModeAndData(unittest.TestCase):
    def run_main(self, mode, gh):
        original = S.GitHub
        S.GitHub = lambda repo, token: gh
        env = {k: os.environ.get(k) for k in ("GITHUB_TOKEN", "GITHUB_REPOSITORY", "GITHUB_STEP_SUMMARY")}
        os.environ.update(GITHUB_TOKEN="x", GITHUB_REPOSITORY="example/repo")
        os.environ.pop("GITHUB_STEP_SUMMARY", None)
        with tempfile.TemporaryDirectory() as tmp:
            data = T.write(T.base(), Path(tmp))
            before = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in data.iterdir()}
            out = io.StringIO()
            try:
                with redirect_stdout(out):
                    code = S.main(["--mode", mode, "--data-dir", str(data), "--now", AFTER.isoformat()])
            finally:
                S.GitHub = original
                for k, v in env.items():
                    if v is None:
                        os.environ.pop(k, None)
                    else:
                        os.environ[k] = v
            after = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in data.iterdir()}
        return code, out.getvalue(), before, after

    def test_report_mode_never_writes(self):
        gh = FakeGitHub()
        code, out, _before, _after = self.run_main("report", gh)
        self.assertEqual(code, 0)
        self.assertEqual(gh.writes, [])
        self.assertIn("report only, no changes made", out)
        self.assertIn("Would open a new issue", out)

    def test_data_is_never_modified(self):
        for mode in ("report", "apply"):
            with self.subTest(mode=mode):
                _, _, before, after = self.run_main(mode, FakeGitHub())
                self.assertEqual(before, after)

    def test_apply_without_token_refuses(self):
        env = {k: os.environ.pop(k, None) for k in ("GITHUB_TOKEN", "GITHUB_REPOSITORY")}
        try:
            with redirect_stdout(io.StringIO()), unittest.mock.patch("sys.stderr", io.StringIO()):
                self.assertEqual(S.main(["--mode", "apply", "--data-dir", str(ROOT / "data")]), 2)
        finally:
            for k, v in env.items():
                if v is not None:
                    os.environ[k] = v


class Schedule(unittest.TestCase):
    def test_meeting_watch_daily_and_digest_weekly(self):
        wf = (ROOT / ".github" / "workflows" / "steward.yml").read_text()
        self.assertIn('- cron: "23 11 * * *"', wf)
        self.assertIn('- cron: "47 11 * * 1"', wf)
        self.assertIn('"23 11 * * *") only="--only meeting"', wf)
        self.assertIn('"47 11 * * 1") only="--only digest"', wf)
        commands = [ln for ln in wf.splitlines() if "python3 scripts/steward.py" in ln and not ln.lstrip().startswith("#")]
        self.assertEqual([c.strip() for c in commands], ["python3 scripts/steward.py --mode report $only"])
        self.assertNotRegex(wf, r"(?m)^\s+\w+: write")

    def test_report_names_the_functions_run(self):
        g = gaps()
        out = S.render([a for a in S.plan(g, []) if a.target == "digest"], g, "report", True, ("digest",))
        self.assertIn("**Functions run:** C. Open items digest", out)
        self.assertNotIn("A. Meeting date watch |", out)


class Wording(unittest.TestCase):
    def test_digest_separates_not_recorded_from_not_published(self):
        _, body = S.digest_issue(gaps(), [])
        recorded = body.index("## Not recorded in the tracker")
        published = body.index("## Not published, according to the tracker's records")
        self.assertLess(recorded, published)
        self.assertIn("isn't the same as information that hasn't been published", body)
        for heading in ("final vote totals not recorded", "Recorded as not yet voted on",
                        "NYC Public Schools response not recorded", "summary not written"):
            pos = body.index(heading)
            self.assertTrue(recorded < pos < published, heading)
        self.assertGreater(body.index("individual votes not published"), published)

    def test_meeting_issue_does_not_assume_no_date_was_announced(self):
        for g in (gaps(now=AFTER), gaps(meeting_date="")):
            _, body = S.meeting_issue(g.meeting)
            self.assertIn("none has been announced yet, or because one has been announced and not yet added", body)


    def test_issue_text_is_neutral_and_says_data_is_unchanged(self):
        texts = []
        for g in (gaps(now=AFTER), gaps(meeting_date=""), gaps(meeting_date="soon")):
            texts.append(S.meeting_issue(g.meeting))
        texts.append(S.digest_issue(gaps(), []))
        texts.append(S.digest_issue(gaps(now=AFTER), [{"number": 9, "title": "Next meeting date needed"}]))
        names = [f"{f} {k}" for k, f in zip(T.KEYS, T.FIRST)]
        for title, body in texts:
            text = (title + " " + body).lower()
            for word in S.V.NON_NEUTRAL_WORDS:
                self.assertNotRegex(text, r"(?<![\w-])" + word + r"(?![\w-])")
            for name in names:
                self.assertNotIn(name.lower(), text)
            self.assertRegex(text, r"doesn't change any data|never changes the data")
            # Steward text describes the tracker's records, never anyone's conduct or timing.
            self.assertNotRegex(text, r"\b(fail(ed|s|ure)? to|refus\w*|ignor\w*|neglect\w*|overdue|late|"
                                      r"delay\w*|still hasn't|should have|owed|behind|missing|waiting|"
                                      r"unresponsive|stall\w*)\b")


if __name__ == "__main__":
    unittest.main()
