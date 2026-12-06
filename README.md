# retro-plays-check

Offline checker for synthetic Retrosheet-format play-by-play CSV rows and optional gameinfo reconciliation.

[![Checks](https://github.com/bde-labs/retro-plays-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/retro-plays-check/actions/workflows/checks.yml) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Zero Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen) ![MIT License](https://img.shields.io/badge/license-MIT-green)

## Quickstart

Run directly with `uvx` or install with `pipx` (Python 3.9+, zero dependencies):

```sh
# Run without installing
uvx --from git+https://github.com/bde-labs/retro-plays-check retro-plays-check path/to/plays.csv --gameinfo path/to/gameinfo.csv

# Or install as a CLI command
pipx install git+https://github.com/bde-labs/retro-plays-check
retro-plays-check --json path/to/plays.csv

# Or clone the repository and run on bundled samples
git clone https://github.com/bde-labs/retro-plays-check.git && cd retro-plays-check
python3 -B -m retro_plays_check samples/good-game.csv --gameinfo samples/good-gameinfo.csv
```

The bundled synthetic sample exits 0:

```
Summary: 0 errors, 0 warnings, 0 info (7 play rows checked)
```

## Overview

This offline engineering demo checks synthetic parsed play-by-play CSV rows. It is not advice and makes no claim about any real player, team, or game. Retrosheet makes no accuracy guarantee.

Run from this directory with Python 3.9 or newer:

```sh
python3 -B -m retro_plays_check [--json] PLAYS.csv [--gameinfo GAMEINFO.csv]
```

Use `-` for plays on standard input. The exit code is 0 for no errors, 1 for findings with errors, and 2 for input or command errors. JSON provides the same findings and counts as text.

The checker validates count encoding, replays pitch strings, checks thrown pitch counts, and validates outs and runs, including optional gameinfo reconciliation. It reports malformed CSV row widths separately. Warnings and informational findings do not change the exit code.

Retrosheet's official documentation pages (`eventfile.htm`, `plays.html`, and `notice.txt`) govern. The fixtures contain only invented rows.

The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at "www.retrosheet.org".

## Contributing

Bug reports, edge cases, and pull requests are welcome via [GitHub Issues](https://github.com/bde-labs/retro-plays-check/issues) and [Discussions](https://github.com/bde-labs/retro-plays-check/discussions). Run `bash check` before submitting changes.
