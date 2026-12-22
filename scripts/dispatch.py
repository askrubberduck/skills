#!/usr/bin/env python3
"""Run one reviewer seat end to end and record it in the dispatch ledger: a `pending` row before
launch, the CLI bounded by `[bounds].dispatch_timeout` with stdin closed, the output classified as a
verdict or an outage with its cause, and the row finalized on every exit. It refuses a round past
the recorded bound unless the owner's extension is given, a third or later review or
disposition round without a loop diagnosis, and reports a candidate the seat changed.
Stdlib only: no install step anywhere it runs.
"""

from __future__ import annotations

import argparse
import contextlib
import datetime
import fcntl
import hashlib
import json
import math
import os
import re
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import tomllib
import time
from pathlib import Path

DISPATCH_COLUMNS = ("id", "gate_id", "round", "date", "repo", "stage", "setup", "trust",
                    "candidate", "family", "model", "effort", "minutes", "tokens", "verdict",
                    "status", "outage")
DISPATCH_ENUMS = {
    # `disposition` is Broad's cross-family adjudication call: a dispatch, never a capture.
    "stage": {"review", "disposition", "plan", "proof", "break", "race", "rally", "roast"},
    # `shadow`: an extra reviewer that never counts toward the gate (kept for recorded rows).
    "setup": {"self-check", "independent", "broad", "race", "rally", "shadow"},
    "trust": {"0", "1"}, "status": {"pending", "final"}, "outage": {"0", "1"},
    "verdict": {"APPROVE", "REJECT", "NOTE", "DIFF", "CONCUR", "OBJECT"},
}
NUMERIC_COLUMNS = ("round", "minutes", "tokens")

VIA = {"openai": "codex", "google": "agy", "anthropic": "claude"}  # by the pin's family
# Only boundary lines carry results; body markup only guards against quoted boundary examples.
# A heading or bold marker around the label is allowed.
VERDICT_LINE = re.compile(
    r" {0,3}(?:#{1,6} +)?[*_]*(?:VERDICT[\s*_]*:[\s*_]*(?P<verdict>APPROVE|REJECT|NOTE|DIFF)"
    r"|PLAN[\s*_]*:[\s*_]*(?P<plan>CONCUR|OBJECT))[\s*_]*\.?\s*")
BARE_RESULT = re.compile(r"\s*[*_]*(?:APPROVE|REJECT|CONCUR|OBJECT|DIFF)[*_]*\.?\s*")
# Checked only when no verdict was found, first match wins: while credits are out, codex reports
# that before anything else, so a later pin rejection proves nothing.
OUTAGES = (("credits", r"out of credits|insufficient credits?|credit balance"),
           ("quota", r"quota|RESOURCE_EXHAUSTED"),  # before capacity: a quota message may carry 429
           ("capacity", r"at capacity|over capacity|overloaded|\b429\b|rate.?limit"),
           ("model rejected", r"not supported|unknown model|invalid model|model.not.found"),
           ("permission denied", r"permission\b[\s\S]{0,200}?\bdenied"))  # a wrapped message too
WATCHDOG = "--watchdog"  # internal: dispatch.py --watchdog <row json> runs a seat's watchdog
TOKENS = re.compile(r"tokens used\s*:?\s*(\d[\d,]*)", re.IGNORECASE)  # a count starts with a digit
# A stage with its own ceiling counts against it; review and disposition share the round bound.
REVIEW_STAGES = ("review", "disposition")
STAGE_BOUNDS = {"plan": "plan_rounds", "rally": "rally_turns", "roast": "roast_passes"}
# README's config block states these too; the distribution validator holds the two equal.
BOUND_DEFAULTS = {"review_rounds": 3, "trust_rounds": 2, "plan_rounds": 2, "roast_passes": 2,
                  "rally_turns": 10, "dispatch_timeout": "45m"}


def home() -> Path:
    return Path(os.environ.get("ASKRUBBERDUCK_HOME") or "~/.askrubberduck").expanduser()


def normalize_origin(url: str) -> str:
    """Both spellings of one remote name one repo: drop the transport, the login, the `.git`, and
    the scp-style colon standing in for the first slash."""
    url = url.strip().removesuffix("/").removesuffix(".git")
    _, _, url = url.rpartition("://")
    _, _, url = url.rpartition("@")
    host, colon, path = url.partition(":")
    return f"{host}/{path.lstrip('/')}" if colon and "/" in path else url


