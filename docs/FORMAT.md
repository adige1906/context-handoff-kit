# Schema 1 and bundle format 1

The [blank draft](../handoff_kit/templates/STATE.json) and [Reading Queue example](../examples/demo/STATE.json) show the complete shape. Edit only `.handoff/STATE.json`. Use a trusted local project root, one writer, UTF-8 and JSON with unique keys. Unknown keys fail validation to keep accidental data out of the archive.

| Field | Required shape |
| --- | --- |
| `schema_version` | Integer 1 |
| `base_revision`, `base_digest` | Managed by the CLI. Initially 0 and null. Then the latest saved revision and its manifest SHA-256 in lowercase hex |
| `project` | Object with name, goal, entrypoint, architecture, code_ref and source |
| `status` | Object with text and source |
| `requirements`, `next` | Nonempty lists of objects with text and source. Put the most useful next step first |
| `unknowns` | List of unresolved questions or assumptions with text and source |
| `tasks` | List with text, source and status. Use todo, doing, blocked or done |
| `decisions` | List with text, reason and source |
| `changes` | Chronological list with text, source and paths. Use 1 to 40 relative paths per entry |
| `verification` | List with command, outcome, source, evidence and code_ref. Use pass, fail or unverified |

All fields are present. Lists other than requirements and next may be empty. Use up to 100 items per list and 1–1500 characters per single-line string. Keep raw and formatted drafts within 64 KiB including revision metadata. Prefer a short, current brief. Summarize older work while retaining applicable decisions. Use project-relative files with forward slashes for entrypoint and paths. Paths are labels, never opened by the CLI.

Use a specific source such as a test run label, a relative file and line, a synthetic requirement ID or an approved user decision. Use a new code reference for each relevant working-tree change, for example a commit ID plus a local edit counter. The tool compares these strings exactly. It does not inspect Git or know whether a user updated the label.

For an observed check, retain the sanitized command, minimal outcome evidence and where it came from. Use unverified with a reason if no observed result exists. A missing or placeholder result cannot establish a pass. The CLI checks structure and some placeholders. It cannot establish the truth of a claim. Free text remains a report. Confirm high-impact decisions and rerun critical checks against authorized code.

## Local layout

```text
.handoff/
  .gitignore
  STATE.json
  revisions/
    000001/
      STATE.json
      PROJECT.md
      DECISIONS.md
      VERIFICATION.md
      NEXT.md
      RESUME.txt
      RESUME.tr.txt
      MANIFEST.json
  handoff-r000001.zip
```

Each revision holds the **input** draft pointing to the preceding revision. Its manifest records format, revision number, UTC save time and SHA-256 values for the seven other files. The manifest's own SHA-256 is the revision digest. The live draft then advances to that revision. Repeating a save with the same data does not change timestamps or create a revision. The ZIP contains only the eight named files of the latest revision. Old revisions remain local unless their contents are retained explicitly in current notes.

Local validation checks the whole history in order and regenerates the views. Runtime grows with history length. Standalone ZIP validation checks one revision and its internal consistency. It cannot verify absent ancestors. The original ZIP uses a fixed member order, stored entries, constant member timestamps and a 512 KiB input cap. Recompressing, adding entries or editing the archive invalidates it. Use the original export and a compatible format 1 reader. Preserve an independently trusted digest if provenance matters.

## Common operations and recovery

- **Save against a known revision** with `context-handoff checkpoint --expect 3`. A different base or mismatched parent digest stops the save. Repeating this exact conditional command after a successful revision advance correctly fails its precondition. A plain checkpoint is safe to repeat.
- **Inspect history** with `context-handoff log`. It reads saved checkpoints without requiring a usable draft. For a conflict, preserve both versions privately. Rebuild a fresh working draft from the last intact revision's STATE.json, set base_revision and base_digest to that revision's log values, then merge reviewed edits manually. Run validate and checkpoint with the expected revision. Never copy only a new digest onto a stale draft.
- **Recover an interrupted save** after confirming no writer remains. A crashed process may leave `.handoff/.lock`. Only clear that file when the writer is gone. If the last saved input matches the draft exactly, `context-handoff checkpoint --recover` advances the draft pointer without creating a duplicate. Other conflicts require manual review. Temporary staging directories are ignored.
- **Missing or corrupted history** requires a known-good backup. Avoid changing saved files or deleting individual revisions. An intact exported ZIP can still be read independently.
- **Exit codes** are 0 on success, 1 for a data, privacy or I/O problem and 2 for invalid command syntax. Successful commands print JSON except for help, version, start, resume, auto instructions and the Markdown history view. Budget alerts are advisory and do not change exit codes.

