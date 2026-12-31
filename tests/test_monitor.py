import copy,datetime,importlib.util,json,pathlib,unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('review',ROOT/'scripts/review.py');review=importlib.util.module_from_spec(spec);spec.loader.exec_module(review)
class MonitorTests(unittest.TestCase):
 def setUp(self):self.d=json.loads((ROOT/'site/data/monitor.json').read_text())
 def record(self):
  latest=max(a['date'] for a in self.d['assessments'] if a['claim']=='H2')
  return dict(action='assess',claim='H2',approved=True,reviewer='Test reviewer',rationale='Test rationale',level=3,evidence=['E001'],date=latest,uncertainty='High')
 def test_unique_ids_and_references(self):
  ids=[e['id'] for e in self.d['evidence']];self.assertEqual(len(ids),len(set(ids)))
  for a in self.d['assessments']:
   self.assertTrue(-5<=a['level']<=5);self.assertTrue(set(a['evidence'])<=set(ids));datetime.date.fromisoformat(a['date'])
 def test_baseline_cutoff(self):
  for a in self.d['assessments']:
   if a['baseline']:
    self.assertEqual(a['date'],'2026-11-12')
    for e in self.d['evidence']:
     if e['id'] in a['evidence']:self.assertLessEqual(e['published'],a['date']);self.assertLessEqual(e['observed'],a['date'])
 def test_unapproved_test_blocks_update(self):
  self.d['claims'][1]['status']='draft'
  with self.assertRaisesRegex(AssertionError,'Approve the test first'):review.apply(self.d,self.record())
 def test_append_only_assessment(self):
  self.d['claims'][1]['status']='approved';old=copy.deepcopy(self.d['assessments']);review.apply(self.d,self.record());self.assertEqual(self.d['assessments'][:-1],old)
 def test_future_source_rejected(self):
  self.d['claims'][1]['status']='approved';self.d['evidence'][0]['published']='9999-12-31'
  with self.assertRaisesRegex(AssertionError,'Future evidence'):review.apply(self.d,self.record())
 def test_level_bounds(self):
  self.d['claims'][1]['status']='approved';r=self.record();r['level']=6
  with self.assertRaises(AssertionError):review.apply(self.d,r)
 def test_missing_evidence_rejected(self):
  self.d['claims'][1]['status']='approved';r=self.record();r['evidence']=[]
  with self.assertRaises(AssertionError):review.apply(self.d,r)
 def test_source_series_matches_row(self):
  series={s['source']:s for s in self.d['series_history']+[self.d['series']]}
  self.assertEqual([p['value'] for p in series['E001']['points']],[20.9,21,21.3,21.6,14.9,4.9])
  self.assertEqual(series['E015']['points'][0]['source'],'E001')
  self.assertEqual([p['value'] for p in series['E015']['points']],[20.9,21.1,21.4,21.6,15,5.1,9.1])
 def test_h2_preserves_old_assessments_and_fixed_reference(self):
  h2=next(c for c in self.d['claims'] if c['id']=='H2')
  old=next(c for c in self.d['claim_history'] if c['id']=='H2' and c['version']==1)
  self.assertEqual(h2['statement'],old['statement'])
  self.assertEqual((h2['version'],h2['status']),(2,'approved'))
  self.assertTrue(all(a['version']==1 for a in self.d['assessments'] if a['claim']=='H2' and a['date']<='2026-12-24'))
  rule=h2['benchmarks']
  self.assertEqual((rule['fixed_year'],rule['rolling_quarters'],rule['decline_percent']),(2025,4,10))
  self.assertEqual(rule['fixed_mean'],sum([20.9,21.1,21.4,21.6])/4)
  self.assertEqual(self.d['series']['baseline'],rule['fixed_mean'])
 def test_monthly_oil_comparisons_match_evidence(self):
  evidence={e['id']:e for e in self.d['evidence']}
  for row in self.d['series']['monthly_comparisons']:
   e=evidence[row['source']]
   self.assertIn('H2',e['claims'])
   self.assertEqual(row['date'],e['observed'])
   self.assertIn(str(row['value']),e['excerpt'])
 def test_december_revisions(self):
  evidence={e['id']:e for e in self.d['evidence']}
  self.assertEqual(evidence['E015']['correction_of'],'E001')
  updates=[a for a in self.d['assessments'] if a['date']=='2026-12-24']
  self.assertEqual({a['claim']:(a['previous'],a['level']) for a in updates},{'H1':(0,1),'H2':(2,3)})
  for a in updates:
   self.assertTrue(a['approved'] and not a['baseline'])
   self.assertIn('not expert-reviewed',a['reviewer'])
   self.assertTrue(a['evidence'])
   for key in a['evidence']:
    e=evidence[key]
    self.assertIn(a['claim'],e['claims'])
    self.assertLessEqual(max(e['observed'],e['published']),a['date'])
 def test_per_claim_directions(self):
  allowed={'Potential support','Potential challenge','Uncertainty only'}
  for e in self.d['evidence']:
   self.assertIn(e['direction'],allowed)
   for k,v in e.get('directions',{}).items():self.assertIn(k,e['claims']);self.assertIn(v,allowed)
 def test_transit_series_valid(self):
  t=json.loads((ROOT/'site/data/transits.json').read_text());rows=t['rows'];self.assertTrue(rows)
  dates=[r[0] for r in rows];self.assertEqual(dates,sorted(set(dates)))
  for d,total,tanker in rows:datetime.date.fromisoformat(d);self.assertTrue(0<=tanker<=total)
 def test_market_series_valid(self):
  m=json.loads((ROOT/'site/data/markets.json').read_text())
  for k in ('brent','rial'):
   rows=m[k]['rows'];self.assertTrue(rows,k);dates=[r[0] for r in rows];self.assertEqual(dates,sorted(set(dates)),k)
   for d,v in rows:datetime.date.fromisoformat(d);self.assertGreater(v,0)
  years=[r[0] for r in m['inflation']['rows']];self.assertEqual(years,sorted(set(years)))
 def test_oil_breakdown_consistent(self):
  for p in self.d['series']['points']:
   if 'crude' in p:self.assertLessEqual(abs(p['crude']+p['products']-p['value']),0.15,p)
if __name__=='__main__':unittest.main()
