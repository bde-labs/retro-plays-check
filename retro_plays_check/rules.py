from __future__ import annotations

import datetime
import re

UINT = re.compile(r'(?:0|[1-9][0-9]*)\Z')
SIGNED = re.compile(r'-?(?:0|[1-9][0-9]*)\Z')
INNING = re.compile(r'[1-9][0-9]*\Z')
GID = re.compile(r'([A-Z]{3})([0-9]{4})([0-9]{2})([0-9]{2})([0-2])\Z')
DATE = re.compile(r'[0-9]{8}\Z')
BALLS = set('0123')
STRIKES = set('012')
LETTERS = set('BIPVACKMQSFLORTHUXY')
ALLOWED = LETTERS | set('+*.>123N')


def decimal_int(value: str) -> int:
    """Convert a validated decimal string without a digit limit."""
    negative = value.startswith('-')
    digits = value[1:] if negative else value
    result = 0
    for start in range(0, len(digits), 9):
        chunk = digits[start:start + 9]
        result = result * (10 ** len(chunk)) + int(chunk)
    return -result if negative else result


def decimal_text(value: int) -> str:
    """Format an integer without a digit limit."""
    if value < 0:
        return '-' + decimal_text(-value)
    chunks = []
    while value >= 1000000000:
        value, remainder = divmod(value, 1000000000)
        chunks.append(f'{remainder:09d}')
    return str(value) + ''.join(reversed(chunks))


def valid_date(value: str) -> bool:
    if not DATE.fullmatch(value):
        return False
    try:
        datetime.date(int(value[:4]), int(value[4:6]), int(value[6:]))
        return True
    except ValueError:
        return False


def valid_gid(value: str) -> bool:
    return bool(GID.fullmatch(value)) and valid_date(value[3:11])


def play_rules(row: dict, emit) -> tuple:
    b, s, count, pitches, pa = (row[k] for k in ('balls', 'strikes', 'count', 'pitches', 'pa'))
    if pa not in ('0', '1'):
        emit('count-encoding', 'error', f"invalid pa '{pa}'")
    valid_counts = b in BALLS and s in STRIKES
    if count == '??':
        emit('count-encoding', 'info', "count is unknown ('??')")
        if not (valid_counts or (b == '' and s == '')):
            emit('count-encoding', 'error', 'invalid balls or strikes for unknown count')
    elif not valid_counts:
        emit('count-encoding', 'error', 'invalid balls or strikes')
    else:
        expected = str(10 * int(b) + int(s))
        if count != expected:
            if b == '0' and count == '0' + s:
                emit('count-encoding', 'warning', f"padded count '{count}' (the 2025 files write '{expected}')")
            else:
                emit('count-encoding', 'error', f"count '{count}' does not match 10*balls+strikes ('{expected}')")
    if pitches == '' and pa == '0' and count == '0' and b == '0' and s == '0':
        emit('count-encoding', 'info', 'no pitch data (blank pitches with pa=0 and count=0 cannot be distinguished from 0-0 by count alone)')
    invalid = list(dict.fromkeys(c for c in pitches if c not in ALLOWED))
    if invalid:
        emit('pitch-string', 'error', 'invalid pitch character(s): ' + ', '.join(repr(c) for c in invalid))
    else:
        letters = [c for c in pitches if c in LETTERS]
        if pa == '1' and letters and count != '??' and valid_counts:
            prior = letters[:-1]
            if 'U' in prior:
                states = {(0, 0)}
                for c in prior:
                    next_states = set()
                    for rb, rs in states:
                        if c in 'BIPV':
                            candidates = ((rb + 1, rs),)
                        elif c in 'ACKMQS':
                            candidates = ((rb, rs + 1),)
                        elif c in 'FLORT':
                            candidates = ((rb, rs + (1 if rs < 2 else 0)),)
                        elif c == 'U':
                            candidates = ((rb + 1, rs), (rb, rs + 1)) + (((rb, rs),) if rs >= 2 else ())
                        else:
                            candidates = ((rb, rs),)
                        for nb, ns in candidates:
                            if nb <= 3 and ns <= 2:
                                next_states.add((nb, ns))
                    states = next_states
                    if not states:
                        break
                if (int(b), int(s)) not in states:
                    emit('pitch-string', 'warning', f'pitch replay with unknown pitch cannot reach {b}-{s}')
            else:
                rb = rs = 0
                for c in prior:
                    if c in 'BIPV':
                        rb += 1
                    elif c in 'ACKMQS':
                        rs += 1
                    elif c in 'FLORT' and rs < 2:
                        rs += 1
                if (rb, rs) != (int(b), int(s)):
                    emit('pitch-string', 'warning', f'pitch replay gives {rb}-{rs}, row states {b}-{s}')
        nump = row['nump']
        if not pitches:
            if nump:
                emit('nump', 'error', f"blank pitches requires blank nump, got '{nump}'")
        elif '.' in pitches:
            emit('nump', 'info', "nump rule for '.' rows is not documented")
        else:
            expected_nump = sum(c not in 'VA' for c in letters)
            if not UINT.fullmatch(nump) or nump != str(expected_nump):
                emit('nump', 'error', f"nump '{nump}' does not match thrown pitch count {expected_nump}")
    gid_ok = valid_gid(row['gid'])
    if not gid_ok:
        emit('outs-runs', 'error', f"invalid gid '{row['gid']}'")
    inning_ok = bool(INNING.fullmatch(row['inning']))
    if not inning_ok:
        emit('outs-runs', 'error', f"invalid inning '{row['inning']}'")
    for key in ('top_bot', 'vis_home'):
        if row[key] not in ('0', '1'):
            emit('outs-runs', 'error', f"invalid {key} '{row[key]}'")
    pre, post = row['outs_pre'], row['outs_post']
    outs_ok = bool(SIGNED.fullmatch(pre) and SIGNED.fullmatch(post))
    if outs_ok:
        a, z = decimal_int(pre), decimal_int(post)
        delta = z - a
        outs_ok = 0 <= a <= 3 and 0 <= z <= 3 and 0 <= delta <= 3
        if not outs_ok:
            emit('outs-runs', 'error', f'invalid outs transition {pre} to {post} (delta {decimal_text(delta)})')
    else:
        emit('outs-runs', 'error', f'invalid outs transition {pre} to {post}')
    for key in ('score_v', 'score_h', 'runs'):
        if not UINT.fullmatch(row[key]):
            emit('outs-runs', 'error', f"invalid {key} '{row[key]}'")
    return gid_ok, inning_ok, outs_ok
