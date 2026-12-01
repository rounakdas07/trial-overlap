#!/usr/bin/env python3
"""Select trial-site records and rank every cross-country three-site overlap.

All classifications are mechanical. No institution aliases or fit labels are
entered by hand. The as-of date and filters are explicit and reproducible.
"""
from collections import Counter, defaultdict
import csv
import datetime as dt
import gzip
import hashlib
import itertools
import json
from pathlib import Path
import random
import re
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
COUNTRIES = ('Spain', 'Germany', 'France')
AS_OF = dt.date(2026, 12, 1)
CUTOFF = dt.date(2025, 12, 1)
ONCOLOGY = re.compile(r'cancer|carcinoma|sarcoma|leuk[ae]?emia|lymphoma|myeloma|glioma|'
                      r'melanoma|mesothelioma|neuroblastoma|medulloblastoma|retinoblastoma|'
                      r'malignan|solid\s+tumou?r', re.I)
GENERIC = re.compile(r'\b(?:investigational|investigator|investigation|research|study|trial)\s+site\b|'
                     r'\b(?:local|clinical trial)\s+site\b|\bsite\s*(?:number|no\.?|id|#|\d)|'
                     r'\b(?:call|contact)\b.*\b(?:centre|center|information|sponsor)\b|'
                     r'^site\b|^clinical (?:research )?site\b|^not (?:available|provided)|^unknown$', re.I)
FIELDS = ['nct_id', 'title', 'lead_sponsor', 'sponsor_key', 'phase', 'conditions',
          'last_update_posted', 'country', 'city', 'facility', 'site_key',
          'site_status', 'source_url']


def norm(value):
    value = unicodedata.normalize('NFKD', value.casefold())
    value = ''.join(c for c in value if not unicodedata.combining(c))
    return ' '.join(re.sub(r'[^\w]+', ' ', value).split())


def trial_reason(study):
    p = study.get('protocolSection', {})
    ident = p.get('identificationModule', {})
    status = p.get('statusModule', {})
    design = p.get('designModule', {})
    sponsor = p.get('sponsorCollaboratorsModule', {}).get('leadSponsor', {})
    if not re.fullmatch(r'NCT\d{8}', ident.get('nctId', '')):
        return 'missing_or_invalid_trial_id'
    if status.get('overallStatus') != 'RECRUITING':
        return 'not_recruiting_overall'
    if design.get('studyType') != 'INTERVENTIONAL':
        return 'not_interventional'
    if design.get('designInfo', {}).get('primaryPurpose') != 'TREATMENT':
        return 'not_treatment_purpose'
    if not set(design.get('phases', [])) & {'PHASE2', 'PHASE3'}:
        return 'not_phase_2_or_3'
    if sponsor.get('class') != 'INDUSTRY' or not sponsor.get('name', '').strip():
        return 'not_named_industry_lead_sponsor'
    if not any(x.get('type') in {'DRUG', 'BIOLOGICAL'} for x in p.get('armsInterventionsModule', {}).get('interventions', [])):
        return 'no_drug_or_biological_intervention'
    conditions = p.get('conditionsModule', {}).get('conditions', [])
    if not any(ONCOLOGY.search(x) for x in conditions):
        return 'no_explicit_oncology_condition'
    try:
        updated = dt.date.fromisoformat(status.get('lastUpdatePostDateStruct', {}).get('date', ''))
    except ValueError:
        return 'missing_or_incomplete_update_date'
    if updated < CUTOFF or updated > AS_OF:
        return 'update_outside_date_window'
    return None


def location_reason(loc):
    if loc.get('country') not in COUNTRIES:
        return 'outside_target_countries'
    if not loc.get('status'):
        return 'missing_site_recruitment_status'
    if loc['status'] != 'RECRUITING':
        return 'site_not_recruiting'
    facility = ' '.join(loc.get('facility', '').split())
    city = ' '.join(loc.get('city', '').split())
    if not facility or not city:
        return 'missing_facility_or_city'
    if GENERIC.search(facility) or not re.search(r'[A-Za-zÀ-ÿ]{3}', facility):
        return 'generic_or_coded_facility'
    return None


