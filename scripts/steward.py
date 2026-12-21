"""Tracker Steward: turns gaps in the tracker's data into GitHub issues for people to act on.

Two functions (see docs/STEWARD.md):

  A. Meeting date watch (daily). When the next meeting in data/meta.json has passed, or no
     date is set, one issue asks for the next date. When the date is updated, that issue is
     closed.
  C. Open items digest (weekly). One issue lists what the tracker hasn't recorded yet: final
     tallies, NYC Public Schools responses, summaries, and so on. It separates information
     the tracker hasn't recorded (it may already be published) from information the
     tracker's records show wasn't published. It is edited in place only when the list
     changes, so it doesn't send notifications.

A closed issue only stands for the need it was opened for. When that need is met, the
Steward notes it in the issue (hidden, no notification), so a later need of the same kind
gets a new issue instead of being blocked by an old, closed one.

It never changes the data. Every issue asks a person to check an official source.

Modes:
  report  (default) Reads the data and the repository's existing issues, then prints what it
          would do. Makes no changes. Needs only read access.
  apply   Carries out the plan through the GitHub API. Needs "issues: write". Not enabled in
          the workflow until the maintainer approves it.

--only meeting|digest runs one function (the workflow runs the meeting watch daily and the
digest weekly). Without it, both run.

Run locally (report only; without a token it can't see existing issues and says so):

    python3 scripts/steward.py

Only the Python standard library is used.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import os
import re
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate_data as V  # shared rules: meeting date format, allowed values

NEW_YORK = ZoneInfo("America/New_York")
# The site shows "Date to come" three hours after the meeting starts (year.js). Match it.
MEETING_GRACE = dt.timedelta(hours=3)

MARK_MEETING = "tracker-steward:meeting-date"
MARK_DIGEST = "tracker-steward:open-items-digest"
MARK_ITEMS = "tracker-steward:items"         # the digest's item list, to spot new items
MARK_RESOLVED = "tracker-steward:resolved"   # the need this issue was opened for was met
LABELS_MEETING = ["needs-verification"]
LABELS_DIGEST = ["needs-verification"]

MEETINGS_PAGE = "https://www.cecd2.net/meetings"
RESOLUTIONS_PAGE = "https://www.cecd2.net/passed-resolutions"
REPO_URL = (os.environ.get("GITHUB_SERVER_URL", "https://github.com") + "/"
            + os.environ.get("GITHUB_REPOSITORY", "amandapacchacommunity/cecd2-tracker"))


# ---------------------------------------------------------------- reading the data

@dataclass
class Meeting:
    status: str                 # "upcoming", "passed", "missing" or "unreadable"
    text: str = ""              # as written in meta.json
    when: dt.datetime | None = None
    key: str = ""               # identifies this meeting date in issue markers


@dataclass
class Gaps:
    meeting: Meeting
    tally_pending: list[dict] = field(default_factory=list)
    vote_pending: list[dict] = field(default_factory=list)
    no_response: list[dict] = field(default_factory=list)
    no_summary: list[dict] = field(default_factory=list)
    votes_not_posted: list[dict] = field(default_factory=list)


def read_meeting(meta: dict, now: dt.datetime) -> Meeting:
    text = ((meta or {}).get("next_meeting") or {}).get("date") or ""
    if not text.strip():
        return Meeting("missing", key="none")
    m = V.MEETING_DATE.fullmatch(text)
    if not m:
        return Meeting("unreadable", text=text, key="unreadable")
    hour = int(m[5]) % 12 + (12 if m[7] == "PM" else 0)
    when = dt.datetime(int(m[4]), V.MONTHS.index(m[2]) + 1, int(m[3]), hour, int(m[6]), tzinfo=NEW_YORK)
    status = "passed" if now > when + MEETING_GRACE else "upcoming"
    return Meeting(status, text=text, when=when, key=when.date().isoformat())


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return [{k: (v or "").strip() for k, v in row.items()} for row in csv.DictReader(fh)]


def find_gaps(data_dir: Path, now: dt.datetime) -> Gaps:
    meta = json.loads((data_dir / "meta.json").read_text(encoding="utf-8-sig"))
    resolutions = read_csv(data_dir / "resolutions.csv")
    votes = {r["number"]: r for r in read_csv(data_dir / "votes.csv")}
    details = json.loads((data_dir / "resolution-details.json").read_text(encoding="utf-8-sig"))

    gaps = Gaps(read_meeting(meta, now))
    for r in resolutions:
        n, result = r["number"], r["result"]
        if result == "Passed (tally pending)":
            gaps.tally_pending.append(r)
        if result == "Pending":
            gaps.vote_pending.append(r)
        if result.startswith("Passed"):
            d = details.get(n)
            if d is None:
                gaps.no_summary.append(r)
            elif not d.get("resp"):
                gaps.no_response.append(r)
        if result in ("Passed", "Failed"):
            v = votes.get(n, {})
            cells = [x for k, x in v.items() if k != "number"]
            if cells and all(x == "Not posted" for x in cells):
                gaps.votes_not_posted.append(r)
    return gaps


# ---------------------------------------------------------------- issue text (neutral, fixed templates)

def marker(kind: str, key: str = "") -> str:
    return f"<!-- {kind}{':' + key if key else ''} -->"


def res_line(r: dict) -> str:
    return f"- #{r['number']} ({r['date']}): {r['title']}"


def meeting_issue(meeting: Meeting) -> tuple[str, str]:
    if meeting.status == "passed":
        title = f"Next meeting date needed (the {meeting.when.strftime('%B')} {meeting.when.day} meeting has passed)"
        situation = (f"The next meeting on the site is **{meeting.text}**, which has passed, so the site "
                     "now shows \"Date to come\". The tracker doesn't have a later date. That may be because "
                     "none has been announced yet, or because one has been announced and not yet added here.")
    elif meeting.status == "missing":
        title = "Next meeting date needed (no date is set)"
        situation = ("The tracker has no next meeting date, so the site shows \"Date to come\". That may be "
                     "because none has been announced yet, or because one has been announced and not yet "
                     "added here.")
    else:
        title = "Next meeting date needs checking (the date can't be read)"
        situation = (f"The next meeting date in `data/meta.json` is \"{meeting.text}\", which isn't in the "
                     "required form, so the countdown can't use it.")
    body = f"""{marker(MARK_MEETING, meeting.key)}
{situation}

