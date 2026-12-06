from __future__ import annotations

from dataclasses import asdict
from .models import Finding
from .parsing import parse_csv, PLAYS, GAMEINFO
from .rules import UINT, decimal_int, decimal_text, valid_date, valid_gid, play_rules


def check_csv_texts(plays_text: str, gameinfo_text: str = None, plays_file: str = '<stdin>', gameinfo_file: str = None, bom_decoded: bool = False) -> dict:
    header, rows = parse_csv(plays_text, PLAYS, plays_file, bom_decoded=bom_decoded)
    if gameinfo_text is not None:
        gameinfo_file = gameinfo_file or '<gameinfo>'
        info_header, info_rows = parse_csv(gameinfo_text, GAMEINFO, gameinfo_file, bom_decoded=bom_decoded)
    else:
        info_rows = []
    findings = []
    games = {}
    halves = {}
    for number, values in enumerate(rows, 2):
        def emit(check, severity, message):
            findings.append(Finding(plays_file, number, check, severity, message))
        if len(values) != len(header):
            emit('csv-format', 'error', f'expected {len(header)} columns, got {len(values)}')
            continue
        row = dict(zip(header, values))
        gid_ok, inning_ok, outs_ok = play_rules(row, emit)
        if not gid_ok:
            continue
        gid = row['gid']
        game = games.setdefault(gid, {'first': number, 'v': 0, 'h': 0, 'corrupt': False, 'final': None})
        if inning_ok and row['top_bot'] in ('0', '1'):
            half = ((len(row['inning']), row['inning']), int(row['top_bot']))
            game['final'] = max(game['final'], half) if game['final'] is not None else half
            state = halves.setdefault((gid, half), {'last': number, 'outs': 0, 'valid': True})
            state['last'] = number
            if outs_ok:
                state['outs'] += decimal_int(row['outs_post']) - decimal_int(row['outs_pre'])
            else:
                state['valid'] = False
        if not UINT.fullmatch(row['runs']) or row['vis_home'] not in ('0', '1'):
            game['corrupt'] = True
        if not game['corrupt']:
            if UINT.fullmatch(row['score_v']) and UINT.fullmatch(row['score_h']):
                if (decimal_int(row['score_v']), decimal_int(row['score_h'])) != (game['v'], game['h']):
                    emit('outs-runs', 'error', f"score {row['score_v']}-{row['score_h']} does not match prior runs {decimal_text(game['v'])}-{decimal_text(game['h'])}")
            game['v' if row['vis_home'] == '0' else 'h'] += decimal_int(row['runs'])
    for (gid, half), state in sorted(halves.items(), key=lambda item: (item[1]['last'], item[0][0], item[0][1])):
        if not state['valid']:
            continue
        if half < games[gid]['final']:
            if state['outs'] != 3:
                findings.append(Finding(plays_file, state['last'], 'outs-runs', 'warning', f"non-final half-inning {gid} inning {half[0][1]} top_bot={half[1]} sums to {state['outs']} outs (expected 3)"))
        elif state['outs'] > 3:
            findings.append(Finding(plays_file, state['last'], 'outs-runs', 'warning', f"final half-inning {gid} inning {half[0][1]} top_bot={half[1]} sums to {state['outs']} outs (expected at most 3)"))
    if gameinfo_text is not None:
        seen = set()
        for number, values in enumerate(info_rows, 2):
            def emit_info(check, severity, message):
                findings.append(Finding(gameinfo_file, number, check, severity, message))
            if len(values) != len(info_header):
                emit_info('csv-format', 'error', f'expected {len(info_header)} columns, got {len(values)}')
                continue
            row = dict(zip(info_header, values))
            gid = row['gid']
            gid_ok = valid_gid(gid)
            date_ok = valid_date(row['date'])
            number_ok = row['number'] in ('0', '1', '2')
            scores_ok = all(UINT.fullmatch(row[k]) for k in ('vruns', 'hruns'))
            for key, valid in (('gid', gid_ok), ('number', number_ok), ('date', date_ok), ('vruns', bool(UINT.fullmatch(row['vruns']))), ('hruns', bool(UINT.fullmatch(row['hruns'])))):
                if not valid:
                    emit_info('outs-runs', 'error', f"invalid {key} '{row[key]}'")
            if not gid_ok:
                continue
            if date_ok and gid[3:11] != row['date']:
                emit_info('outs-runs', 'error', 'gid date disagrees with date')
            if number_ok and gid[11] != row['number']:
                emit_info('outs-runs', 'error', 'gid number disagrees with number')
            if 'hometeam' in row and gid[:3] != row['hometeam']:
                emit_info('outs-runs', 'error', 'gid prefix disagrees with hometeam')
            if gid in seen:
                emit_info('outs-runs', 'error', f'duplicate gid {gid}')
            seen.add(gid)
            if gid not in games:
                emit_info('outs-runs', 'error', f'gid {gid} has no play rows')
            elif scores_ok and not games[gid]['corrupt']:
                game = games[gid]
                if (game['v'], game['h']) != (decimal_int(row['vruns']), decimal_int(row['hruns'])):
                    emit_info('outs-runs', 'error', f"runs sum {decimal_text(game['v'])}-{decimal_text(game['h'])} disagrees with gameinfo vruns/hruns {row['vruns']}-{row['hruns']}")
        for gid, game in sorted(games.items(), key=lambda item: (item[1]['first'], item[0])):
            if gid not in seen:
                findings.append(Finding(plays_file, game['first'], 'outs-runs', 'error', f'gid {gid} missing from gameinfo'))
    counts = {severity: sum(f.severity == severity for f in findings) for severity in ('error', 'warning', 'info')}
    return {'plays_file': plays_file, 'gameinfo_file': gameinfo_file, 'plays_rows': len(rows), 'gameinfo_rows': len(info_rows), 'counts': counts, 'exit_code': int(counts['error'] > 0), 'findings': [asdict(f) for f in findings]}
