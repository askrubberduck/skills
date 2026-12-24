#!/usr/bin/env python3
"""Validate the structure of the cross-host askrubberduck skill/plugin distribution.

Structure only: what exists, what links to what, what shape a file has, and whether generated
files match their source. This gate never judges content — not wording, not length, not whether
a description reads well. A host that fails to *load* a skill is this script's problem; a skill
that loads and reads badly is a review's problem.

Stdlib only, deliberately: CI runs `setup-python` with no install step, so a dependency here is
a dependency the gate has to grow a pip step for.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path
from typing import Any, Callable

NAME = "askrubberduck"
SKILLS = "plugin/skills"
SETUP = "setup"  # skills that only a GitHub install or a linked clone loads
SKILL_FOLDERS = ["./plugin/skills/", "./setup/"]
# Fixed by convention and not this gate's business beyond parsing: a manifest that loads is a
# manifest install can read. What it says is set; that it is JSON is what can break.
MANIFESTS = (
    ".codex-plugin/plugin.json",
    "plugin/.claude-plugin/plugin.json",
    ".agents/plugins/marketplace.json",
    ".claude-plugin/marketplace.json",
)


def load_json(root: Path, relative: str, errors: list[str]) -> dict[str, Any]:
    try:
        value = json.loads((root / relative).read_text())
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"{relative}: invalid or unreadable JSON: {exc}")
        return {}
    if not isinstance(value, dict):
        errors.append(f"{relative}: root must be an object")
        return {}
    return value


def check_codex(codex: dict[str, Any], errors: list[str]) -> None:
    """The only manifest with structure beyond parsing: it points at the skills directory,
    declares the UI interface Codex renders, and must not quietly grow capabilities."""
    where = ".codex-plugin/plugin.json"
    if codex.get("skills") != SKILL_FOLDERS:
        errors.append(f"{where}: skills must be {SKILL_FOLDERS}, got {codex.get('skills')!r}")
    for key in ("mcpServers", "apps", "hooks"):
        if key in codex:
            errors.append(f"{where}: unrequested capability {key!r}")

    interface = codex.get("interface")
    if not isinstance(interface, dict):
        errors.append(f"{where}: interface must be an object")
        return
    missing = [field for field in ("displayName", "shortDescription", "longDescription",
                                   "developerName", "category", "capabilities", "defaultPrompt")
               if not interface.get(field)]
    if missing:
        errors.append(f"{where}: interface missing {', '.join(missing)}")
    prompts = interface.get("defaultPrompt")
    if not isinstance(prompts, list) or not 1 <= len(prompts) <= 3:
        errors.append(f"{where}: defaultPrompt must contain 1-3 prompts")


# The plugin directory takes no script from an unverified organization and scans only plugin/.
ALLOWED = {".md", ".txt", ".json", ".yaml", ".yml", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico"}


def check_layout(root: Path, manifests: dict[str, Any], errors: list[str]) -> None:
    """plugin/ is what the directory receives; the repo root is what a GitHub install copies, so
    the root marketplace entry must keep source ./ (dispatch.py rides along) and name the skills."""
    entry = (manifests[".claude-plugin/marketplace.json"].get("plugins") or [{}])[0]
    where = ".claude-plugin/marketplace.json"
    for key, wanted in (("source", "./"), ("skills", SKILL_FOLDERS)):
        if entry.get(key) != wanted:
            errors.append(f"{where}: plugin {key} must be {wanted!r}, got {entry.get(key)!r}")
    for path in sorted((root / "plugin").rglob("*")):
        if not path.is_file():
            continue
        where = str(path.relative_to(root))
        if path.suffix.lower() not in ALLOWED:
            errors.append(f"{where}: the plugin directory refuses this file type")
        elif path.read_bytes()[:2] == b"#!":
            errors.append(f"{where}: the plugin directory refuses a file that starts with #!")
        elif path.suffix.lower() in {".md", ".txt", ".json", ".yaml", ".yml"}:
            check_directory_words(root, path, errors)


# The directory matches words, not meaning, and refuses instructions that live outside the plugin.
# Text that needs one of these belongs in setup/. Its full list is not public: this is what it named.
DIRECTORY_WORDS = {
    "a settings, agent or credentials file": re.compile(
        r"\b(CLAUDE|AGENTS|GEMINI)\.md\b|\.mcp\.json|\bsettings(\.local)?\.json|\bcredentials?\b|"
        r"\bconfig\.toml\b|~/\.", re.I),
    "a hook": re.compile(r"\bhooks?\b|\b(Session|Pre|Post)\w*(Start|ToolUse)\b", re.I),
    "a variable": re.compile(r"\$(?!askrubberduck:)\{?[A-Za-z_]"),
    "a script or another agent's command": re.compile(
        r"\bdispatch\.py\b|\bclaude (-p|doctor|plugin)|\bcodex (exec|plugin)|\bagy\b|\bduckdock\b|"
        r"--(allowed-?tools|plugin-dir|setting-sources)|\bpython3? ", re.I),
    "an install or download command": re.compile(
        r"\b(npm|npx|pip|pipx|uvx|brew|curl|wget)\b|\bgit clone\b|\brm -rf\b|\binstall", re.I),
    # Claude Code runs !`…` when it loads a skill; the git status mark !! in backticks looks the same.
    "a line that runs on load": re.compile(r"!`"),
    "a shell block": re.compile(r"^\s*```(bash|sh|zsh|shell)\b", re.M),
}


def check_directory_words(root: Path, path: Path, errors: list[str]) -> None:
    where, text = str(path.relative_to(root)), path.read_text(errors="replace")
    for kind, pattern in DIRECTORY_WORDS.items():
        if hit := pattern.search(text):
            errors.append(f"{where}: the plugin directory refuses {kind}: {hit[0].strip()!r}")
    for target in re.findall(r"(?:\]\(|^\s*\[[^\]]+\]:\s*)<?([^\s)>]+)", text, re.M):
        if ":" not in target and not (path.parent / target.split("#")[0]).resolve().is_relative_to(
                (root / "plugin").resolve()):
            errors.append(f"{where}: link leaves the plugin: {target!r}")


def check_versions(manifests: dict[str, Any], errors: list[str]) -> None:
    """Three files carry the release version and nothing compared them until a roast noticed.
    The root marketplace entry is the GitHub install's whole manifest: the repo root has none."""
    declared = {
        relative: manifests[relative].get("version")
        for relative in ("plugin/.claude-plugin/plugin.json", ".codex-plugin/plugin.json")
    }
    entry = (manifests[".claude-plugin/marketplace.json"].get("plugins") or [{}])[0]
    declared[".claude-plugin/marketplace.json"] = entry.get("version")
    if len(set(declared.values())) != 1 or None in declared.values():
        errors.append(f"release version disagrees across files: {declared}")


