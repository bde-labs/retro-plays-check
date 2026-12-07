from __future__ import annotations

import csv
import io
import json
import subprocess
import sys
import unittest
from pathlib import Path
from retro_plays_check import check_csv_texts
from retro_plays_check.parsing import PLAYS


def text(rows, header=PLAYS):
    out = io.StringIO(newline='')
    writer = csv.writer(out)
    writer.writerow(header)
    writer.writerows(rows)
    return out.getvalue()


def row(**changes):
    data = dict(gid='TST202501010', inning='1', top_bot='0', vis_home='0', score_v='0', score_h='0', balls='1', strikes='1', count='11', pitches='CBX', nump='3', pa='1', outs_pre='0', outs_post='0', runs='0')
    data.update(changes)
    return [data[k] for k in PLAYS]


def run(*args, input_text=None):
    return subprocess.run([sys.executable, '-B', '-m', 'retro_plays_check', *args], input=input_text, text=True, capture_output=True)


class CheckerTests(unittest.TestCase):
    def check(self, rows, info=None):
        return check_csv_texts(text(rows), info)

    def finding(self, result, check, severity):
        self.assertTrue(any(f['check'] == check and f['severity'] == severity for f in result['findings']), result)

    def test_clean_cbx_exits_0(self):
        r = self.check([row()]); self.assertEqual((r['exit_code'], r['findings']), (0, []))

    def test_sfs_count_unpadded_padded_and_wrong(self):
        for count, code, severity in [('2', 0, None), ('02', 0, 'warning'), ('20', 1, 'error')]:
            r = self.check([row(pitches='SFS', balls='0', strikes='2', count=count)])
            self.assertEqual(r['exit_code'], code)
            if severity: self.finding(r, 'count-encoding', severity)
            else: self.assertEqual(r['findings'], [])

    def test_count_unknown_and_no_pitch_data_info(self):
        r = self.check([row(count='??', balls='', strikes='')]); self.finding(r, 'count-encoding', 'info'); self.assertEqual(r['exit_code'], 0)
        self.assertEqual(self.check([row(count='??', balls='', strikes='1')])['exit_code'], 1)
        r = self.check([row(pitches='', nump='', pa='0', count='0', balls='0', strikes='0')]); self.assertIn('no pitch data', r['findings'][0]['message'])

    def test_fvcx_nump_valid_and_invalid(self):
        for n, code in [('3', 0), ('4', 1)]:
            r = self.check([row(pitches='FVCX', balls='1', strikes='2', count='12', nump=n)]); self.assertEqual(r['exit_code'], code)
            if code: self.finding(r, 'nump', 'error')

    def test_bbacc_nump_valid_and_invalid(self):
        for n, code in [('4', 0), ('5', 1)]:
            r = self.check([row(pitches='BBACC', balls='2', strikes='2', count='22', nump=n)]); self.assertEqual(r['exit_code'], code)
            if code: self.finding(r, 'nump', 'error')

    def test_vvvv_intentional_walk_nump_zero(self):
        r = self.check([row(pitches='VVVV', balls='3', strikes='0', count='30', nump='0')]); self.assertEqual(r['findings'], [])

    def test_dot_pitch_string_nump_info(self):
        r = self.check([row(pitches='B.SS.FS', balls='1', strikes='2', count='12', nump='4')]); self.finding(r, 'nump', 'info'); self.assertEqual(r['exit_code'], 0)

    def test_blank_pitches_nonblank_nump_error(self):
        r = self.check([row(pitches='', nump='0')]); self.finding(r, 'nump', 'error'); self.assertEqual(r['exit_code'], 1)

    def test_bbbb_replay_match_and_mismatch_warning(self):
        for b, count, expected in [('3', '30', 0), ('2', '20', 1)]:
            r = self.check([row(pitches='BBBB', balls=b, strikes='0', count=count, nump='4')]); self.assertEqual(r['exit_code'], 0); self.assertEqual(r['counts']['warning'], expected)

    def test_unknown_pitch_replay_possible_and_impossible_counts(self):
        for pitches, balls, strikes, count, nump, warnings in [
            ('UCX', '1', '1', '11', '3', 0),
            ('UCX', '0', '2', '2', '3', 0),
            ('UCX', '0', '1', '1', '3', 1),
            ('CCUX', '0', '2', '2', '4', 0),
            ('CCUX', '1', '2', '12', '4', 0),
            ('CCUX', '0', '1', '1', '4', 1),
            ('UBX', '0', '1', '1', '3', 1),
            ('U' * 50 + 'X', '3', '2', '32', '51', 0),
        ]:
            r = self.check([row(pitches=pitches, balls=balls, strikes=strikes, count=count, nump=nump)])
            self.assertEqual(r['exit_code'], 0, (pitches, balls, strikes, r))
            self.assertEqual(r['counts']['warning'], warnings, (pitches, balls, strikes, r))
            if warnings:
                self.finding(r, 'pitch-string', 'warning')

    def test_invalid_pitch_char_z_and_lowercase_error(self):
        r = self.check([row(pitches='ZbZ', nump='9')]); self.assertEqual(len(r['findings']), 1); self.finding(r, 'pitch-string', 'error')

    def test_outs_three_plays_short_nonfinal_warning_and_negative_delta_error(self):
        rows = [row(outs_pre=str(i), outs_post=str(i+1)) for i in range(3)]
        self.assertEqual(self.check(rows)['findings'], [])
        r = self.check(rows[:2]+[row(top_bot='1', vis_home='1')]); self.finding(r, 'outs-runs', 'warning')
        self.assertEqual(self.check(rows[:2])['counts']['warning'], 0)
        excessive = rows + [row(outs_pre='2', outs_post='3')]
        r = self.check(excessive)
        self.finding(r, 'outs-runs', 'warning')
        self.assertTrue(any('final half-inning' in f['message'] and 'sums to 4 outs' in f['message'] for f in r['findings']), r)
        for a,b in [('2','1'), ('0','4')]: self.finding(self.check([row(outs_pre=a, outs_post=b)]), 'outs-runs', 'error')

    def test_runs_gameinfo_match_mismatch_and_premature_score_h_error(self):
        plays = Path('samples/good-game.csv').read_text(encoding='utf-8')
        info = Path('samples/good-gameinfo.csv').read_text(encoding='utf-8')
        self.assertEqual(check_csv_texts(plays, info)['exit_code'], 0)
        self.assertEqual(check_csv_texts(plays, info.replace(',4,1', ',4,2'))['exit_code'], 1)
        self.finding(self.check([row(score_h='1')]), 'outs-runs', 'error')

    def test_gameinfo_gid_date_number_hometeam_duplicate_and_missing(self):
        header = ['gid','number','date','vruns','hruns','hometeam']
        base = ['TST202501010','0','20250101','0','0','TST']
        for i, value in [(1,'3'), (2,'20250102'), (5,'AAA'), (5,''), (0,'AAA202501010')]:
            changed = base.copy(); changed[i] = value
            self.assertEqual(self.check([row()], text([changed], header))['exit_code'], 1)
        self.assertEqual(self.check([row()], text([base[:-1]], header[:-1]))['exit_code'], 0)
        self.assertEqual(self.check([row()], text([base,base], header))['exit_code'], 1)
        self.assertEqual(self.check([row()], text([], header))['exit_code'], 1)
        invalid = base.copy(); invalid[3] = 'bad'
        mismatch = base.copy(); mismatch[4] = '2'
        for first in (invalid, base):
            result = self.check([row()], text([first, mismatch], header))
            messages = [f['message'] for f in result['findings'] if f['row'] == 3]
            self.assertTrue(any('duplicate gid' in message for message in messages))
            self.assertTrue(any('runs sum' in message for message in messages))

        huge = '9' * 5000
        plays = text([row(inning=huge, runs=huge), row(inning=huge, score_v=huge)])
        info = text([['TST202501010', '0', '20250101', huge, '0', 'TST']], header)
        self.assertEqual(check_csv_texts(plays, info)['findings'], [])
        result = self.check([row(outs_pre=huge, nump=huge)])
        self.finding(result, 'outs-runs', 'error')
        self.finding(result, 'nump', 'error')
        result = self.check([row(runs=huge), row(score_v='0')])
        self.assertTrue(any(huge in f['message'] for f in result['findings']))
        process = run('--json', '-', input_text=plays)
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertEqual(self.check([row(inning='1' * 140000)])['findings'], [])

    def test_quoted_embedded_newline_and_extra_columns(self):
        r = check_csv_texts(text([row()+['a\nb']], list(PLAYS)+['extra'])); self.assertEqual(r['findings'], [])
        r = check_csv_texts(text([row()[:-1]])); self.finding(r, 'csv-format', 'error')
        non_strict = ','.join(PLAYS) + '\n"TST"202501010,1,0,0,0,0,1,1,11,"CB"X,3,1,0,0,0\n'
        self.assertEqual(check_csv_texts(non_strict)['findings'], [])
        p = run('-', input_text=non_strict)
        self.assertEqual(p.returncode, 0, p.stderr)

    def test_json_output_and_committed_samples(self):
        for args, counts, code in [(['samples/good-game.csv','--gameinfo','samples/good-gameinfo.csv'], (0,0,0), 0), (['samples/warn-info.csv'], (0,3,3), 0), (['samples/bad-errors.csv','--gameinfo','samples/bad-gameinfo.csv'], (7,0,0), 1)]:
            p = run('--json', *args); self.assertEqual(p.returncode, code); data = json.loads(p.stdout)
            self.assertEqual(set(data), {'plays_file','gameinfo_file','plays_rows','gameinfo_rows','counts','exit_code','findings'})
            self.assertEqual(tuple(data['counts'][k] for k in ('error','warning','info')), counts)
            for f in data['findings']: self.assertEqual(set(f), {'file','row','check','severity','message'})

    def test_cli_missing_column_and_missing_options_exit_2(self):
        cases = [(['samples/bad-missing-count.csv'], None), ([], None), (['--gameinfo'], None), (['-', '--gameinfo','-'], ''), (['--bogus'], None), (['--js', 'samples/good-game.csv'], None), (['missing.csv'], None), (['-'], 'a,a\n'), (['-'], ''), (['-'], '\x00')]
        for args, content in cases:
            p = run(*args, input_text=content); self.assertEqual(p.returncode, 2, (args,p.stdout,p.stderr)); self.assertTrue(p.stderr)


if __name__ == '__main__':
    unittest.main()