def default_origin() -> str | None:
    try:
        done = subprocess.run(["git", "remote", "get-url", "origin"], capture_output=True,
                              text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return None
    return normalize_origin(done.stdout) if done.returncode == 0 else None


def load_config(repo: str | None = None) -> dict:
    """Flattened: sections collapse into one namespace because a repo override table carries keys
    from any of them, and lists replace wholesale rather than merging."""
    try:
        raw = tomllib.loads((home() / "config.toml").read_text())
    except (OSError, tomllib.TOMLDecodeError):
        return {}
    config: dict = {}
    for key, value in raw.items():
        if key != "repo" and isinstance(value, dict):
            config.update(value)
        elif key != "repo":
            config[key] = value
    if repo:
        config.update(raw.get("repo", {}).get(repo, {}))
    return config


def arm_of(reviewer: str) -> tuple[str, str, str]:
    parts = reviewer.split(":")
    return (parts[0], parts[1] if len(parts) > 1 else "-", parts[2] if len(parts) > 2 else "-")


def number(value: str) -> float | None:
    # `-` is unknown, not zero. A negative minute or token count is malformed, so unknown too.
    try:
        parsed = float(value)
    except ValueError:
        return None
    return parsed if parsed >= 0 else None


def validate_row(line: int, row: dict) -> bool:
    bad = [c for c in NUMERIC_COLUMNS if c in row and row[c] != "-" and number(row[c]) is None]
    if bad:
        print(f"dispatches.tsv:{line}: not a non-negative number in {', '.join(bad)}",
              file=sys.stderr)
    return not bad


def read_dispatches() -> list[dict]:
    path = home() / "dispatches.tsv"
    try:
        # rows end only at a newline: splitlines would also break at U+2028 and its kin in a field
        lines = path.read_text(encoding="utf-8").removesuffix("\n").split("\n")
    except FileNotFoundError:
        if path.is_symlink() or home().is_symlink():  # dangling: configured, not absent
            raise SystemExit(f"{path}: dangling symlink")
        return []
    except OSError as error:
        raise SystemExit(f"{path}: {error.strerror}")  # an unread table is no answer, not an empty one
    except UnicodeDecodeError as error:
        raise SystemExit(f"{path}: not UTF-8 ({error.reason} at byte {error.start})")
    # written as plain tab-joined fields: no quoting, no field limit, so no csv parser on the way back
    reader = (line.split("\t") for line in lines)
    if next(reader, None) != list(DISPATCH_COLUMNS):
        raise SystemExit(f"{path}:1: header does not match {', '.join(DISPATCH_COLUMNS)}")
    rows = []
    for line, values in enumerate(reader, start=2):
        if len(values) != len(DISPATCH_COLUMNS):
            print(f"dispatches.tsv:{line}: {len(values)} columns, expected {len(DISPATCH_COLUMNS)}",
                  file=sys.stderr)
            continue
        row = dict(zip(DISPATCH_COLUMNS, values))
        row["repo"] = normalize_origin(row["repo"])  # rows from before `--repo` was normalized
        bad = [c for c, allowed in DISPATCH_ENUMS.items() if row[c] != "-" and row[c] not in allowed]
        if bad:
            print(f"dispatches.tsv:{line}: unknown value in {', '.join(bad)}", file=sys.stderr)
            continue
        if validate_row(line, row):
            rows.append(row)
    return rows


def seconds(value: str) -> float:
    match = re.fullmatch(r"(\d+(?:\.\d+)?)([smh]?)", value.strip())
    if not match:
        raise SystemExit(f"[bounds].dispatch_timeout: not a duration: {value!r}")
    return float(match[1]) * {"": 1, "s": 1, "m": 60, "h": 3600}[match[2]]


# Put before every agy seat's brief, whatever it asks: a seat that tries to run a project's tests finds no installed
# dependencies and no sockets in the sandbox, asks to leave it, and headless agy ends it with no answer (probe
# 2026-11-02: `bun test`, then a hostd started from source, then BypassSandbox auto-denied). First, so the brief's
# own format instruction stays last; no format of its own, so the answer's first and last lines stay the brief's.
def agy_limits(dirs: list[str]) -> str:
    return ("Your limits in this session. You can read files only under: " + (", ".join(dirs) or "your working folder")
            + ". Commands run in a "
            "sandbox with no network, no sockets and none of the project's dependencies installed; a command that needs "
            "any of them, or asks to leave the sandbox, ends this session with no answer. So do not run the project's "
            "tests, builds or servers; judge by reading.\n\n---\n\n")


def transport(via: str, family: str, model: str, effort: str, prompt: str, workdir: Path,
              add_dirs: list[str], limit: float) -> list[str]:
    dirs = [part for d in add_dirs for part in ("--add-dir", str(Path(d).resolve()))]
    if via == "codex":
        reasoning = ["-c", f"model_reasoning_effort={effort}"] if effort != "-" else []
        return ["codex", "exec", "-m", model, *reasoning, "-s", "workspace-write", "-C",
                str(workdir), "--skip-git-repo-check", *dirs, prompt]
    if via == "claude":
        reasoning = ["--effort", effort] if effort != "-" else []
        return ["claude", "-p", "--model", model, *reasoning, "--permission-mode", "plan",
                "--permission-prompts", "none", "--setting-sources", "project", "--safe-mode",
                "--no-session-persistence", "--tools", "Read,Glob,Grep", "--strict-mcp-config",
                "--mcp-config", '{"mcpServers":{}}', *dirs, "--", prompt]
    # agy takes the effort as part of the model id: `gemini-3.1-pro-high`
    pinned = model if effort == "-" else f"{model}-{effort}"
    # headless agy ends the seat on any permission it would ask for. The seat's settings run every
    # command in the sandbox and allow reading the --add-dir folders; the sandbox refuses network,
    # reads outside the workspace and writes but directly under /tmp (live probes 2026-10-13).
    # No `--mode plan`: agy 1.4.12 expands it into a `/plan` turn that must write a plan artifact,
    # which headless denies (probe 2026-10-31); without that mode a review seat needs no write.
    return ["agy", "--model", pinned, "--disable-slash-commands", "--sandbox", *dirs,
            "--print-timeout", f"{math.ceil(limit)}s", "-p",
            agy_limits([str(Path(d).resolve()) for d in add_dirs]) + prompt]


def classify(text: str, via: str, timed_out: bool, code: int, log: str = "") -> tuple[str, str]:
    """(verdict, outage cause). A seat that timed out or exited nonzero is an outage whatever it
    printed — a verdict before the crash belongs to a review that never finished; otherwise a found
    verdict is never an outage, whatever else the output says."""
    lines = text.splitlines()
    body = [i for i, line in enumerate(lines) if line.strip()]
    results = []
    boundaries = set(body[:1] + body[-1:])
    fence = None
    quoted = False
    for i, line in enumerate(lines):
        marker = re.match(r"^ {0,3}(`{3,}|~{3,})", line)
        if marker:
            if fence is None:
                fence = marker[1]
            elif (marker[1][0] == fence[0] and len(marker[1]) >= len(fence)
                  and not line[marker.end():].strip()):
                fence = None
            continue
        if fence is not None:
            pass
        elif line.lstrip().startswith(">"):
            quoted = True
        elif not line.strip() or re.match(r"^ {0,3}#{1,6} ", line):
            quoted = False  # a heading starts a new block, not a quote continuation
        if i not in boundaries:
            continue
        if fence is not None or quoted:
            if VERDICT_LINE.fullmatch(line) or BARE_RESULT.fullmatch(line):
                results.append(None)  # a result that may be an example cannot be dropped silently
            continue
        if match := VERDICT_LINE.fullmatch(line):
            results.append(match["verdict"] or match["plan"])
        elif BARE_RESULT.fullmatch(line):
            results.append(None)  # an unlabeled result conflicts with a labeled one
    results = list(dict.fromkeys(results))
    verdict = results[0] if len(results) == 1 else None
    if timed_out:
        return "-", "timeout"
    if verdict and code == 0:
        return verdict, ""
    answer = "\n".join(lines)
    # a seat that answered and exited cleanly is judged by its answer, not its log
    seen = text if text.strip() and code == 0 else text + "\n" + log
    for cause, pattern in OUTAGES:
        if re.search(pattern, seen, re.IGNORECASE):
            return "-", cause
    if code != 0:
        return "-", f"exit {code}"
    return "-", "ambiguous verdict" if len(results) > 1 else "no verdict" if answer.strip() else "empty output"


def tokens_of(text: str) -> str:
    found = TOKENS.findall(text)
    return found[-1].replace(",", "") if found else "-"


def snapshot(checkout: str) -> list[str]:
    """HEAD, the status lines, and a digest of the bytes behind them: a reviewed candidate is often
    a dirty worktree, and a second edit to an already-modified file leaves the status unchanged."""
    def git(*argv: str) -> bytes:
        return subprocess.run(["git", "-C", checkout, *argv], capture_output=True, check=True).stdout

    head = git("rev-parse", "HEAD").decode().strip()
    status = git("status", "--porcelain=v1", "-uall").decode()
    content = hashlib.sha256(git("diff", "HEAD", "--binary"))
    for name in git("ls-files", "-o", "--exclude-standard", "-z").split(b"\0"):
        if name:
            content.update(name + b"\0" + (Path(checkout) / name.decode()).read_bytes())
    return [f"HEAD {head}", *status.splitlines(), f"content {content.hexdigest()[:12]}"]


def bad_values(row: dict) -> list[str]:
    bad = [c for c, allowed in DISPATCH_ENUMS.items() if row[c] != "-" and row[c] not in allowed]
    # one physical row per record: anything splitlines() breaks at would split it (record, ledger)
    bad += [c for c, value in row.items() if not value or "\t" in value
            or value.splitlines() != [value]]
    return bad if validate_row(0, row) else bad + ["numbers"]


@contextlib.contextmanager
def locked_ledger():
    """The home directory is the lock, not the table: the table is replaced on every write, and a
    lock on a replaced file guards nothing."""
    home().mkdir(parents=True, exist_ok=True)
    fd = os.open(home(), os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield home() / "dispatches.tsv"
    finally:
        os.close(fd)


def record(row: dict, new: bool, if_pending: bool = False) -> bool:
    """Append `row`, or replace the line carrying its id; False when a new row's id is taken, or,
    with `if_pending`, when its row is no longer pending."""
    if bad_values(row):
        raise ValueError(f"refusing to write {', '.join(bad_values(row))}: {row}")
    line = "\t".join(row[c] for c in DISPATCH_COLUMNS) + "\n"
    with locked_ledger() as path:
        try:  # rows end only at a newline, as read_dispatches reads them
            text = path.read_text(encoding="utf-8")
            lines = [f"{line}\n" for line in text.removesuffix("\n").split("\n")] if text else []
        except FileNotFoundError:
            lines = []
        lines = lines or ["\t".join(DISPATCH_COLUMNS) + "\n"]
        lines[-1] = lines[-1] if lines[-1].endswith("\n") else lines[-1] + "\n"
        ids = [other.split("\t", 1)[0] for other in lines]
        if new and row["id"] in ids[1:]:
            return False
        if if_pending and (row["id"] not in ids[1:] or lines[ids.index(row["id"], 1)].rstrip(
                "\n").split("\t")[DISPATCH_COLUMNS.index("status")] != "pending"):
            return False
        if not new and row["id"] in ids[1:]:
            lines[ids.index(row["id"], 1)] = line
        else:  # a new row, or a pending one somebody removed while the seat ran
            lines.append(line)
        target = path.resolve()  # a symlinked table stays a symlink
        spare = target.with_name(f".{target.name}.{os.getpid()}")
        spare.write_text("".join(lines), encoding="utf-8")
        os.replace(spare, target)
    return True


def stop(child: subprocess.Popen) -> None:
    """Kill the seat's whole process group and wait until it is gone: a seat still writing after
    the wait returns hands the next reader a shared file."""
    # ponytail: the leader is reaped while its group may live on; a new process taking the group's id
    # inside one 50 ms poll would need the pid space to wrap around first.
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(child.pid, sig)
        except (ProcessLookupError, PermissionError):
            return
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            child.poll()  # reap the leader, or its zombie keeps the group alive
            try:
                os.killpg(child.pid, 0)
            except (ProcessLookupError, PermissionError):  # macOS: EPERM once only zombies remain
                return
            time.sleep(0.05)
    raise RuntimeError(f"process group {child.pid} survived SIGKILL")


def codex_env(home: Path, rival: bool) -> dict[str, str]:
    """A codex seat's environment: `home` as CODEX_HOME holding only the owner's login, so the
    owner's AGENTS.md, config, plugins, memories and skills stay out. A review seat also gets it as
    HOME, which hides ~/.agents/skills; a rival keeps HOME, and those skills, for the owner's
    toolchains."""
    login = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "auth.json"
    if login.exists():  # a link, not a copy: a token the seat refreshes stays the owner's login
        (home / "auth.json").symlink_to(login.resolve())
    return {**os.environ, "CODEX_HOME": str(home), **({} if rival else {"HOME": str(home)})}


def agy_env(home: Path, reads: list[str]) -> dict[str, str]:
    """An agy seat's environment: `home` as HOME, holding only the owner's login, so the owner's
    ~/.gemini/config rules and skills stay out. The login is two files under ~/.gemini plus the
    keychain, which macOS finds under HOME. The seat may read `reads`, its --add-dir folders."""
    owner = Path.home()
    (home / ".gemini").mkdir()
    (home / "Library").mkdir()
    for part in (".gemini/oauth_creds.json", ".gemini/google_accounts.json", "Library/Keychains"):
        if (owner / part).exists():  # links, not copies: a refreshed token stays the owner's
            (home / part).symlink_to((owner / part).resolve())
    settings = home / ".gemini" / "antigravity-cli" / "settings.json"
    settings.parent.mkdir()
    # agy's built-in skills unpack into the seat's home, and `brain` holds the logs of the seat's own
    # commands, which it reads back (probe 2026-10-31); reading either must not end the seat, while
    # the rest of the home, the login links, stays out of the file tool's reach
    readable = [(settings.parent / part).resolve() for part in ("builtin", "brain")]
    readable += [Path(d).resolve() for d in reads]
    # proceed-in-sandbox runs every command in the sandbox unasked and asks before BypassSandbox,
    # which headless denies; a command(*) grant would approve the bypass too (probes 2026-10-13)
    settings.write_text(json.dumps({
        "toolPermission": "proceed-in-sandbox", "enableTerminalSandbox": True,
        "permissions": {"allow": [f"read_file({p})" for p in readable]}}))
    return {**os.environ, "HOME": str(home)}


def guard(row: dict, home: Path | None) -> subprocess.Popen | None:
    """Start the seat's watchdog, which writes `row` pending; None when its id is taken. From here on,
    however dispatch ends, even by SIGKILL, the watchdog sees EOF on its stdin, stops the seat,
    finalizes a row left pending and removes the seat's `home`."""
    watchdog = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), WATCHDOG,
                                 json.dumps(row), str(home or "")], stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE,
                                text=True, start_new_session=True)
    recorded = watchdog.stdout.readline()
    if not recorded:
        raise OSError("the seat's watchdog could not write its row")
    recorded = json.loads(recorded)
    if isinstance(recorded, dict):
        raise OSError(recorded["error"])
    if recorded:
        return watchdog
    watchdog.stdin.close()
    watchdog.wait()
    return None