# Every skill that shows a reviewer dispatch must also carry the rule that keeps the dispatch
# honest: material goes by path, never pasted into the command. Measured at 28-of-41 flipped
# verdicts when it was not followed, so a dispatch example without the rule beside it is a defect.
DISPATCH = re.compile(r"^\s*(codex exec|agy |python3 \"\$DISPATCH\" )", re.M)
BY_PATH = "by absolute path"
# These state the rule for every transport and show no command.
BY_PATH_HOMES = {"plugin/skills/duck-review/references/dispatch.md", "plugin/skills/duck-race/SKILL.md"}


def check_dispatch_rule(where: str, body: str, errors: list[str]) -> None:
    if (DISPATCH.search(body) or where in BY_PATH_HOMES) and BY_PATH not in body:
        errors.append(f"{where}: covers a reviewer dispatch but never states the "
                      f"by-path rule ({BY_PATH!r})")


# Roughly 150 tokens per skill, loaded by every host in every session before anyone asks for
# anything. The budget is a ceiling, not a fit to current contents.
MAX_DESCRIPTION = 600

# The cross-reference check below proves that references RESOLVE. It cannot prove one still
# EXISTS, so a load-bearing link can be deleted and every check stays green. Measured: removing
# duck-review's duck-shape clause passed the whole gate, catalog regenerated.
REQUIRED_REFERENCES = [
    ("duck-review", "duck-shape",
     "the per-change structural check has no owner once the gate stops naming it"),
    ("duck-cut", "duck-scan",
     "the sweep loses its only registry locator and reports a backlog that is merely elsewhere"),
    ("duck-run", "duck-diet",
     "stage routing loses the cheap-tier preconditions and no skill states them"),
    ("duck-run", "duck-proof",
     "Verify stops producing the receipt the gate refuses to dispatch without"),
    ("duck-run", "duck-review",
     "the pipeline loses its gate and the doer becomes its own final judge"),
    ("duck-plan", "duck-frame",
     "co-authoring starts from a fresh guess instead of a framed design"),
    ("duck-shape", "duck-dry",
     "the comments this lens deliberately does not touch lose their owner"),
    ("duck-land", "duck-review",
     "landing loses the authorization it is supposed to fail closed on"),
]


