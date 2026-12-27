# Where this kit fits

A coding session can end while the work is still open. The design question is what a person can review, transfer and check in a fresh environment.

| Existing approach | What it does | Design choice in this kit |
| --- | --- | --- |
| [OpenAI Codex project instructions](https://learn.chatgpt.com/docs/agent-configuration/agents-md) | Codex assembles global and directory-specific guidance when a run starts. | Put a recurring note-taking routine in a short starter prompt. Keep project claims in a separate data file. |
| [Claude Code memory](https://code.claude.com/docs/en/memory) | Project instructions and automatically collected memories help carry knowledge between sessions. | Let the user choose exactly which current facts and uncertainties travel to another tool. |
| [OpenAI Responses compaction](https://developers.openai.com/api/docs/guides/compaction) | A compacted item can carry forward context in a smaller, opaque representation. | Provide readable summaries and explicit provenance for review at a session boundary. |
| [Cline Memory Bank](https://docs.cline.bot/best-practices/memory-bank) | Several Markdown documents cover purpose, architecture, current work and progress. | Generate four views from one validated draft to reduce drift. Retain a revision chain locally. |
| [Repomix security](https://repomix.com/guide/security) | Checks selected repository files for likely sensitive material when preparing AI input. | Accept only explicit handoff notes, scan them locally and never walk the repository or include its files. |

## A concrete difference

The [Reading Queue replay](../examples/demo/README.md) records a failed check at `queue-v1`. Once the fix changes the code reference to `queue-v2`, the same result appears as stale. A current pass and an unresolved product question remain visible together. Reopening the original ZIP still yields the first report. A conflicting base digest stops a stale writer, and editing a generated summary breaks validation.

The useful combination is a bounded, source-attributed brief, evidence tied to a declared code version and an independently checkable transfer. These tools can be used together. This comparison makes no claim that any one feature is unique. It does not imply an official integration or a live connection to any provider.
