import datetime
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

from scripts import markets


DATA = markets.ROOT / 'site/data'


class CoverageTests(unittest.TestCase):
    def test_weekly_review(self):
        review = json.loads((DATA / 'coverage.json').read_text())
        completed = datetime.date.fromisoformat(review['completed'])
        following = datetime.date.fromisoformat(review['next_review'])
        self.assertIn((following - completed).days, range(1, 8))
        self.assertEqual(following.weekday(), 3)
        self.assertTrue(review['publications'])
        for item in review['publications']:
            self.assertLessEqual(datetime.date.fromisoformat(item['published']), completed)
            self.assertTrue(item['source'].strip() and item['title'].strip())
            url = urlsplit(item['url'])
            self.assertEqual(url.scheme, 'https')
            self.assertTrue(url.hostname)
        self.assertIsInstance(review['gaps'], list)
        self.assertTrue(all(gap.strip() for gap in review['gaps']))
        ledger = json.loads((DATA / 'monitor.json').read_text())['evidence']
        added = review['evidence_added']
        self.assertEqual(len(added), len(set(added)))
        self.assertLessEqual(set(added), {e['id'] for e in ledger if e['collected'] <= review['completed']})

    def test_executive_assessments(self):
        entries = json.loads((DATA / 'summaries.json').read_text())
        review = json.loads((DATA / 'coverage.json').read_text())
        ledger = json.loads((DATA / 'monitor.json').read_text())['evidence']
        collected = {e['id']: e['collected'] for e in ledger}
        dates = [entry['date'] for entry in entries]
        self.assertEqual(dates, sorted(set(dates)))
        self.assertEqual(dates[0], '2026-12-24')
        self.assertEqual(dates[-1], review['completed'])
        for entry in entries:
            with self.subTest(date=entry['date']):
                self.assertEqual(datetime.date.fromisoformat(entry['date']).isoformat(), entry['date'])
                self.assertIsInstance(entry['paragraphs'], list)
                self.assertTrue(entry['paragraphs'])
                copy = [entry['lead'], *entry['paragraphs']]
                self.assertTrue(all(p.strip() for p in copy))
                self.assertIn(len(' '.join(copy).split()), range(100, 151))
                self.assertTrue(entry['sources'])
                for source in entry['sources']:
                    self.assertTrue(source['label'].strip())
                    self.assertNotEqual('evidence' in source, 'url' in source)
                    if 'evidence' in source:
                        self.assertIn(source['evidence'], collected)
                        self.assertLessEqual(collected[source['evidence']], entry['date'])
                    else:
                        self.assertTrue(source['url'].startswith('https://'))
                        self.assertTrue(urlsplit(source['url']).hostname)

    def test_page_checks_archived(self):
        archive = markets.ROOT / 'archive/source-checks-2026-12-24.json'
        self.assertEqual(len(json.loads(archive.read_text())['candidates']), 58)
        self.assertFalse((DATA / 'collection.json').exists())


class BrentTests(unittest.TestCase):
    rows = [['2025-01-02', 76.5], ['2025-01-03', 78.1]]

    @patch.object(markets, 'fred_brent')
    @patch.object(markets, 'brent', return_value=rows)
    def test_primary_recovery(self, primary, backup):
        series = markets.refresh_brent(dict(provider='FRED', rows=self.rows, fallback_reason='old'))
        self.assertEqual(series['provider'], 'EIA')
        self.assertNotIn('fallback_reason', series)
        backup.assert_not_called()

    @patch.object(markets, 'brent', side_effect=OSError('403 Forbidden'))
    @patch.object(subprocess, 'run')
    def test_fred_on_primary_failure(self, run, primary):
        run.return_value = subprocess.CompletedProcess([], 0, stdout=(
            'observation_date,DCOILBRENTEU\n2018-12-31,52.1\n2025-01-01,.\n'
            '2025-01-02,76.50\n2025-01-03,78.10\n2025-01-06,\n'))
        series = markets.refresh_brent({'rows': self.rows[:1]})
        self.assertEqual(series['rows'], self.rows)
        self.assertEqual(series['provider'], 'FRED')
        self.assertIn('403', series['fallback_reason'])
        self.assertIn('DCOILBRENTEU', series['url'])

    @patch.object(subprocess, 'run')
    def test_wrong_feed_rejected(self, run):
        run.return_value = subprocess.CompletedProcess([], 0, stdout='date,other\n2025-01-02,75\n')
        with self.assertRaisesRegex(ValueError, 'columns'):
            markets.fred_brent()

    @patch.object(markets, 'inflation', return_value=[[2025, 42.2]])
    @patch.object(markets, 'rial', return_value=[['2025-01-02', 765000]])
    @patch.object(markets, 'fred_brent', side_effect=TimeoutError('Timed out'))
    @patch.object(markets, 'brent', return_value=rows[1:])
    def test_incomplete_primary_and_failed_backup_keep_previous_series(self, *_):
        prev = dict(provider='FRED', source='EIA via FRED', rows=self.rows,
                    retrieved_at='2025-01-05T00:00:00+00:00', url='https://fred.stlouisfed.org/')
        with tempfile.TemporaryDirectory() as tmp, patch.object(markets, 'OUT', Path(tmp) / 'test.json'):
            markets.OUT.write_text(json.dumps({'brent': prev}))
            with patch('builtins.print'):
                markets.main()
            result = json.loads(markets.OUT.read_text())
        for key, value in prev.items():
            self.assertEqual(result['brent'][key], value)
        self.assertIn('omits', result['brent']['error'])
        self.assertIn('FRED: Timed out', result['brent']['error'])
        self.assertIsNone(result['rial']['error'])
        self.assertIsNone(result['inflation']['error'])