def launch(watchdog: subprocess.Popen, argv: list[str], out: Path, limit: float, workdir: Path,
           env: dict[str, str] | None) -> tuple[bool, int]:
    """Run the seat under its watchdog: (whether the limit ended the seat, its exit code)."""
    watchdog.stdin.write(json.dumps({"argv": argv, "out": str(out), "limit": limit,
                                     "workdir": str(workdir),
                                     "env": env if env is not None else dict(os.environ)}) + "\n")
    watchdog.stdin.flush()
    result = watchdog.stdout.readline()
    if not result:
        raise OSError("the seat's watchdog ended without a result")
    result = json.loads(result)
    if "error" in result:
        raise OSError(result["error"])
    return result["timed_out"], result["code"]


def watch(row_json: str, home: str) -> int:
    """The watchdog: write the pending row, start the seat in its own group, stop it at the limit,
    report to dispatch, then wait for dispatch to finish; if dispatch went away first, stop the seat
    and finalize the row as cancelled. Either way it removes the seat's `home`: a cancel ends
    dispatch with no cleanup of its own."""
    try:
        return guarded(json.loads(row_json))
    finally:
        if home:
            shutil.rmtree(home, ignore_errors=True)


def guarded(row: dict) -> int:
    started = time.time()
    # a cancel meant for dispatch (pkill, a tree kill) must leave the watchdog to clean up. A handler,
    # not SIG_IGN: exec resets a handler to the default, so the seat still gets its SIGTERM
    for sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
        signal.signal(sig, lambda *_: None)
    signal.signal(signal.SIGCHLD, signal.SIG_DFL)  # an inherited SIG_IGN would reap the seat for us
    try:
        recorded = record(row, new=True)
    except OSError as error:  # the ledger is unwritable: dispatch reports it as the outage
        recorded = {"error": str(error)}
    if recorded is not True:
        with contextlib.suppress(OSError):  # unbuffered: a dispatch already gone leaves nothing to flush
            os.write(sys.stdout.fileno(), (json.dumps(recorded) + "\n").encode())
        return 0
    try:
        print(json.dumps(True), flush=True)
        spec = sys.stdin.readline()  # cut short, without its newline: dispatch died writing it
        serve(json.loads(spec) if spec.endswith("\n") else None)
        while os.read(sys.stdin.fileno(), 1):  # until dispatch is done with its row
            pass
    except OSError:  # BrokenPipeError included: dispatch is gone
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())  # no flush error at exit
    finally:  # dispatch ended without finalizing the row: a cancel
        row.update(minutes=str(math.ceil((time.time() - started) / 60)), verdict="-",
                   status="final", outage="-")
        record(row, new=False, if_pending=True)
    return 0


