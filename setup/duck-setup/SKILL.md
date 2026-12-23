---
name: duck-setup
description: Tell the other ducks how this machine is set up - reviewer pins, how a participant from another model family runs, transcript stores, and the owner's release procedure. Use when another duck skill asks for the owner's setup, before any dispatch to another model family, before a release, or when the user asks how the ducks are configured.
---

# Duck Setup

The other ducks own the method. This skill holds what depends on the machine and the owner. It
grants no authority: a dispatch, a release or a change to the owner's settings still needs its own.

Read `~/.askrubberduck/config.toml`. A `[repo."<origin>"]` table there overrides any key for that
origin, written as the bare key. A missing file or key means the default the duck states. Never
write to the file; propose a change through `duck-decide`.

| Key | Used by |
|---|---|
| `[families].doer`, `[families].reviewers` | every dispatch; `reviewers` is the default for the three lists below |
| `[models].review`, `[models].race`, `[models].plan` | `duck-review` and dispositions, `duck-race`, `duck-plan` |
| `[models].worker`, `[models].explore` | `duck-diet`'s routing |
| `[effort].ordinary`, `[effort].trust` | `duck-review`'s challenge selection |
| `[bounds]` | the round, pass and turn ceilings, and `dispatch_timeout` |
| `[review].default` | what a bare `duck-review` runs |
| `[release].procedure` | `duck-land`: a path to a procedure the owner keeps outside the repository |
| `[dispatch].script` | the script that runs a seat |

`[release].procedure` is unset by default. Read the file it names. The repository's own rules come
first, and nothing from the file goes into public text.

Dispatch measurements live in `~/.askrubberduck/`, never in the records home.

Load the page the step needs:

- [Dispatch](references/dispatch.md), before any participant from another family runs.
- [Rival](references/race.md), after it, for a race or a rally.
- [Mining](references/mine.md), before you count owner prompts, dispatches or token use.
- [Trials](references/trials.md), before an agent trial that compares two texts.

For a findings pass that `duck-review` runs by script, pass `--setup independent` and one `--gate`
id for the whole pass, such as `findings-<PR or branch>`. A roast's seats run with `--stage roast`.
The script refuses a round past `[bounds]`; in duckdock, you keep the count.
