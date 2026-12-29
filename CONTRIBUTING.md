# Contributing

Start with Python 3.10+ and run these commands from the source root.

```sh
python -m unittest discover -s tests -v
python examples/replay.py
python -m examples.usage_adapter
```

After installing this tree with `python -m pip install .`, run `python examples/auto_replay.py` to exercise the installed CLI and simulated hook calls without a model or account.

Also run `python examples/codex_replay.py` in the environment containing the installed source. Check that the two local tools and generated command handlers preserve fresh facts across an interruption. The example simulates the client and never starts a model. Report actual Codex discovery and live turn testing separately.

Keep runtime dependencies at zero. The entry points are `handoff_kit.cli:main` and `python -m handoff_kit`. Use temporary directories for CLI tests. Add a regression test for each fix and keep both READMEs in sync. Include exact commands, OS, interpreter version and observed results in your change description.

Use invented examples only. Never submit real conversations, personal data, credentials or project archives. See [security guidance](SECURITY.md) for sensitive reports.

The byte representation of format 1 is part of the compatibility contract. Keep its templates, rendering and ZIP encoding stable. A change to those bytes requires a new format and a reader for previous exports. Test old exports and reject ambiguous input. Keep the distinction between user-reported evidence and results observed by a test runner.

Run `python scripts/release.py` to build the source and prompt archives under `dist/`. Check the explicit file list in that script when adding a source file. Install and test a freshly unpacked copy before distribution.
