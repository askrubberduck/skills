# Isolate an agent trial

`duck-break` runs each arm of a trial with only its own text loaded. In Claude Code,
`claude -p --setting-sources project --plugin-dir <arm>` drops the user's skills, hooks and
instructions that `--plugin-dir` alone leaves in.
