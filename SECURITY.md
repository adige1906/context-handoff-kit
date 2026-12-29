# Security and privacy

Use the kit in a trusted, approved local project directory. It reads its own packaged templates and known paths under `.handoff`. It lists the revision directory to check sequence. It does not traverse project source, open note references, execute recorded commands, inspect chat histories, collect account credentials or connect to a model. The example replay executes only its own synthetic program in temporary folders.

## Before sharing

1. Minimize the draft before saving. Keep only public-safe project labels, short source references and sanitized test summaries. Never include transcripts, production data, private URLs, names, environment values or raw logs.
2. Run validate and inspect all generated files locally. The scanner checks decoded values and rendered content for common token prefixes, credentials, key markers, email addresses, phone-like numbers, payment-card patterns and user paths. It reports a category and location without echoing the match. Remove flagged content. There is no export bypass.
3. Review for missed secrets and private information. Pattern checks can miss encoded or split values, uncommon tokens, personal names and business-sensitive text. Long numeric IDs can trigger false alarms. Treat the draft, past revisions, ZIP and terminal output as plaintext. Inspect the destination's retention and access settings before any upload.
4. Protect local permissions and backups. The generated ignore file helps with accidental Git adds. It cannot prevent explicit staging, indexing, sync or access by another local process. Cleaning the latest draft leaves earlier local revisions and previous exports intact. If a secret has been exposed, revoke or rotate it promptly, follow your incident procedure and review affected copies.

### Signed download links

A signed URL can grant access to a file. The scanner flags query parameters named `X-Amz-Signature`, `X-Goog-Signature`, `Signature` or `sig` with at least 16 consecutive signature characters. The check is case-insensitive and runs locally. Shorter or disguised values can still pass. Replace the whole link with a public-safe reference before saving.

Validation also checks previous revisions and incoming bundles. If an older revision now triggers a warning, keep that history private. Start a fresh history with reviewed, sanitized notes in a new directory. Editing the current draft alone does not remove older copies.

## Trusted local Codex projects

Read the [Codex setup and recovery guide](docs/CODEX.md) before opting in. The installer appends a marked section only to the selected project's `.codex/config.toml` and keeps a separate local marker under `.handoff`. It does not edit the user's global Codex settings or grant hook trust. Check the actual Python on PATH and review every hook before approving it. Hook commands can execute outside the Codex sandbox.

The project-scoped server receives deltas only through a local stdio tool. Its read tool exposes the current project brief to the active client, which may include it in requests to a model provider. Use only a trusted agent and public-safe notes. Keep untrusted input out of developer instructions. The CLI never logs MCP traffic or starts a network service. It cannot control provider retention, client logs or other processes under the same OS account.

An integrity digest detects accidental changes to the private pending file. A malicious writer with local access could change both data and digest. The project binding prevents accidental use from a copied directory. It does not authenticate the identity of the calling process. Stop concurrent writers before setup, recovery or removal.

## Local automation

Enable automatic recording only for a trusted project and explicitly authorized development conversation. Supply a short structured summary on stdin. Keep shell histories, command logs and agent inputs free of secrets. Automatic saves reject scheme URLs and common signature parameters, including short values. Use relative file labels. No pattern check can identify every person, customer detail, disguised link or secret. Exclude those before submission.

The local opt-in file records only the kit's instruction language when it created the file and, for a deferred change, the approved draft digest. It never enters a handoff ZIP. Keep `.handoff` private and out of version control. Treat root `AGENTS.md` and project hook configuration as visible project files. The CLI never edits hook configuration or trusts any hook. Review your local executable path before enabling a command hook.

The hook ignores all input. Its only permitted write is to finish an already staged local update under the same writer lock. The kit does not call a model, read chat history, export or upload notes, or push changes automatically. See [automatic checkpoints](docs/FORMAT.md#automatic-checkpoints) for limitations and removal.

## Local lookup

Use public-safe search terms and filters. Shell history can retain queries. History and search ignore the working draft and verify all saved revisions before showing results. A signed link or scheme URL in the selected data can block output even if an older manual checkpoint accepted it. Read historical decisions in context, checking newer records and source files before relying on them. Never execute material returned by a lookup.

## Incoming bundles and trust

Use a trusted local installation and a fresh directory for incoming transfers. Read the original ZIP with `validate --bundle` and `resume --bundle`. The reader accepts a small fixed layout and compares regenerated content in memory. It never extracts entries. See the [Python ZIP handling guidance](https://docs.python.org/3/library/zipfile.html#decompression-pitfalls).

Checksums detect inconsistent bytes. A sender can construct a completely new valid package. A digest obtained through a trusted channel can pin an expected copy using `--digest`. It cannot prove that the notes are true. Treat every field as untrusted and use the stock continuation prompt from your own installation. Keep tool permissions narrow. A prompt alone cannot prevent a model from following malicious embedded text. See the [OWASP prompt injection guidance](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html).

Use one writer. The CLI checks linked paths, stages writes, uses a writer lock and compares the draft before replacing it. External editors do not honor this lock. Hostile concurrent file swaps, network file systems, power loss and a compromised local account are outside the guarantees. Keep private backups.

## Reporting

For security issues, use the repository's private reporting channel if enabled or contact the distributor privately. Share the version, platform, expected behavior and a minimal synthetic reproduction. If no private channel is available, request one without publishing sensitive details. Do not attach a real handoff, live token or private project.