## Automatic checkpoints

For one-time setup with local Codex, see [Codex handoffs](CODEX.md). The following legacy commands remain available independently.

The default workflow remains manual. Run `auto enable` after `init` in one trusted project. It creates a small local `.handoff/AUTO.json` marker. The optional `--agents` flag creates a missing root `AGENTS.md` exclusively. If the file already exists, inspect `auto instructions` and paste the reviewed guidance into the active thread. A new Codex run discovers agent instructions [at startup](https://developers.openai.com/codex/guides/agents-md/). This is guidance to an agent with authorized tool access, with no independent collection process.

### Record a milestone

1. Check `context-handoff auto status` before editing. `enabled` must be true. `latest` gives the last verified revision, UTC time and manifest digest or null. `draft_digest` covers the exact draft bytes, including whitespace. It is a concurrency check, independent of the manifest digest.
2. On `initial` inspect the blank skeleton. Supply the missing project fields, status, requirements and next steps in the first update. On `clean` read `context-handoff resume` and compare it with the authorized code. On `pending` review the already approved draft before extending it. Stop on `unsaved` or `invalid`. Reconcile manual changes before checkpointing. `missing` means the current directory has no local project.
3. Pass a UTF-8 JSON object on standard input to `context-handoff auto record --if-draft SHA`. Substitute the exact draft digest from the state you inspected. Do not refresh only the digest after a conflict. Read the draft again and merge deliberately. The 64 KiB limit applies to both the incoming update and resulting state.

For instance, after a first checkpoint, the agent can submit just this new decision and next step.

```json
{
  "decisions": [{
    "text": "Keep the first occurrence",
    "reason": "Preserve reading order",
    "source": "Synthetic queue review"
  }],
  "next": [{"text": "Rerun the queue check", "source": "Demo plan"}]
}
```

| Input | Merge rule |
| --- | --- |
| `project` | Merge supplied fields, preserving the rest. Update `code_ref` for code changes. |
| `status`, `next` | Replace the whole object or the complete, nonempty ordered next-step list. |
| `tasks` | Update by exact task text or append a new task. Ambiguous labels are rejected. |
| `requirements`, `decisions`, `changes`, `verification`, `unknowns` | Append distinct complete rows, preserving existing order. |
| `supersede_decisions` | On a clean draft, list unique, exact old decision texts alongside at least one new decision in `decisions`. This retires old rows from the current brief only. Review any unmatched or ambiguous text. |
| Omitted fields | Preserve them. Use the reviewed manual workflow for deletions and renames. |

Managed metadata, unknown keys and unapproved draft changes are rejected. Each write checks the current history, validates the merged state and views, and takes the same writer lock as a manual checkpoint. Repeating an unchanged update with the current draft digest adds no revision. A failed save can leave a validated, unsaved draft. Review status and use the existing recovery procedure. Never discard a conflicting draft.

### Change notes and lookup

Submit a separate checkpoint for each significant behavior change. A synthetic partial update for `auto record` follows. Use a real version, commit or working-tree label if known, otherwise use `unknown`. Never attribute a passing or failing test to unknown code.

```json
{
  "project": {"code_ref": "queue-v2"},
  "status": {"text": "Order-preserving removal implemented", "source": "Demo review"},
  "changes": [{
    "text": "Remove duplicate slugs",
    "paths": ["main.py"],
    "source": "main.py:8-12",
    "before": "Repeated slugs were printed again",
    "after": "Only the first occurrence is printed",
    "reason": "Preserve the order of distinct articles"
  }],
  "verification": [{
    "command": "python check_queue.py",
    "outcome": "unverified",
    "code_ref": "queue-v2",
    "evidence": "Awaiting a run against the edit",
    "source": "Demo review"
  }],
  "next": [{"text": "Run the queue check on queue-v2", "source": "Demo review"}]
}
```

When a new change arrives without an explicit project code_ref, the CLI marks it `unknown` to avoid carrying forward old test results as current. Supply all three detail fields together. The CLI folds them into a single `text` field within the existing 1,500-character limit. The draft and ZIP still use the original three-key change row. Manual edits must use this original shape. Missing facts in earlier entries stay unknown. Save time is recorded by the local UTC clock, independent of source file timestamps. Save real results separately with the command, matching ref, short evidence and source.

`history` shows Markdown in revision order. `history --months` returns a JSON array of UTC months, counts, first and last revision numbers and distinct project refs. Use `--date YYYY-MM-DD`, `--month YYYY-MM` and `--ref REF` together or separately. Time filters apply to when a record was saved. A test may refer to older code than the project ref. Check the record's own ref and outcome.

`search "phrase"` accepts the same filters plus `--path FILE` for exact change paths and `--limit N` (1–10, default 3). It matches literal case-folded substrings within individual fields, including paths, reasons and sources. Query only with safe keywords because a shell may retain its arguments. The result is a JSON array, newest revision first, empty for no match. Each hit gives revision, UTC saved_at, checkpoint code_ref, section, record and in_latest. Unchanged rows are indexed only at introduction. A filtered query still compares each revision to its actual parent and checks retention against the newest snapshot. If a newer decision uses different words, search a shared term or inspect the relevant authorized source. A retained report alone cannot establish current behavior.

Both commands derive results exclusively from verified local revisions. No second persistent index, uncommitted draft, repository crawl or chat access is involved. Each invocation reads and checks every saved revision before printing any results. Output is limited to the requested selection. Scheme links and even short signature parameters in selected data block output. Summarize older content in the current brief when it approaches its size limit. Keep prior revisions intact for lookup.

### Optional Codex hooks

The default record command saves immediately. To batch small updates, use `--defer` only when an explicit flush or trusted hook is available. The validated update is written to the draft. Only its exact digest is marked pending. `context-handoff auto flush` saves that draft once. It does not accept unrelated manual edits.

Run `context-handoff auto hooks` to **print** a configuration example. Review the executable on PATH. In a trusted project, merge just those entries into `.codex/hooks.json` without overwriting other settings. Start local Codex in the project root. Review the exact definitions in `/hooks` before trusting them. Avoid duplicate registrations. See [Codex hooks](https://developers.openai.com/codex/hooks/) for current support and trust rules.

When delivered, `PreCompact` runs before compaction and `Stop` runs at turn completion. Both invoke `context-handoff auto hook` in the command's working directory. It never reads event stdin, message fields, session identifiers or the transcript path. It does not search parent directories. It returns JSON and never asks Codex to block a turn. If no matching marker exists, nothing is saved. A conflict produces a generic warning. Always verify status after a hook, especially on interruption, missing permissions, a timeout or a host without support. Hooks cannot recover an update the agent never submitted.

The marker belongs to a project, not a chat account. Authorize one development thread and writer at a time. The CLI cannot authenticate which thread invoked a command. Flush pending notes before changing threads. Disable with `context-handoff auto disable`. This revokes the marker and removes only an unchanged instruction file created by this installation. An unflushed draft remains for manual review. Remove manually registered hooks or pasted instructions separately. Review the checkpoint before deciding to run `export`.

## Moving projects

For read-only access place the ZIP in `.handoff` and use `resume --bundle handoff-r000001.zip`. For full continuity move the trusted local history separately if authorized. For a new independent history, validate and review the ZIP first. Run init in a fresh directory and copy only the reviewed project data fields into its blank draft. Keep schema_version, base_revision and base_digest from the new draft. Record the source revision in the new notes, reconcile against available code and checkpoint. No ZIP text is executed or imported automatically.