def check_required_references(root: Path, found: set[str], errors: list[str]) -> None:
    for holder, referenced, why in REQUIRED_REFERENCES:
        retired = {holder, referenced} - found
        if retired:
            errors.append(f"REQUIRED_REFERENCES names {', '.join(sorted(retired))}, which no "
                          "longer exists — retire the entry with the skill")
            continue
        body = (root / SKILLS / holder / "SKILL.md").read_text(errors="replace")
        if f"`{referenced}`" not in body:
            errors.append(f"plugin/skills/{holder}/SKILL.md: must reference `{referenced}` — {why}")


def visible(directory: Path) -> set[str]:
    """Dotted entries are host state that agent frameworks write into `skills/`, never a skill."""
    if not directory.is_dir():
        return set()
    return {path.name for path in directory.iterdir() if not path.name.startswith(".")}


def check_skill_tree(root: Path, errors: list[str]) -> set[str]:
    """The skill set is whatever is on disk."""
    found = {path.parent.name for home in (SKILLS, SETUP) for path in (root / home).glob("*/SKILL.md")}
    if not found:
        errors.append("plugin/skills/: no skills found")

    # A directory whose SKILL.md was never written is not "no skill" — it is a skill nobody can
    # see. The glob above cannot report it, so a half-added skill would ship and the count would
    # read correct.
    for home in (SKILLS, SETUP):
        for name in sorted(visible(root / home)):
            if (root / home / name).is_dir() and not (root / home / name / "SKILL.md").is_file():
                errors.append(f"{home}/{name}: directory without a SKILL.md")
    return found


def check_skill(root: Path, name: str, found: set[str], errors: list[str]) -> None:
    home = SKILLS if (root / SKILLS / name).is_dir() else SETUP
    where = f"{home}/{name}/SKILL.md"
    text = (root / where).read_text(errors="replace")
    frontmatter = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not frontmatter:
        errors.append(f"{where}: missing frontmatter")
        return

    # Hosts parse this with a real YAML parser, which is last-key-wins: a duplicate key or an
    # indented continuation line changes what loads while a first-match regex keeps validating
    # the original. Comparing the whole key sequence catches duplicates, extra keys, wrong
    # order, and continuation lines at once — a continuation has no `key:` so it fails the split.
    lines = frontmatter.group(1).split("\n")
    if [line.split(":", 1)[0] for line in lines] != ["name", "description"]:
        errors.append(f"{where}: frontmatter must be exactly a name: line then a description: line")
    else:
        values = dict(line.split(":", 1) for line in lines)
        if values["name"].strip() != name:
            errors.append(f"{where}: frontmatter name must match directory")
        description = values["description"].strip()
        if not description:
            errors.append(f"{where}: missing description")
        elif len(description) > MAX_DESCRIPTION:
            errors.append(f"{where}: description is {len(description)} characters, over the "
                          f"{MAX_DESCRIPTION} budget — every host loads all of them, every session")
        # A plain scalar ends at ": " or " #", so a description that grows a label reads as a
        # nested mapping and every host's YAML parser refuses the file. The split above still
        # sees a description: measured, the whole gate passed a skill Psych would not load.
        elif token := next((t for t in (": ", " #") if t in description), None):
            errors.append(f"{where}: description contains {token!r} — a plain YAML scalar ends "
                          "there, so no host can load the skill")

    interface_path = root / home / name / "agents" / "openai.yaml"
    try:
        interface_text = interface_path.read_text()
    except OSError as exc:
        errors.append(f"{home}/{name}/agents/openai.yaml: missing or unreadable: {exc}")
    else:
        wanted = ["display_name", "short_description", "default_prompt"]
        keys = re.findall(r"^\s+([a-z_]+):", interface_text, re.M)
        if not interface_text.startswith("interface:") or keys != wanted:
            errors.append(f"{home}/{name}/agents/openai.yaml: expected an interface block with "
                          f"{', '.join(wanted)}")

    body = text[frontmatter.end():]
    # `duck-*` in backticks is reserved for a reference to a sibling skill — invocation or
    # citation, never a domain term. A prefixed or namespaced form hard-fails on a standalone
    # install.
    for prefix, referenced in re.findall(r"`([$/]?)(duck-[a-z-]+)`", body):
        if prefix:
            errors.append(f"{where}: host-prefixed reference {prefix + referenced!r} — "
                          "bodies use the bare frontmatter name")
        if referenced != name and referenced not in found:
            errors.append(f"{where}: cross-skill reference {referenced!r} names no installed skill")
    for hit in re.findall(r"[$/]?askrubberduck:[a-z-]+", body):
        errors.append(f"{where}: namespaced cross-skill reference {hit!r} "
                      "does not resolve on standalone installs")
    documents = [root / where, *sorted((root / home / name / "references").rglob("*.md"))]
    for document in documents:
        content = document.read_text(errors="replace")
        location = str(document.relative_to(root))
        if content.count("```") % 2:
            errors.append(f"{location}: unbalanced ``` code fence")
        check_dispatch_rule(location, content, errors)
        for target in re.findall(r"\[[^\]\n]*\]\(([^\s)]+)\)", content):
            if re.match(r"[a-zA-Z][a-zA-Z0-9+.-]*:", target) or target.startswith("#"):
                continue
            relative = target.split("#", 1)[0]
            if not (document.parent / relative).is_file():
                errors.append(f"{location}: missing linked resource {target!r}")


