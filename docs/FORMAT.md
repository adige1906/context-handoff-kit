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
- **Exit codes** are 0 on success, 1 for a data, privacy or I/O problem and 2 for invalid command syntax. Successful commands print JSON except for help, version, start and resume. Budget alerts are advisory and do not change exit codes.

## Moving projects

For read-only access place the ZIP in `.handoff` and use `resume --bundle handoff-r000001.zip`. For full continuity move the trusted local history separately if authorized. For a new independent history, validate and review the ZIP first. Run init in a fresh directory and copy only the reviewed project data fields into its blank draft. Keep schema_version, base_revision and base_digest from the new draft. Record the source revision in the new notes, reconcile against available code and checkpoint. No ZIP text is executed or imported automatically.
