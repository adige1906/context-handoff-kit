# Changelog

## Unreleased

- Added one-time project setup for local Codex, two stdio MCP tools and seven lifecycle handlers. Agents can submit fresh, validated updates without asking the user to run a checkpoint command.
- Added interrupted-save recovery, pending-update protection, reversible configuration and an offline Codex integration replay.

- Added opt-in, digest-checked milestone updates and local status reporting. The existing schema and format 1 ZIP bytes are unchanged.
- Added English and Turkish agent instructions, optional Codex hook definitions and an installed CLI replay that uses synthetic data.
- Added a UTC changelog, month index and bounded record search by text, date, version and affected path. Replaced decisions remain available in earlier checkpoints.
- Added previous and new behavior plus rationale to milestone input, and a replay comparison of full and targeted CLI output sizes.
- Blocked common signed download links in the privacy scanner. Automatic updates also reject scheme URLs and short signature parameters.

## 0.1.0

Initial local release. Schema 1 and bundle format 1.

- Added English and Turkish startup and continuation prompts.
- Added a strict JSON draft, four generated Markdown views and a linked local revision history.
- Added repeatable checkpoint and export operations, conflict checks, recovery for interrupted saves and standalone ZIP validation.
- Added source and evidence fields, stale test labels, privacy screening and explicit context budget alerts.
- Included the Reading Queue replay, example adapter and automated checks.
