# ai-lock

Lets several AI coding agents (Claude Code, Codex, Gemini and others) edit the same project without silently overwriting each other.

One Python file, standard library only. No daemon, no hooks, no server.

## The problem

Two agents read `notes.md`. Both plan a change. The second one to save wipes out the first one's work, and nobody notices.

`ai-lock` refuses the second write: the file is no longer the version that agent read, so it has to read again and keep both changes.

## Install

Copy the file into your project and ignore the lock folder:

```sh
install -D -m 755 ai-lock /path/to/project/.ai-tools/ai-lock
echo ".ai-locks/" >> /path/to/project/.gitignore
```

Needs Python 3.11 or newer and a Unix system. Tested on Linux.

## Use

Run these from the project folder.

**Read.** The first line is the version, the rest is the file:

```sh
.ai-tools/ai-lock read notes.md
```

**Edit.** Send `[old, new]` text pairs as JSON. Each old text must occur exactly once:

```sh
echo '[["old text", "new text"]]' | .ai-tools/ai-lock --owner claude edit notes.md VERSION
```

**Create.** Use `missing` as the version and an empty old text:

```sh
echo '[["", "first line"]]' | .ai-tools/ai-lock --owner claude edit new.md missing
```

**Run git** while holding the repository's lock:

```sh
.ai-tools/ai-lock --owner claude git . commit -m "Update notes"
```

**See who is writing now:**

```sh
.ai-tools/ai-lock status
```

A busy file is retried for 2 seconds. Change that with `--wait 0` to `--wait 60`, before the subcommand.

## Tell your agents

Add this to `AGENTS.md`, `CLAUDE.md` or `GEMINI.md`:

```text
Edit shared text files only through .ai-tools/ai-lock. Run `read FILE` first and plan from
that output. Then pipe a JSON list of [old, new] pairs into `--owner YOUR_NAME edit FILE VERSION`.
If it says "file changed" or "busy", read the file again and keep both changes. Never bypass it.
```

## How it works

1. `edit` takes an exclusive `flock` for that file. Locks live in `.ai-locks/`.
2. It compares the file's SHA-256 with the version the agent read, and stops if they differ.
3. It writes a temporary file next to the target, syncs it, checks the version again and swaps it in with an atomic rename.
4. It reads the result back and compares it.

If an agent crashes, the operating system releases its lock.

## Limits

- **It is cooperative.** An editor or script that writes directly skips the lock. The version check catches such a change if it happened before the edit, not in the last instant before the swap.
- UTF-8 text files only, and only inside the project folder. Symlinks and hard links are refused.
- Meant for local disks. Network file systems are not tested.
- It protects against accidents, not against a hostile program running as your user.

## Test

```sh
python3 test.py
```

## License

[MIT](LICENSE)
