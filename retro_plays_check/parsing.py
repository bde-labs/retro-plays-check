from __future__ import annotations

import csv
import io

PLAYS = ('gid', 'inning', 'top_bot', 'vis_home', 'score_v', 'score_h', 'balls', 'strikes', 'count', 'pitches', 'nump', 'pa', 'outs_pre', 'outs_post', 'runs')
GAMEINFO = ('gid', 'number', 'date', 'vruns', 'hruns')


def parse_csv(text: str, required: tuple, name: str, bom_decoded: bool = False) -> tuple:
    if '\x00' in text:
        raise ValueError(f'{name}: NUL byte in input')
    if not bom_decoded and text.startswith('\ufeff'):
        text = text[1:]
    previous_limit = csv.field_size_limit()
    try:
        csv.field_size_limit(max(previous_limit, len(text)))
        try:
            rows = list(csv.reader(io.StringIO(text, newline='')))
        except csv.Error as exc:
            raise ValueError(f'{name}: CSV error: {exc}') from exc
    finally:
        csv.field_size_limit(previous_limit)
    if not rows:
        raise ValueError(f'{name}: empty file')
    header = rows[0]
    if len(set(header)) != len(header):
        raise ValueError(f'{name}: duplicate column name')
    missing = [column for column in required if column not in header]
    if missing:
        raise ValueError(f'{name}: missing required columns: {", ".join(missing)}')
    return header, rows[1:]
