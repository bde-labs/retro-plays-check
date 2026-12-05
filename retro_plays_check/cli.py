from __future__ import annotations

import argparse
import json
import sys
from .checker import check_csv_texts


def main() -> int:
    parser = argparse.ArgumentParser(description='Check parsed play-by-play CSV rows.', allow_abbrev=False)
    parser.add_argument('--json', action='store_true')
    parser.add_argument('plays')
    parser.add_argument('--gameinfo')
    args = parser.parse_args()
    if args.gameinfo == '-':
        parser.error('--gameinfo cannot be -')
    try:
        if args.plays == '-':
            plays = sys.stdin.buffer.read().decode('utf-8-sig')
            name = '<stdin>'
        else:
            with open(args.plays, encoding='utf-8-sig', newline='') as source:
                plays = source.read()
            name = args.plays
        info = None
        if args.gameinfo is not None:
            with open(args.gameinfo, encoding='utf-8-sig', newline='') as source:
                info = source.read()
        result = check_csv_texts(plays, info, name, args.gameinfo, bom_decoded=True)
    except (OSError, UnicodeError, ValueError) as exc:
        print(f'error: {exc}', file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result))
    else:
        for f in result['findings']:
            print(f"{f['file']}:{f['row']} {f['check']} {f['severity']}: {f['message']}")
        c = result['counts']
        print(f"Summary: {c['error']} errors, {c['warning']} warnings, {c['info']} info ({result['plays_rows']} play rows checked)")
    return result['exit_code']