def site_key(loc):
    return ' | '.join(norm(loc.get(k, '')) for k in ('country', 'city', 'facility'))


def analyse(studies):
    trial_drops, location_drops = Counter(), Counter()
    trial_audit, seen, rows, variants = [], {}, [], defaultdict(set)
    locations_examined = eligible_trials = duplicate_trials = duplicate_pairs = 0
    for study in studies:
        p = study.get('protocolSection', {})
        nct = p.get('identificationModule', {}).get('nctId', '')
        digest = hashlib.sha256(json.dumps(study, sort_keys=True).encode()).hexdigest()
        if nct in seen:
            assert seen[nct] == digest, f'Conflicting duplicate trial: {nct}'
            duplicate_trials += 1
            continue
        seen[nct] = digest
        reason = trial_reason(study)
        if reason:
            trial_drops[reason] += 1
            trial_audit.append({'nct_id': nct, 'result': reason})
            continue
        eligible_trials += 1
        locations = p.get('contactsLocationsModule', {}).get('locations', [])
        grouped_status = defaultdict(set)
        for loc in locations:
            if loc.get('country') in COUNTRIES and loc.get('facility') and loc.get('city'):
                grouped_status[site_key(loc)].add(loc.get('status', ''))
        kept_in_trial, pair_keys = 0, set()
        for loc in locations:
            locations_examined += 1
            reason = location_reason(loc)
            key = site_key(loc)
            if reason is None and len(grouped_status[key]) > 1:
                reason = 'conflicting_status_for_same_site_trial'
            if reason:
                location_drops[reason] += 1
                continue
            if key in pair_keys:
                duplicate_pairs += 1
                continue
            pair_keys.add(key)
            facility = ' '.join(loc['facility'].split())
            city = ' '.join(loc['city'].split())
            variants[key].add((facility, city, loc['country']))
            sponsor = p['sponsorCollaboratorsModule']['leadSponsor']['name'].strip()
            rows.append({'nct_id': nct, 'title': p['identificationModule']['briefTitle'],
                         'lead_sponsor': sponsor, 'sponsor_key': norm(sponsor),
                         'phase': '/'.join(x.replace('PHASE', '') for x in p['designModule']['phases']),
                         'conditions': '; '.join(p['conditionsModule']['conditions']),
                         'last_update_posted': p['statusModule']['lastUpdatePostDateStruct']['date'],
                         'country': loc['country'], 'city': city, 'facility': facility,
                         'site_key': key, 'site_status': 'RECRUITING',
                         'source_url': f'https://clinicaltrials.gov/study/{nct}'})
            kept_in_trial += 1
        trial_audit.append({'nct_id': nct, 'result': 'kept' if kept_in_trial else 'no_eligible_site'})
    rows.sort(key=lambda r: (r['country'], r['site_key'], r['nct_id']))
    kept_trials = {r['nct_id'] for r in rows}
    quality = {'as_of': AS_OF.isoformat(), 'update_cutoff': CUTOFF.isoformat(),
               'trial_rows_pulled': len(studies), 'duplicate_trials_removed': duplicate_trials,
               'unique_trials_screened': len(seen), 'trial_filter_drops': dict(trial_drops),
               'trials_passing_study_filters': eligible_trials,
               'trials_without_an_eligible_site': eligible_trials - len(kept_trials),
               'trials_kept': len(kept_trials), 'locations_examined': locations_examined,
               'location_filter_drops': dict(location_drops),
               'duplicate_site_trial_rows_removed': duplicate_pairs,
               'site_trial_rows_kept': len(rows), 'named_site_groups': len(variants),
               'site_groups_by_country': dict(Counter(v[0][2] for v in [sorted(x) for x in variants.values()])),
               'sample_seed': 20261201,
               'random_kept_rows': random.Random(20261201).sample(rows, min(10, len(rows)))}
    assert len(studies) == duplicate_trials + sum(trial_drops.values()) + eligible_trials
    assert locations_examined == len(rows) + sum(location_drops.values()) + duplicate_pairs
    return rows, variants, quality, trial_audit