def check_generated(root: Path, errors: list[str]) -> None:
    script = root / "scripts" / "render-catalog.py"
    spec = importlib.util.spec_from_file_location("render_catalog", script)
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
        catalog_expected, _ = module.render(root)
    except (OSError, AttributeError, TypeError, ValueError) as exc:
        errors.append(f"generated catalog validation failed: {exc}")
        return
    if (root / "AGENTS-CATALOG.md").read_text() != catalog_expected:
        errors.append("AGENTS-CATALOG.md: generated content is stale")


def check_routing(root: Path, found: set[str], errors: list[str]) -> None:
    routing = load_json(root, "evals/routing.json", errors) or {}
    probed = {case.get("skill") for case in routing.get("cases", [])}
    for name in sorted(found - probed):
        errors.append(f"evals/routing.json: no selection probe for {name}")


CONFIG_KEY = re.compile(r"`\[(bounds|review|families|models|effort|learn|release|dispatch)\]\.(\w+)`")


def check_config_keys(root: Path, readme: str, errors: list[str]) -> None:
    """Every `[section].key` a skill reads is listed in the README config block, and every bound
    stated there or in a skill's `(default …)` equals the one dispatch.py applies."""
    block = re.search(r"```toml\n(.*?)```", readme, re.DOTALL)
    listed = set(re.findall(r"^\s*(\w+)\s*=", block.group(1) if block else "", re.MULTILINE))
    script = root / "scripts" / "dispatch.py"
    spec = importlib.util.spec_from_file_location("dispatch_bounds", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for name in ("README.md", "README.ru.md"):
        found = re.search(r"```toml\n(.*?)```", (root / name).read_text(), re.DOTALL)
        try:
            stated = tomllib.loads(found.group(1) if found else "").get("bounds", {})
        except tomllib.TOMLDecodeError as exc:
            stated = {}
            errors.append(f"{name}: config block is not TOML: {exc}")
        for key, default in module.BOUND_DEFAULTS.items():
            if stated.get(key) != default:
                errors.append(f"{name}: [bounds].{key} = {stated.get(key)!r}, dispatch.py applies "
                              f"{default!r}")
    for path in sorted(p for home in (SKILLS, SETUP) for p in (root / home).glob("*/**/*.md")):
        body = path.read_text(errors="replace")
        where = str(path.relative_to(root))
        for section, key in sorted(set(CONFIG_KEY.findall(body))):
            if key not in listed:
                errors.append(f"{where}: `[{section}].{key}` is not in README's config block")
        for key, value in re.findall(r"`\[bounds\]\.(\w+)`\s+\(default ([^)]+)\)", body):
            if value != str(module.BOUND_DEFAULTS.get(key)):
                errors.append(f"{where}: [bounds].{key} default {value}, dispatch.py applies "
                              f"{module.BOUND_DEFAULTS.get(key)!r}")


def check_tests(root: Path, errors: list[str], run: bool) -> None:
    tests = sorted((root / "tests").glob("test_*.py"))
    if not tests:
        errors.append("tests/: no test_*.py to run")
    for test in tests if run else []:
        result = subprocess.run([sys.executable, str(test)], capture_output=True, text=True)
        if result.returncode != 0:
            errors.append(f"{test.relative_to(root)} failed: {result.stderr.strip()[-300:]}")
        elif result.stdout.strip():
            print(result.stdout.rstrip())


def validate(root: Path, run_scripts: bool = True) -> list[str]:
    errors: list[str] = []
    readme = (root / "README.md").read_text()
    check_config_keys(root, readme, errors)
    # the corruption copies only change text; their tests are the root's
    check_tests(root, errors, run=run_scripts)
    manifests = {relative: load_json(root, relative, errors) for relative in MANIFESTS}
    check_codex(manifests[".codex-plugin/plugin.json"], errors)
    check_layout(root, manifests, errors)
    found = check_skill_tree(root, errors)
    check_required_references(root, found, errors)
    for name in sorted(found):
        check_skill(root, name, found, errors)
    check_routing(root, found, errors)
    check_versions(manifests, errors)
    check_generated(root, errors)
    return sorted(errors)


def rewrite_json(path: Path, mutate: Callable[[dict[str, Any]], None]) -> None:
    value = json.loads(path.read_text())
    mutate(value)
    path.write_text(json.dumps(value, indent=2) + "\n")


def edit(copy: Path, relative: str, old: str, new: str) -> None:
    path = copy / relative
    path.write_text(path.read_text().replace(old, new, 1))


# One corruption per structural check, as (label, expected error fragment, mutation). A gate
# nobody proves is a gate nobody has — CI runs this, so a deleted check fails loudly here.
SCAN = "plugin/skills/duck-scan/SKILL.md"
RUN = "plugin/skills/duck-run/SKILL.md"
CASES: list[tuple[str, str, Callable[[Path], None]]] = [
    ("README bound differs from the script", "dispatch.py applies 10",
     lambda c: edit(c, "README.md", "rally_turns = 10", "rally_turns = 11")),
    ("skill bound differs from the script", "default 3, dispatch.py applies 2",
     lambda c: edit(c, "plugin/skills/duck-roast/SKILL.md", "(default 2)", "(default 3)")),
    ("wrapped skill bound differs from the script", "default 3, dispatch.py applies 2",
     lambda c: edit(c, "plugin/skills/duck-roast/SKILL.md", "` (default 2)", "`\n(default 3)")),
    ("translated README bound differs from the script", "README.ru.md: [bounds].rally_turns",
     lambda c: edit(c, "README.ru.md", "rally_turns = 10", "rally_turns = 11")),
    ("config key missing from README", "is not in README's config block",
     lambda c: edit(c, "README.md", "roast_passes = 2", "roast_pass = 2")),
    ("missing dispatch resource", "missing linked resource",
     lambda c: (c / "plugin/skills/duck-review/references/dispatch.md").unlink()),
    ("reference dispatch without by-path rule", "never states the by-path rule",
     lambda c: edit(c, "setup/duck-setup/references/dispatch.md", "by absolute path", "somehow")),
    ("reference unbalanced fence", "unbalanced",
     lambda c: (c / "plugin/skills/duck-review/references/challenge.md").write_text("```\n")),
    ("invalid manifest JSON", "invalid or unreadable JSON",
     lambda c: (c / ".codex-plugin/plugin.json").write_text("{")),
    ("codex skills path", "skills must be ['./plugin/skills/', './setup/']",
     lambda c: rewrite_json(c / ".codex-plugin/plugin.json", lambda m: m.__setitem__("skills", "./x/"))),
    ("codex unrequested capability", "unrequested capability",
     lambda c: rewrite_json(c / ".codex-plugin/plugin.json", lambda m: m.__setitem__("hooks", {}))),
    ("codex interface field", "interface missing",
     lambda c: rewrite_json(c / ".codex-plugin/plugin.json",
                            lambda m: m["interface"].__setitem__("category", ""))),
    ("codex default prompts", "defaultPrompt must contain 1-3",
     lambda c: rewrite_json(c / ".codex-plugin/plugin.json",
                            lambda m: m["interface"].__setitem__("defaultPrompt", []))),
    ("missing frontmatter", "missing frontmatter", lambda c: (c / SCAN).write_text("# none\n")),
    ("duplicate description key", "frontmatter must be exactly",
     lambda c: edit(c, SCAN, "description:", "description: dupe\ndescription:")),
    ("frontmatter extra key", "frontmatter must be exactly",
     lambda c: edit(c, SCAN, "description:", "extra: 1\ndescription:")),
    ("frontmatter continuation line", "frontmatter must be exactly",
     lambda c: edit(c, SCAN, "\n---\n", "\n  continued\n---\n")),
    ("name does not match directory", "must match directory",
     lambda c: edit(c, SCAN, "name: duck-scan", "name: duck-scanner")),
    ("openai interface shape", "expected an interface block",
     lambda c: (c / "plugin/skills/duck-scan/agents/openai.yaml").write_text("interface:\n")),
    ("dangling cross-skill reference", "names no installed skill",
     lambda c: edit(c, RUN, "`duck-proof`", "`duck-proofread`")),
    ("host-prefixed skill reference", "bodies use the bare frontmatter name",
     lambda c: edit(c, RUN, "`duck-proof`", "`$duck-proof`")),
    ("namespaced skill reference", "does not resolve on standalone installs",
     lambda c: edit(c, RUN, "`duck-proof`", "askrubberduck:duck-proof")),
    ("unbalanced code fence", "unbalanced",
     lambda c: (c / "plugin/skills/duck-review/SKILL.md").write_text(
         (c / "plugin/skills/duck-review/SKILL.md").read_text() + "\n```bash\nstray\n")),
    ("README map missing a skill", "README skills map must list",
     lambda c: edit(c, "README.md", "| `duck-scan` |", "| `duck-missing` |")),
    ("stale generated catalog", "stale", lambda c: (c / "AGENTS-CATALOG.md").write_text("# stale\n")),
    ("release version disagrees", "release version disagrees",
     lambda c: rewrite_json(c / "plugin/.claude-plugin/plugin.json",
                            lambda m: m.__setitem__("version", "9.9.9"))),
    ("dispatch without the by-path rule", "never states the by-path rule",
     lambda c: edit(c, "setup/duck-setup/references/race.md", "by absolute path", "somehow")),
    ("required reference names a retired skill", "REQUIRED_REFERENCES names duck-shape",
     lambda c: shutil.rmtree(c / "plugin/skills/duck-shape")),
    ("required reference deleted", "must reference `duck-shape`",
     lambda c: (c / "plugin/skills/duck-review/SKILL.md").write_text(
         (c / "plugin/skills/duck-review/SKILL.md").read_text().replace("`duck-shape`", "shape"))),
    ("description ends a plain YAML scalar", "no host can load the skill",
     lambda c: edit(c, SCAN, "description: ", "description: Note: ")),
    ("description over budget", "over the 600 budget",
     lambda c: edit(c, SCAN, "description: ", "description: " + "x" * 600 + " ")),
    ("skill without a routing probe", "no selection probe for duck-scan",
     lambda c: edit(c, "evals/routing.json", '"skill": "duck-scan"', '"skill": "duck-scam"')),
    ("skill directory without a SKILL.md", "directory without a SKILL.md",
     lambda c: (c / SKILLS / "duck-ghost").mkdir()),
    ("tests deleted", "no test_*.py to run", lambda c: shutil.rmtree(c / "tests")),
    ("GitHub install drops the script", "plugin source must be './'",
     lambda c: rewrite_json(c / ".claude-plugin/marketplace.json",
                            lambda m: m["plugins"][0].__setitem__("source", "./plugin"))),
    ("GitHub install misses the skills", "plugin skills must be ['./plugin/skills/', './setup/']",
     lambda c: rewrite_json(c / ".claude-plugin/marketplace.json",
                            lambda m: m["plugins"][0].__setitem__("skills", "./skills/"))),
    ("script inside the plugin", "refuses this file type",
     lambda c: (c / "plugin/skills/duck-scan/helper.py").write_text("print(1)\n")),
    ("hidden script inside the plugin", "refuses this file type",
     lambda c: (c / "plugin/.probe.py").write_text("#!/bin/sh\n")),
    ("shebang inside the plugin", "starts with #!",
     lambda c: (c / "plugin/skills/duck-scan/run.md").write_text("#!/bin/sh\n")),
    ("setup skill directory without a SKILL.md", "setup/duck-ghost: directory without a SKILL.md",
     lambda c: (c / "setup/duck-ghost").mkdir()),
    *((f"plugin text names {kind}", f"refuses {kind}",
       lambda c, text=text: (c / "plugin/skills/duck-scan/note.md").write_text(text))
      for kind, text in (("a settings, agent or credentials file", "Read AGENTS.md first.\n"),
                         ("a hook", "Add a hook.\n"), ("a variable", "Write to $SP.\n"),
                         ("a script or another agent's command", "Run dispatch.py.\n"),
                         ("an install or download command", "Drop installed dependencies.\n"),
                         ("a line that runs on load", "Keep every `!!` entry.\n"),
                         ("a shell block", "```bash\nls\n```\n"))),
    *((f"plugin {name} is scanned", f"{name}: the plugin directory refuses", mutate) for name, mutate in (
        ("skills/duck-scan/agents/openai.yaml", lambda c: edit(
            c, "plugin/skills/duck-scan/agents/openai.yaml", "Show the", "Read AGENTS.md. Show the")),
        (".claude-plugin/plugin.json", lambda c: rewrite_json(
            c / "plugin/.claude-plugin/plugin.json", lambda m: m.__setitem__("description", "A hook."))))),
    *((f"{where} drops the by-path rule", "never states the by-path rule",
       lambda c, where=where: edit(c, where, "by absolute path", "somehow")) for where in sorted(BY_PATH_HOMES)),
    ("setup config key missing from README", "`[dispatch].script` is not in README",
     lambda c: edit(c, "README.md", "\nscript = ", "\nscrpt = ")),
    ("plugin reference link leaves the plugin", "link leaves the plugin",
     lambda c: (c / "plugin/skills/duck-scan/note.md").write_text("[x][y]\n\n[y]: ../../../README.md\n")),
    ("plugin link leaves the plugin", "link leaves the plugin",
     lambda c: (c / "plugin/skills/duck-scan/note.md").write_text("[x](../../../README.md)\n")),
]


def fingerprint(root: Path) -> dict[str, str]:
    # Directories are recorded too, or a mutation that only creates one — a half-added skill, the
    # exact shape one check below exists for — is invisible here and reads as changing nothing.
    return {
        str(path.relative_to(root)): "dir:" if path.is_dir() else path.read_text(errors="replace")
        for path in sorted(root.rglob("*"))
        if path.is_file() or path.is_dir()
    }


def self_test(root: Path) -> list[str]:
    failures: list[str] = []
    for label, expected, mutate in CASES:
        with tempfile.TemporaryDirectory(prefix="askrubberduck-validator-") as directory:
            copy = Path(directory) / "repo"
            shutil.copytree(root, copy,
                            ignore=shutil.ignore_patterns(".git", "graphify-out", "__pycache__"))
            before = fingerprint(copy)
            mutate(copy)
            if fingerprint(copy) == before:
                failures.append(f"self-test mutation changed nothing: {label}")
                continue
            errors = validate(copy, run_scripts=False)
            if not errors:
                failures.append(f"self-test did not reject: {label}")
            elif not any(expected in error for error in errors):
                failures.append(f"self-test rejected for the wrong reason: {label} "
                                f"(wanted {expected!r}, got {errors})")
    # the corruption copies skip running tests, so running them is proven here
    with tempfile.TemporaryDirectory(prefix="askrubberduck-validator-") as directory:
        tests, ran = Path(directory) / "tests", Path(directory) / "ran"
        tests.mkdir()
        (tests / "test_a.py").write_text(
            f"open({str(ran)!r}, 'w').close()\nprint('canary skipped: no CLI')\n")
        (tests / "test_b.py").write_text("raise SystemExit('boom')\n")
        errors = []
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            check_tests(Path(directory), errors, run=True)
        if "canary skipped: no CLI" not in output.getvalue():
            failures.append("self-test: successful test skip notice was hidden")
        if not ran.exists() or not any("test_b.py failed" in error for error in errors):
            failures.append(f"self-test: a passing test did not run or a failing one passed: {errors}")
    return failures


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--self-test", action="store_true",
                        help="prove common corruptions are rejected")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent.parent

    errors = validate(root)
    if not errors and args.self_test:
        errors.extend(self_test(root))
    if errors:
        for error in errors:
            print(f"ERROR: {error}")
        return 1
    suffix = " and corruption self-tests" if args.self_test else ""
    skills = sum(len(list((root / home).glob("*/SKILL.md"))) for home in (SKILLS, SETUP))
    print(f"distribution validation passed ({skills} skills{suffix})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