**To resolve:** once an official CECD2 source lists the next meeting (for example the [council's meetings page]({MEETINGS_PAGE})), update `next_meeting` in `data/meta.json` in a pull request that links that source. See [docs/DATA.md]({REPO_URL}/blob/main/docs/DATA.md#metajson). If no date has been announced yet, there's nothing to do. Please don't enter a date that no official source lists.

This issue closes automatically when the data shows an upcoming meeting.

<sub>Opened by Tracker Steward from the tracker's own data. It reports what the tracker hasn't recorded and doesn't change any data.</sub>"""
    return title, body


def digest_items(g: Gaps) -> list[str]:
    """Stable keys for the digest's items, so a new item can be told apart from old ones."""
    groups = [("tally", g.tally_pending), ("pending", g.vote_pending), ("response", g.no_response),
              ("summary", g.no_summary), ("not-posted", g.votes_not_posted)]
    return sorted(f"{kind}:{r['number']}" for kind, rows in groups for r in rows)


def listed_items(body: str) -> set[str]:
    m = re.search(r"<!-- " + MARK_ITEMS + r" ?([^>]*?) -->", body or "")
    return set(m.group(1).split()) if m else set()


def digest_issue(g: Gaps, open_watch: list[dict]) -> tuple[str, str]:
    def section(heading: str, note: str, rows: list[dict]) -> str:
        if not rows:
            return f"### {heading}\nNone right now.\n"
        return f"### {heading} ({len(rows)})\n{note}\n\n" + "\n".join(res_line(r) for r in rows) + "\n"

    m = g.meeting
    meeting_line = {
        "upcoming": f"**{m.text}** (upcoming).",
        "passed": f"**{m.text}** has passed. The tracker doesn't have a later date yet.",
        "missing": "The tracker has no next meeting date.",
        "unreadable": f"\"{m.text}\" can't be read. Check its format.",
    }[m.status]
    watch = "\n".join(f"- #{i['number']}: {i['title']}" for i in open_watch) or "None."
    body = f"""{marker(MARK_DIGEST)}
<!-- {MARK_ITEMS} {' '.join(digest_items(g))} -->
This list comes from the tracker's own data. It shows what **this tracker hasn't recorded**, which isn't the same as information that hasn't been published: some of it may already be public and just not added yet. It doesn't comment on the council, NYC Public Schools or any resolution.

Before anything changes, a person checks the official source. If the information has been published, it can be added in a pull request that links the source. If it hasn't been published yet, there's nothing to do.

### Next meeting
{meeting_line}

## Not recorded in the tracker
The tracker doesn't have this information. It may or may not have been published.

{section("Passed, final vote totals not recorded", f"The council lists these as passed. The tracker doesn't have their final vote totals. If the totals have been published (for example in the minutes or on [cecd2.net]({RESOLUTIONS_PAGE})), they can be added.", g.tally_pending)}
{section("Recorded as not yet voted on", "The tracker records these as Pending. If a vote has been held and its result published, it can be added.", g.vote_pending)}
{section("NYC Public Schools response not recorded", "The tracker doesn't have a response linked for these. If a response has been published (the council links them from its resolution pages), it can be added.", g.no_response)}
{section("Plain-language summary not written", "Work for the tracker only: a summary needs to be written from the council's published resolution document.", g.no_summary)}
## Not published, according to the tracker's records
{section("Vote totals published, individual votes not published", "The official record the tracker used gives the totals but not how each member voted. Nothing to do unless individual votes are published later.", g.votes_not_posted)}
### Open meeting-date issues
{watch}

To add anything here, open a pull request that links the official source. See [CONTRIBUTING.md]({REPO_URL}/blob/main/CONTRIBUTING.md).

<sub>Kept up to date weekly by Tracker Steward. This issue is edited in place only when the list changes, so it doesn't send notifications. It never changes the data.</sub>"""
    return "Open items in the tracker's records (weekly digest)", body


# ---------------------------------------------------------------- planning

@dataclass
class Action:
    kind: str          # "create", "update", "close", "none"
    target: str        # "meeting" or "digest"
    reason: str
    number: int | None = None
    title: str = ""
    body: str = ""
    labels: list[str] = field(default_factory=list)


def find_marked(issues: list[dict], mark: str) -> list[dict]:
    return [i for i in issues if mark in (i.get("body") or "") and "pull_request" not in i]


def is_resolved(i: dict) -> bool:
    return MARK_RESOLVED in (i.get("body") or "")


def with_resolved(i: dict) -> str:
    return (i.get("body") or "").rstrip() + "\n" + marker(MARK_RESOLVED)


def plan(g: Gaps, issues: list[dict] | None) -> list[Action]:
    """Decide what to do. `issues` is every issue in the repository (open and closed), or None
    if they couldn't be read, in which case nothing is created, to avoid duplicates."""
    actions: list[Action] = []
    if issues is None:
        return [Action("none", "meeting", "Existing issues couldn't be read, so nothing would be "
                       "created (to avoid duplicates)."),
                Action("none", "digest", "Existing issues couldn't be read.")]

    # A. Meeting date watch: one issue per need. A closed issue blocks a new one only while
    # the need it was opened for continues; once met, it's marked resolved.
    all_meeting = find_marked(issues, f"<!-- {MARK_MEETING}")  # any meeting date
    open_meeting = [i for i in all_meeting if i["state"] == "open"]
    if g.meeting.status == "upcoming":
        for i in open_meeting:
            actions.append(Action("close", "meeting", f"The data now shows an upcoming meeting ({g.meeting.text}).",
                                  number=i["number"], body=with_resolved(i)))
        for i in all_meeting:
            if i["state"] != "open" and not is_resolved(i):
                actions.append(Action("resolve", "meeting", "Closed by a person while a date was needed. Noting "
                                      "that the need has been met, so a future one gets its own issue.",
                                      number=i["number"], body=with_resolved(i)))
        if not open_meeting:
            actions.append(Action("none", "meeting", f"Next meeting is upcoming ({g.meeting.text}). Nothing to do."))
    else:
        mark = marker(MARK_MEETING, g.meeting.key)
        same = [i for i in find_marked(all_meeting, mark) if i["state"] == "open" or not is_resolved(i)]
        title, body = meeting_issue(g.meeting)
        if any(i["state"] == "open" for i in same):
            i = next(i for i in same if i["state"] == "open")
            actions.append(Action("none", "meeting", f"Issue #{i['number']} is already open for this.", number=i["number"]))
        elif same:
            actions.append(Action("none", "meeting", f"Issue #{same[0]['number']} for this need was closed by a "
                                  "person. Not reopening it while the same need continues.", number=same[0]["number"]))
        else:
            actions.append(Action("create", "meeting", f"The next meeting is {g.meeting.status}.", title=title,
                                  body=body, labels=LABELS_MEETING))
        for i in open_meeting:  # an older need's issue is superseded by this one
            if mark not in (i.get("body") or ""):
                actions.append(Action("close", "meeting", "Superseded by the issue for the current need.",
                                      number=i["number"], body=with_resolved(i)))

    # C. Open items digest: one issue, edited only when its content changes. If a person
    # closed it, a new one opens only when there's an item the closed one didn't list.
    planned_open = [i for i in open_meeting if not any(a.kind == "close" and a.number == i["number"] for a in actions)]
    title, body = digest_issue(g, planned_open)
    digests = sorted(find_marked(issues, marker(MARK_DIGEST)), key=lambda i: i["number"])
    open_digests = [i for i in digests if i["state"] == "open"]
    if open_digests:
        d = open_digests[0]
        if (d.get("body") or "").strip() == body.strip():
            actions.append(Action("none", "digest", f"Digest #{d['number']} is already up to date.", number=d["number"]))
        else:
            actions.append(Action("update", "digest", "The list has changed.", number=d["number"], title=title, body=body))
    elif digests:
        last = digests[-1]
        new = sorted(set(digest_items(g)) - listed_items(last.get("body") or ""))
        if new:
            actions.append(Action("create", "digest", f"Digest #{last['number']} was closed by a person, and "
                                  f"{len(new)} item(s) have appeared since that it didn't list: {', '.join(new)}.",
                                  title=title, body=body, labels=LABELS_DIGEST))
        else:
            actions.append(Action("none", "digest", f"Digest #{last['number']} was closed by a person and nothing new "
                                  "has appeared since. Not reopening it or opening a new one.", number=last["number"]))
    else:
        actions.append(Action("create", "digest", "No digest exists yet.", title=title, body=body, labels=LABELS_DIGEST))
    return actions


# ---------------------------------------------------------------- GitHub API

class GitHub:
    def __init__(self, repo: str, token: str, api: str = "https://api.github.com") -> None:
        self.repo, self.token, self.api = repo, token, api.rstrip("/")

    def _call(self, method: str, path: str, payload: dict | None = None):
        url = path if path.startswith("http") else f"{self.api}/repos/{self.repo}{path}"
        req = urllib.request.Request(url, method=method, data=json.dumps(payload).encode() if payload else None,
                                     headers={"Authorization": f"Bearer {self.token}",
                                              "Accept": "application/vnd.github+json",
                                              "X-GitHub-Api-Version": "2022-11-28",
                                              "User-Agent": "tracker-steward"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            link = resp.headers.get("Link", "")
            return json.loads(resp.read() or b"null"), link

    def issues(self) -> list[dict]:
        out, url = [], "/issues?state=all&per_page=100"
        while url:
            page, link = self._call("GET", url)
            out += page
            nxt = re.search(r'<([^>]+)>;\s*rel="next"', link)
            url = nxt.group(1) if nxt else ""
        return out

    def create(self, title: str, body: str, labels: list[str]) -> int:
        return self._call("POST", "/issues", {"title": title, "body": body, "labels": labels})[0]["number"]

    def edit(self, number: int, **fields) -> None:
        self._call("PATCH", f"/issues/{number}", fields)


def apply(actions: list[Action], gh: GitHub, g: Gaps, targets: tuple[str, ...] = ("meeting", "digest")) -> list[str]:
    """Carry out the meeting actions first, then plan the digest again from the updated issue
    list, so a newly opened watch issue is listed straight away and the next run has nothing
    to edit."""
    done = []
    for a in actions:
        if a.target != "meeting" or "meeting" not in targets:
            continue
        if a.kind == "create":
            n = gh.create(a.title, a.body, a.labels)
            done.append(f"Created #{n}: {a.title}")
        elif a.kind == "close":
            gh.edit(a.number, state="closed", state_reason="completed", body=a.body)
            done.append(f"Closed #{a.number}")
        elif a.kind == "resolve":
            gh.edit(a.number, body=a.body)   # hidden note; edits don't notify subscribers
            done.append(f"Noted #{a.number} as resolved")
    if "digest" not in targets:
        return done
    for a in plan(g, gh.issues()):
        if a.target != "digest":
            continue
        if a.kind == "create":
            n = gh.create(a.title, a.body, a.labels)
            done.append(f"Created #{n}: {a.title}")
        elif a.kind == "update":
            gh.edit(a.number, title=a.title, body=a.body)   # edits don't notify subscribers
            done.append(f"Updated #{a.number}")
    return done


# ---------------------------------------------------------------- output

def render(actions: list[Action], g: Gaps, mode: str, issues_read: bool, targets: tuple[str, ...]) -> str:
    verb = {"create": "Would open a new issue", "update": "Would edit", "close": "Would close",
            "resolve": "Would add a hidden resolved note to", "none": "No change"}
    if mode == "apply":
        verb.update(create="Open a new issue", update="Edit", close="Close", resolve="Add a hidden resolved note to")
    lines = ["## Tracker Steward", "",
             f"**Mode:** {'report only, no changes made' if mode == 'report' else 'apply'}",
             "**Functions run:** " + " and ".join({"meeting": "A. Meeting date watch",
                                                   "digest": "C. Open items digest"}[t] for t in targets), ""]
    if not issues_read:
        lines += ["Existing issues weren't read (no token), so nothing would be created.", ""]
    status = {"upcoming": "upcoming", "passed": "passed", "missing": "no date set",
              "unreadable": "can't be read"}[g.meeting.status]
    lines += [f"- Next meeting: {status}" + (f" ({g.meeting.text})" if g.meeting.text else ""),
              (f"- Not recorded in the tracker: final tallies {len(g.tally_pending)} · NYCPS responses "
               f"{len(g.no_response)} · summaries {len(g.no_summary)} · recorded as not yet voted "
               f"{len(g.vote_pending)}"),
              f"- Not published, per the tracker's records: individual votes for {len(g.votes_not_posted)}", "",
              "| Function | Action | Why |", "|---|---|---|"]
    for a in actions:
        label = "A. Meeting date watch" if a.target == "meeting" else "C. Open items digest"
        ref = f" #{a.number}" if a.number else ""
        lines.append(f"| {label} | {verb[a.kind]}{ref} | {a.reason} |")
    if "digest" in targets and any(a.kind == "create" and a.target == "meeting" for a in actions):
        lines += ["", "The digest will also list the meeting issue opened above."]
    previews = [a for a in actions if a.kind in ("create", "update") and a.title]
    for a in previews:
        lines += ["", f"<details><summary>Preview: {a.title}</summary>", "", a.body, "", "</details>"]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Tracker Steward: report gaps as GitHub issues.")
    ap.add_argument("--mode", choices=["report", "apply"], default="report")
    ap.add_argument("--only", choices=["meeting", "digest"],
                    help="run one function: the meeting watch (daily) or the digest (weekly)")
    ap.add_argument("--data-dir", default="data")
    ap.add_argument("--now", help=argparse.SUPPRESS)  # ISO time, for tests
    args = ap.parse_args(argv)

    now = dt.datetime.fromisoformat(args.now) if args.now else dt.datetime.now(dt.UTC)
    gaps = find_gaps(Path(args.data_dir), now)
    token, repo = os.environ.get("GITHUB_TOKEN", ""), os.environ.get("GITHUB_REPOSITORY", "")
    if args.mode == "apply" and not (token and repo):
        print("Apply mode needs GITHUB_TOKEN and GITHUB_REPOSITORY.", file=sys.stderr)
        return 2
    gh = GitHub(repo, token) if token and repo else None
    issues = None
    if gh:
        try:
            issues = gh.issues()
        except urllib.error.URLError as exc:
            print(f"Couldn't read existing issues ({exc}). Nothing will be created.", file=sys.stderr)
    targets = (args.only,) if args.only else ("meeting", "digest")
    actions = [a for a in plan(gaps, issues) if a.target in targets]
    report = render(actions, gaps, args.mode, issues is not None, targets)
    if args.mode == "apply" and issues is not None:
        report += "\n" + "\n".join(f"- {d}" for d in apply(actions, gh, gaps, targets)) + "\n"
    sys.stdout.write(report)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as fh:
            fh.write(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
