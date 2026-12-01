import copy
import csv
from html.parser import HTMLParser
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from analyse import analyse, location_reason, norm, rank_trios, trial_reason


def fixture():
    return {'protocolSection': {
        'identificationModule': {'nctId': 'NCT00000001', 'briefTitle': 'Treatment study'},
        'statusModule': {'overallStatus': 'RECRUITING', 'lastUpdatePostDateStruct': {'date': '2026-11-01'}},
        'designModule': {'studyType': 'INTERVENTIONAL', 'phases': ['PHASE3'], 'designInfo': {'primaryPurpose': 'TREATMENT'}},
        'sponsorCollaboratorsModule': {'leadSponsor': {'name': 'Example Sponsor', 'class': 'INDUSTRY'}},
        'conditionsModule': {'conditions': ['Lung Cancer']},
        'armsInterventionsModule': {'interventions': [{'type': 'DRUG'}]},
        'contactsLocationsModule': {'locations': [{'country': 'Spain', 'city': 'Madrid', 'facility': 'Hospital Example', 'status': 'RECRUITING'}]}
    }}


class AnalysisTests(unittest.TestCase):
    def test_local_status_is_required_and_never_inferred(self):
        s = fixture()
        del s['protocolSection']['contactsLocationsModule']['locations'][0]['status']
        rows, _, q, _ = analyse([s])
        self.assertEqual(rows, [])
        self.assertEqual(q['location_filter_drops']['missing_site_recruitment_status'], 1)

    def test_duplicate_and_conflicting_site_rows(self):
        s = fixture()
        locations = s['protocolSection']['contactsLocationsModule']['locations']
        locations.append(copy.deepcopy(locations[0]))
        rows, _, q, _ = analyse([s])
        self.assertEqual(len(rows), 1)
        self.assertEqual(q['duplicate_site_trial_rows_removed'], 1)
        locations[1]['status'] = 'COMPLETED'
        self.assertEqual(analyse([s])[0], [])

    def test_filters_reject_stale_noncommercial_and_coded_sites(self):
        s = fixture()
        s['protocolSection']['statusModule']['lastUpdatePostDateStruct']['date'] = '2025-11-30'
        self.assertEqual(trial_reason(s), 'update_outside_date_window')
        s = fixture()
        s['protocolSection']['sponsorCollaboratorsModule']['leadSponsor']['class'] = 'OTHER'
        self.assertEqual(trial_reason(s), 'not_named_industry_lead_sponsor')
        self.assertEqual(location_reason({'country':'Spain','city':'Madrid','facility':'Investigational Site 12','status':'RECRUITING'}), 'generic_or_coded_facility')

    def test_mechanical_normalisation_does_not_guess_aliases(self):
        self.assertEqual(norm('Vall d’Hebrón'), norm('Vall D Hebron'))
        self.assertNotEqual(norm('Institut Curie'), norm('Institut Curie - Oncology Department'))

    def test_intersection_not_union_and_country_coverage(self):
        rows = []
        for nct, countries, sponsor in [('A', ['Spain','Germany','France'], 's1'),('B',['Spain','Germany'],'s2'),('C',['Spain','Germany','France'],'s2')]:
            for c in countries:
                rows.append({'nct_id':nct,'country':c,'site_key':c+' site','sponsor_key':sponsor})
        ranked, eligible = rank_trios(rows + rows[:1])
        self.assertEqual(eligible, {'A','C'})
        self.assertEqual(ranked[0]['nct_ids'], ['A','C'])
        self.assertEqual(ranked[0]['shared_sponsors'], 2)
        self.assertEqual(len(ranked), 1)

    def test_published_snapshot_and_all_four_ties(self):
        with (ROOT / 'cleaned-trial-sites.csv').open() as f:
            rows = list(csv.DictReader(f))
        ranked, eligible = rank_trios(rows)
        self.assertEqual(len(rows), 5323)
        self.assertEqual(len(eligible), 142)
        self.assertEqual(len(ranked), 174263)
        self.assertEqual([(r['shared_trials'],r['shared_sponsors']) for r in ranked[:4]], [(6,3)]*4)
        self.assertLess(ranked[4]['shared_trials'], 6)
        self.assertEqual(len({tuple(r['nct_ids']) for r in ranked[:4]}), 1)
        best = ranked[0]
        self.assertEqual(sum(r['nct_id'] in best['nct_ids'] and r['site_key'] in best['sites'] for r in rows), 18)
        self.assertTrue(all(r['site_status'] == 'RECRUITING' and '2025-12-01' <= r['last_update_posted'] <= '2026-12-01' for r in rows))
        by_trial = {r['nct_id']:r for r in rows}
        self.assertEqual(sorted(by_trial[n]['phase'] for n in best['nct_ids']), ['2/3','3','3','3','3','3'])
        self.assertTrue(all('lung' in by_trial[n]['conditions'].lower() for n in best['nct_ids']))

    def test_static_page_has_sourced_rows_and_one_data_download(self):
        class Page(HTMLParser):
            def __init__(self):
                super().__init__(); self.scripts=0; self.downloads=[]; self.in_body=False; self.rows=[]; self.links=0
            def handle_starttag(self,tag,attrs):
                attrs=dict(attrs)
                if tag=='script': self.scripts+=1
                if tag=='tbody': self.in_body=True
                if tag=='tr' and self.in_body: self.links=0
                if tag=='a' and self.in_body and attrs.get('href','').startswith('https://clinicaltrials.gov/study/NCT'): self.links+=1
                if tag=='a' and 'download' in attrs: self.downloads.append(attrs['href'])
            def handle_endtag(self,tag):
                if tag=='tr' and self.in_body: self.rows.append(self.links)
                if tag=='tbody': self.in_body=False
        p=Page(); p.feed((ROOT/'index.html').read_text())
        self.assertEqual(p.scripts,0)
        self.assertEqual(p.downloads,['cleaned-trial-sites.csv'])
        self.assertEqual(len(p.rows),29)
        self.assertTrue(all(n>0 for n in p.rows))


if __name__ == '__main__':
    unittest.main()