def serve(spec: dict | None) -> None:
    """Run the seat `spec` names in its own group until it exits, the limit passes or dispatch goes
    away; stop the group, then report to dispatch. None: dispatch went away before the seat."""
    if spec is None:
        return
    try:
        sink = open(spec["out"], "w")
        seat = subprocess.Popen(spec["argv"], stdin=subprocess.DEVNULL, stdout=sink,
                                stderr=subprocess.STDOUT, cwd=spec["workdir"], env=spec["env"],
                                start_new_session=True)
    except OSError as error:  # the CLI is missing: dispatch reports it as the outage
        print(json.dumps({"error": str(error)}), flush=True)
        return
    try:
        with sink:  # closed only once the seat is stopped: a failed close cannot skip the stop
            deadline = time.monotonic() + spec["limit"]
            timed_out = gone = False
            try:
                while seat.poll() is None:
                    if time.monotonic() > deadline:
                        timed_out = True
                        break
                    if select.select([sys.stdin], [], [], 0.05)[0] and not os.read(sys.stdin.fileno(), 1):
                        gone = True  # EOF: dispatch is gone
                        break
            finally:
                stop(seat)
    except RuntimeError as error:  # the group survived SIGKILL: dispatch reports it as the outage
        print(json.dumps({"error": str(error)}), flush=True)
        return
    if not gone:
        print(json.dumps({"timed_out": timed_out, "code": -1 if timed_out else seat.returncode}),
              flush=True)


