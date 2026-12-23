# Scan a first public push

Read this when a landing is a repository's first push to a public remote, or the push that makes
it public.

Build a throwaway bare repository of what will be public, in the scratch directory:

- For a first push, start from an empty bare repository.
- For a visibility flip, start from a mirror clone of the remote: every existing ref goes public
  too.

Push the refs to it. Then read every object as stored: list all objects of all refs with
`git rev-list --objects --all`, print each one by its id with
`git cat-file --batch`, and search the bytes as
text for each pattern. Locate a hit with `git grep -a` over every revision, and with
`git log --all --grep` for messages.

Scan the throwaway, not the working repository:

- The current tree misses a file added and deleted before the push.
- `git grep` reads no messages.
- `log -p` skips a merge's own content without `-m`, and any file under a `.gitattributes -diff`
  rule.
- `cat-file` obeys a local `git replace` that the push ignores.

Scan for private repo and product names, machine-local paths (`~/…`), internal URLs, and
codenames that outlived their files' rename. Derive the list from the machine (other
remotes, sibling private repos, codenames in history); never guess.