def rank_trios(rows):
    trial_sites, sponsors, site_trials = defaultdict(lambda: defaultdict(set)), {}, defaultdict(set)
    for r in rows:
        trial_sites[r['nct_id']][r['country']].add(r['site_key'])
        sponsors[r['nct_id']] = r['sponsor_key']
        site_trials[r['site_key']].add(r['nct_id'])
    overlaps = defaultdict(set)
    eligible = set()
    for nct, by_country in trial_sites.items():
        if not all(by_country[c] for c in COUNTRIES):
            continue
        eligible.add(nct)
        for trio in itertools.product(*(sorted(by_country[c]) for c in COUNTRIES)):
            overlaps[trio].add(nct)
    ranking = [{'sites': list(k), 'shared_trials': len(v),
                'shared_sponsors': len({sponsors[n] for n in v}), 'nct_ids': sorted(v)}
               for k, v in overlaps.items()]
    ranking.sort(key=lambda r: (-r['shared_trials'], -r['shared_sponsors'], r['sites']))
    for i, r in enumerate(ranking, 1):
        r['rank'] = i
        # Verify independently from each individual site's complete trial set.
        assert set(r['nct_ids']) == set.intersection(*(site_trials[k] for k in r['sites']))
    return ranking, eligible


def main():
    manifest = json.loads((ROOT / 'data/source-manifest.json').read_text())
    studies = []
    for page in manifest['pages']:
        body = gzip.decompress((ROOT / 'data/raw' / page['file']).read_bytes())
        assert hashlib.sha256(body).hexdigest() == page['sha256_uncompressed']
        studies.extend(json.loads(body)['studies'])
    assert len(studies) == manifest['downloaded_records']
    rows, variants, quality, trial_audit = analyse(studies)
    ranking, eligible = rank_trios(rows)
    assert ranking, 'No three-country overlap: revisit the research question'
    quality['trials_with_recruiting_sites_in_all_three_countries'] = len(eligible)
    quality['three_site_combinations_with_at_least_one_shared_trial'] = len(ranking)
    quality['combinations_tied_on_best_trial_and_sponsor_counts'] = sum(
        (r['shared_trials'], r['shared_sponsors']) == (ranking[0]['shared_trials'], ranking[0]['shared_sponsors']) for r in ranking)
    with (ROOT / 'cleaned-trial-sites.csv').open('w', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    (ROOT / 'data/quality-report.json').write_text(json.dumps(quality, ensure_ascii=False, indent=2) + '\n')
    (ROOT / 'data/trial-exclusions.json').write_text(json.dumps(trial_audit, indent=2) + '\n')
    displayed_sites = {k for r in ranking[:20] for k in r['sites']}
    result = {'country_order': COUNTRIES, 'ranking_rule': 'Shared NCT IDs descending; then distinct normalised lead sponsors descending; then site keys alphabetically.',
              'candidate_count': len(ranking), 'top_combinations': ranking[:20],
              'sites': {k: {'facility': sorted(v)[0][0], 'city': sorted(v)[0][1],
                            'country': sorted(v)[0][2], 'raw_variants': sorted(v)} for k, v in sorted(variants.items()) if k in displayed_sites}}
    (ROOT / 'data/analysis.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({k:v for k,v in quality.items() if k != 'random_kept_rows'}, indent=2))
    print('\nTOP THREE COMBINATIONS')
    print(json.dumps(ranking[:3], ensure_ascii=False, indent=2))
    print('\nTEN RANDOM KEPT ROWS (seed 20261201)')
    for r in quality['random_kept_rows']:
        print(json.dumps(r, ensure_ascii=False))


if __name__ == '__main__':
    main()