def capture(workdir: Path, base: str, dest: Path) -> str:
    """`add -A`, then the diff against `base`, landed whole: a reader never sees half a diff.
    "" when it landed, else the outage cause."""
    spare = dest.with_name(f".{dest.name}.{os.getpid()}")
    try:
        subprocess.run(["git", "-C", str(workdir), "add", "-A"], capture_output=True, check=True)
        with spare.open("wb") as sink:
            subprocess.run(["git", "-C", str(workdir), "diff", "--binary", base], stdout=sink,
                           stderr=subprocess.DEVNULL, check=True)
        if not spare.stat().st_size:
            return "empty diff"
        os.replace(spare, dest)
        return ""
    except (OSError, subprocess.CalledProcessError):
        return "diff capture failed"
    finally:
        spare.unlink(missing_ok=True)


def refuse(reason: str) -> int:
    print(f"refused: {reason}", file=sys.stderr)
    return 2


def run_seat(args) -> int:
    repo = args.repo or default_origin()
    if repo is None:
        return refuse("no origin resolved: pass --repo <origin>")
    config = load_config(repo)
    family, model, effort = arm_of(args.pin)
    via = VIA.get(family)
    if via is None or model == "-":
        return refuse(f"no transport for pin {args.pin!r}: pass family:model[:effort], family "
                      f"{' or '.join(VIA)}")
    if args.workdir == "":  # an unset $WT expands to nothing; the seat would run in scratch
        return refuse("--workdir is empty")
    if args.workdir and via == "agy":
        return refuse("agy seats review, they are not rivals: a --workdir seat, "
                      "a race or rally rival, needs codex")
    if args.workdir and via == "claude":
        return refuse("claude review seats are read-only: a --workdir seat needs codex")
    if (args.diff_base, args.diff_out) != (None, None):
        if not (args.diff_base and args.diff_out):
            return refuse("--diff-base and --diff-out each take a value, and go together")
        if not args.workdir:
            return refuse("--diff-out needs --workdir: the diff is of the seat's worktree")
    row_id = args.id or f"{args.gate}-r{args.round}-{args.stage}-{model}"

    trust = args.trust == "1"
    key = STAGE_BOUNDS.get(args.stage, "trust_rounds" if trust else "review_rounds")
    limit = int(config.get(key, BOUND_DEFAULTS[key]))
    # Renumbering, or switching between review and disposition, does not reset the bound: the
    # gate's recorded rounds count too.
    same = REVIEW_STAGES if args.stage in REVIEW_STAGES else (args.stage,)
    rounds = {d["round"] for d in read_dispatches()
              if d["repo"] == repo and d["gate_id"] == args.gate and d["stage"] in same}
    rounds |= {str(args.round)}
    reached = max(args.round, len(rounds))
    # duck-run's circuit breaker: the prose rule alone let owners be offered bare extra rounds, so
    # the diagnosis is asked for before, and alongside, the owner's extension.
    diagnosis = (args.diagnosis or "").strip()
    diagnose = ("" if args.stage not in REVIEW_STAGES or reached < 3 or diagnosis else
                f"round {reached} needs --diagnosis: the loop's cause and its route (frame, plan, "
                "race or rally, decide), or why another round will shrink it")
    if reached > limit and not args.extended:
        return refuse(f"round {reached} is past the bound of {limit}; the owner's words go in "
                      "--extended" + (f"; {diagnose}" if diagnose else ""))
    if diagnose:
        return refuse(diagnose)

    try:
        prompt = Path(args.prompt).read_text(encoding="utf-8")
        before = snapshot(args.candidate) if args.candidate else None
    except (OSError, UnicodeDecodeError, subprocess.CalledProcessError) as error:
        return refuse(f"unreadable input: {error}")
    timeout = seconds(str(config.get("dispatch_timeout", BOUND_DEFAULTS["dispatch_timeout"])))
    out = Path(args.out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    workdir = Path(args.workdir).resolve() if args.workdir else out.parent
    if not workdir.is_dir():
        return refuse(f"--workdir is not a directory: {workdir}")
    if out.exists() and not out.is_file():
        return refuse(f"--out is not a regular file: {out}")
    if args.diff_out and Path(args.diff_out).is_dir():
        return refuse(f"--diff-out names a directory: {args.diff_out}")
    if args.diff_out and not Path(args.diff_out).resolve().parent.is_dir():
        return refuse(f"--diff-out's directory does not exist: {args.diff_out}")
    if args.diff_base and subprocess.run(
            ["git", "-C", str(workdir), "rev-parse", "--verify", f"{args.diff_base}^{{commit}}"],
            capture_output=True).returncode:
        return refuse(f"--diff-base is not a commit in {workdir}: {args.diff_base}")
    argv = transport(via, family, model, effort, prompt, workdir, args.add_dir, timeout)
    # codex's log echoes the prompt and repeats the answer; its last message is the answer alone
    answer = out.with_name(out.name + ".answer") if via == "codex" else out
    if via == "codex":
        argv[2:2] = ["--output-last-message", str(answer)]
    candidate = (before[0].removeprefix("HEAD ")[:7] if before else "") or "-"
    row = dict(id=row_id, gate_id=args.gate, round=str(args.round),
               date=datetime.date.today().isoformat(), repo=repo, stage=args.stage,
               setup=args.setup, trust=args.trust, candidate=candidate, family=family,
               model=model, effort=effort, minutes="-", tokens="-", verdict="-",
               status="pending", outage="-")
    if bad_values(row):
        return refuse(f"not a ledger value in {', '.join(bad_values(row))}")
    isolated = Path(tempfile.mkdtemp(prefix=f"askrubberduck-{via}-")) if via != "claude" else None
    watchdog = guard(row, isolated)  # the watchdog owns `isolated` from here, cancels included
    if watchdog is None:
        return refuse(f"{row_id} is already recorded; a rerun takes a new --id")
    if reached > limit:
        print(f"extended past the bound of {limit} rounds by the owner: {args.extended}")
    if diagnosis:
        print(f"loop diagnosis: {diagnosis}")

    started = time.monotonic()
    verdict, cause, moved = "-", "crashed", []
    diff = Path(args.diff_out).resolve() if args.diff_out else None
    try:
        if diff:
            diff.unlink(missing_ok=True)  # a reader waiting for it must not take a stale one
        answer.unlink(missing_ok=True)  # a stale answer from an earlier run is no answer
        env = (codex_env(isolated, rival=bool(args.workdir)) if via == "codex"
               else agy_env(isolated, args.add_dir) if isolated else None)
        timed_out, code = launch(watchdog, argv, out, timeout, workdir, env)
        text = out.read_text(encoding="utf-8", errors="replace")
        reply = answer.read_text(encoding="utf-8", errors="replace") if answer.exists() else ""
        found, cause = classify(reply, via, timed_out, code, text)
        if diff and found != "-" and (failed := capture(workdir, args.diff_base, diff)):
            found, cause = "-", failed
        verdict = found  # only now: a cancel during the capture records a cancel, not a verdict
        row["tokens"] = tokens_of(text)
        if before is not None:
            after = snapshot(args.candidate)
            moved = [f"- {line}" for line in before if line not in after]
            moved += [f"+ {line}" for line in after if line not in before]
    finally:
        row.update(minutes=str(math.ceil((time.monotonic() - started) / 60)), verdict=verdict,
                   status="final", outage="0" if verdict != "-" else "1")
        record(row, new=False)
        watchdog.stdin.close()  # done with the row: the watchdog may leave
        watchdog.wait()
    for line in moved:
        print(f"candidate moved: {line}")
    print(f"{row_id} {verdict if verdict != '-' else f'outage: {cause}'} {row['minutes']}m")
    return 3 if moved else 0 if verdict != "-" else 1


def main(argv: list[str] | None = None) -> int:
    # A cancel ends dispatch where it stands; the seat's watchdog stops the seat and finalizes the
    # row. SIGINT included (no KeyboardInterrupt), and whatever the caller had them set or blocked.
    cancels = {signal.SIGTERM, signal.SIGHUP, signal.SIGINT}
    for sig in cancels:
        signal.signal(sig, signal.SIG_DFL)
    signal.pthread_sigmask(signal.SIG_UNBLOCK, cancels)
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--gate", required=True, help="gate id")
    parser.add_argument("--round", required=True, type=int, help="this gate's round, from 1")
    parser.add_argument("--stage", required=True, choices=sorted(DISPATCH_ENUMS["stage"]))
    parser.add_argument("--setup", required=True, choices=sorted(DISPATCH_ENUMS["setup"]))
    parser.add_argument("--trust", required=True, choices=sorted(DISPATCH_ENUMS["trust"]))
    parser.add_argument("--pin", required=True,
                        help="family:model[:effort], as config.toml spells it")
    parser.add_argument("--prompt", required=True,
                        help="UTF-8 brief file path; its contents become the CLI prompt argument")
    parser.add_argument("--out", required=True,
                        help="the seat's output file; its directory is the scratch dir")
    parser.add_argument("--repo", type=normalize_origin, help="default: this checkout's origin")
    parser.add_argument("--candidate", help="checkout the seat must not change")
    parser.add_argument("--workdir", help="the seat's working directory; default: --out's")
    parser.add_argument("--add-dir", action="append", default=[], help="material directory")
    parser.add_argument("--diff-base", help="with --diff-out: the base SHA the worktree diffs from")
    parser.add_argument("--diff-out", help="after a verdict, the --workdir diff lands here")
    parser.add_argument("--extended", help="the owner's words extending the round bound")
    parser.add_argument("--diagnosis", help="the loop diagnosis a third or later round needs")
    parser.add_argument("--id", help="row id; default: <gate>-r<round>-<stage>-<model>")
    args = parser.parse_args(argv)
    if args.round < 1:
        parser.error("--round counts from 1")
    try:
        return run_seat(args)
    except OSError as error:  # the CLI is missing or the scratch dir unwritable; the row is final
        print(f"outage: {error}")
        return 1


if __name__ == "__main__":
    if sys.argv[1:2] == [WATCHDOG]:
        raise SystemExit(watch(sys.argv[2], sys.argv[3]))
    raise SystemExit(main())
