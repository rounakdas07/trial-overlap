#!/usr/bin/env python3
"""Render the research brief. The published page requires no JavaScript or API."""
from collections import Counter
import csv
import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def esc(value):
    return html.escape(str(value), quote=True)


def link(url, label):
    return f'<a href="{esc(url)}">{esc(label)}</a>'


def source(nct):
    return link(f'https://clinicaltrials.gov/study/{nct}', nct)


def main():
    rows = list(csv.DictReader((ROOT / 'cleaned-trial-sites.csv').open()))
    analysis = json.loads((ROOT / 'data/analysis.json').read_text())
    q = json.loads((ROOT / 'data/quality-report.json').read_text())
    manifest = json.loads((ROOT / 'data/source-manifest.json').read_text())
    best = analysis['top_combinations'][0]
    by_trial = {r['nct_id']: r for r in rows}
    sites = analysis['sites']
    n = best['shared_trials']
    recommendations = []
    for key in best['sites']:
        s = sites[key]
        site_rows = [r for r in rows if r['site_key'] == key]
        trials = len({r['nct_id'] for r in site_rows})
        sponsors = len({r['sponsor_key'] for r in site_rows})
        country = s['country']
        explanation = {
            'Spain': 'Start a Spanish trial-office discussion using the six shared protocols; this named site has the broadest retained trial portfolio of the three.',
            'Germany': 'Use the six common protocols to scope a focused German comparison; they account for six of this named site’s nine retained trials.',
            'France': 'Add a French trial-office perspective on the same six protocols, with a broader set of sponsors available for follow-on scoping.'
        }[country]
        recommendations.append(f'''<tr><th scope="row"><span class="country">{esc(country)}</span>{esc(s['facility'])}<span class="sub">{esc(s['city'])}</span></th><td data-label="Retained portfolio"><strong>{trials} trials</strong><span class="sub">{sponsors} lead sponsors</span></td><td data-label="First action">{explanation}<span class="sub">Shared record: {source(best['nct_ids'][0])}</span></td></tr>''')
    evidence = []
    for nct in best['nct_ids']:
        r = by_trial[nct]
        evidence.append(f'''<tr><th scope="row">{source(nct)}<span class="sub">{esc(r['title'])}</span></th><td data-label="Sponsor">{esc(r['lead_sponsor'])}</td><td data-label="Phase">{esc(r['phase'])}</td><td data-label="Updated">{esc(r['last_update_posted'])}</td></tr>''')
    ranking = []
    for t in analysis['top_combinations'][:10]:
        counts = f"{t['shared_trials']} trials · {t['shared_sponsors']} sponsors"
        if (t['shared_trials'], t['shared_sponsors']) == (n, best['shared_sponsors']):
            counts += '<span class="sub">Joint highest</span>'
        cells = ''.join(f'<td data-label="{esc(sites[k]["country"])}">{esc(sites[k]["facility"])}<span class="sub">{esc(sites[k]["city"])}</span></td>' for k in t['sites'])
        refs = ', '.join(source(x) for x in t['nct_ids'])
        ranking.append(f'<tr><th scope="row">{t["rank"]:02d}</th>{cells}<td data-label="Overlap">{counts}<span class="sources">{refs}</span></td></tr>')
    reason_labels = {
        'not_interventional': 'Not interventional', 'not_treatment_purpose': 'Not a treatment study',
        'not_phase_2_or_3': 'No phase II or III component',
        'not_named_industry_lead_sponsor': 'No named industry lead sponsor',
        'no_drug_or_biological_intervention': 'No drug or biological intervention',
        'no_explicit_oncology_condition': 'No matching oncology term in condition fields',
        'update_outside_date_window': 'Update outside 1 December 2025–1 December 2026',
        'outside_target_countries': 'Outside Spain, Germany and France',
        'site_not_recruiting': 'Site not recruiting', 'generic_or_coded_facility': 'Generic or coded site name',
        'conflicting_status_for_same_site_trial': 'Conflicting statuses for the same site and trial',
        'missing_site_recruitment_status': 'Missing local recruitment status',
        'missing_facility_or_city': 'Missing institution or city'
    }
    trial_reasons = ''.join(f'<li>{esc(reason_labels.get(k,k))}: <strong>{v:,}</strong></li>' for k,v in q['trial_filter_drops'].items())
    location_reasons = ''.join(f'<li>{esc(reason_labels.get(k,k))}: <strong>{v:,}</strong></li>' for k,v in q['location_filter_drops'].items())
    sample = ''.join(f'''<tr><th scope="row">{source(r['nct_id'])}</th><td data-label="Site">{esc(r['facility'])}<span class="sub">{esc(r['city'])}, {esc(r['country'])}</span></td><td data-label="Sponsor">{esc(r['lead_sponsor'])}</td><td data-label="Updated">{esc(r['last_update_posted'])}</td></tr>''' for r in q['random_kept_rows'])
    api_url = manifest['pages'][0]['url']
    funding_url = 'https://stepventure.eu/article/health-force-raises-eur4-2m-to-scale-ai-agents-for-hospital-operations-across-europe/'
    title = f'{n} recruiting cancer trials shared by sites in Spain, Germany and France'
    output = f'''<!doctype html>
<html lang="en-GB"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)} | Prepared for Health Force</title>
<meta name="description" content="An independent brief by Rounak Das: 2,609 trial records screened, 336 retained trials, and four leading three-country site combinations sharing six recruiting cancer trials.">
<meta property="og:title" content="{esc(title)}"><meta property="og:description" content="Prepared for Health Force by Rounak Das. Source-linked trial evidence, ranked site combinations and a reproducible quality report."><meta property="og:type" content="website">
<meta name="color-scheme" content="light">
<style>
:root{{--ink:#202020;--muted:#5b5b56;--line:#d7d7d0;--accent:#923d28;--paper:#fff}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--paper);color:var(--ink);font-family:Arial,Helvetica,sans-serif;font-size:16px;line-height:1.6}}main{{max-width:1160px;margin:0 auto;padding:52px 40px 70px}}header{{border-top:5px solid var(--ink);border-bottom:1px solid var(--ink);padding:24px 0 28px}}h1{{font-size:36px;line-height:1.18;letter-spacing:-1px;max-width:970px;margin:0 0 18px;font-weight:700}}h2{{font-size:23px;line-height:1.25;letter-spacing:-.3px;margin:0 0 15px}}h3{{font-size:16px;margin:0 0 8px}}p{{margin:0 0 15px}}a{{color:var(--accent);text-decoration-thickness:1px;text-underline-offset:3px}}a:hover{{text-decoration-thickness:2px}}a:focus-visible{{outline:2px solid var(--accent);outline-offset:4px}}.byline{{margin:0;font-size:14px;color:var(--muted)}}.summary{{font-size:18px;line-height:1.7;max-width:970px;margin:27px 0 20px}}.facts{{display:flex;gap:26px;flex-wrap:wrap;border-bottom:1px solid var(--line);padding:0 0 25px;font-size:14px;color:var(--muted)}}.facts strong{{color:var(--ink)}}section{{padding-top:37px;margin-top:2px}}.section-intro{{max-width:900px;color:var(--muted);font-size:15px}}table{{width:100%;border-collapse:collapse;font-size:14px;margin:20px 0 8px;table-layout:fixed}}caption{{text-align:left;font-size:13px;color:var(--muted);margin-bottom:8px}}th,td{{text-align:left;vertical-align:top;padding:16px 13px;border-bottom:1px solid var(--line);overflow-wrap:anywhere}}thead th{{font-size:12px;letter-spacing:.07em;text-transform:uppercase;border-top:1px solid var(--ink);border-bottom:2px solid var(--ink);padding-top:12px;padding-bottom:12px}}tbody th{{font-weight:600}}th:first-child,td:first-child{{padding-left:0}}th:last-child,td:last-child{{padding-right:0}}.country{{display:block;color:var(--accent);font-size:12px;letter-spacing:.08em;text-transform:uppercase;margin-bottom:5px}}.sub{{display:block;color:var(--muted);font-size:13px;font-weight:400;line-height:1.55;margin-top:5px}}.sources{{display:block;font-size:11px;line-height:1.75;margin-top:8px}}.note{{font-size:14px;color:var(--muted);max-width:920px;margin-top:12px}}.action{{border-left:3px solid var(--accent);padding:4px 0 4px 18px;margin-top:22px;max-width:950px}}.action strong{{display:block}}.method{{display:grid;grid-template-columns:170px 1fr;gap:12px 26px;font-size:14px;border-top:1px solid var(--line);padding-top:21px}}.method dt{{font-weight:700}}.method dd{{margin:0 0 13px;max-width:840px}}.quality{{display:grid;grid-template-columns:1fr 1fr;gap:40px;font-size:14px;margin:24px 0}}.quality ul{{margin:8px 0;padding-left:19px}}.quality li{{margin:6px 0}}.quality h3{{border-bottom:1px solid var(--line);padding-bottom:8px}}.author{{border-top:1px solid var(--ink);padding-top:25px;margin-top:40px;font-size:14px;max-width:none}}.author p{{max-width:840px}}.download{{display:inline-block;font-size:14px;font-weight:700;margin-top:6px}}footer{{font-size:12px;color:var(--muted);margin-top:22px}}.recommendations col:nth-child(1){{width:30%}}.recommendations col:nth-child(2){{width:16%}}.recommendations col:nth-child(3){{width:54%}}.evidence col:nth-child(1){{width:55%}}.evidence col:nth-child(2){{width:24%}}.evidence col:nth-child(3){{width:7%}}.evidence col:nth-child(4){{width:14%}}.ranking col:first-child{{width:4%}}.ranking col{{width:24%}}.sample col:nth-child(1){{width:16%}}.sample col:nth-child(2){{width:45%}}.sample col:nth-child(3){{width:25%}}.sample col:nth-child(4){{width:14%}}
@media(max-width:720px){{main{{padding:27px 20px 48px}}h1{{font-size:29px;letter-spacing:-.6px}}.summary{{font-size:17px}}.facts{{gap:9px 20px}}section{{padding-top:28px}}h2{{font-size:21px}}table,tbody,tr,th,td{{display:block;width:100%}}colgroup,thead{{display:none}}tr{{padding:14px 0;border-top:1px solid var(--line)}}td,th{{border:0;padding:5px 0!important}}td[data-label]::before{{content:attr(data-label) ' · ';font-weight:600;color:var(--ink);font-size:12px}}.ranking tbody th{{color:var(--accent)}}.sources{{font-size:12px}}.method{{grid-template-columns:1fr;gap:4px}}.method dd{{margin-bottom:16px}}.quality{{grid-template-columns:1fr;gap:22px}}}}
@media print{{main{{max-width:none;padding:0}}body{{font-size:11px}}h1{{font-size:24px}}section{{break-inside:auto}}tr{{break-inside:avoid}}a{{color:inherit}}.summary{{font-size:13px}}.facts{{font-size:11px}}table{{font-size:10px}}.sub{{font-size:10px}}}}
</style></head><body><main>
<header><h1>{esc(title)}</h1><p class="byline">Prepared for Health Force by Rounak Das · 1 December 2026</p></header>
<p class="summary">Of <strong>{q['trial_rows_pulled']:,} registry records screened</strong>, {q['trials_kept']:,} trials meet the study and local recruitment filters. <strong>Hospital Universitari Vall d’Hebron, LungenClinic Grosshansdorf and Institut Curie</strong> share {n} recruiting cancer trials from {best['shared_sponsors']} lead sponsors, giving Health Force a concrete starting point for comparing trial-office work across its three expansion markets. Begin with these three trial offices and ask whether they would scope activity tracking, sponsor reporting or billing for one shared protocol. Four site combinations tie on the leading counts; the first is shown here by a fixed alphabetical tie-break, with all four listed below.</p>
<div class="facts"><span><strong>{q['trials_with_recruiting_sites_in_all_three_countries']}</strong> trials with eligible sites in all three countries</span><span><strong>{q['site_trial_rows_kept']:,}</strong> retained site–trial records</span><span><strong>1 Dec 2026</strong> data snapshot</span></div>
<section aria-labelledby="first-sites"><h2 id="first-sites">Three trial offices to approach first</h2><p class="section-intro">The question is where to investigate the same study workflows in three markets. These are research leads, not confirmed early-access partners. Portfolio counts refer to the exact normalised site names used in this analysis.</p>
<table class="recommendations"><colgroup><col><col><col></colgroup><thead><tr><th scope="col">Site</th><th scope="col">Retained portfolio</th><th scope="col">Why approach this team</th></tr></thead><tbody>{''.join(recommendations)}</tbody></table>
<p class="action"><strong>A concrete first discussion</strong>Choose one shared trial and ask each trial office which activity logs are re-entered, how sponsor reports are assembled and how completed visits reach an invoice. Compare the answers before deciding whether one agent could be adapted across the sites.</p></section>
<section aria-labelledby="shared-trials"><h2 id="shared-trials">The {n} shared trials</h2><p class="section-intro">Every record below lists all three recommended sites as recruiting. The retained trials concern non-small-cell lung cancer; five are phase III and one is phase II/III. Eli Lilly, Bristol-Myers Squibb and Pfizer each sponsor two.</p>
<table class="evidence"><caption>Titles and lead sponsors as registered; update dates apply to the study record, not a separately verified site status.</caption><colgroup><col><col><col><col></colgroup><thead><tr><th scope="col">Trial and registered title</th><th scope="col">Lead sponsor</th><th scope="col">Phase</th><th scope="col">Updated</th></tr></thead><tbody>{''.join(evidence)}</tbody></table></section>
<section aria-labelledby="alternatives"><h2 id="alternatives">Ranked combinations and alternatives</h2><p class="section-intro">Top 10 of {q['three_site_combinations_with_at_least_one_shared_trial']:,} combinations with at least one shared trial. Each combination contains one site in Spain, one in Germany and one in France. More shared trials ranks first; more distinct lead sponsors breaks ties, then normalised site names determine display order.</p>
<table class="ranking"><colgroup><col><col><col><col><col></colgroup><thead><tr><th scope="col">No.</th><th scope="col">Spain</th><th scope="col">Germany</th><th scope="col">France</th><th scope="col">Shared evidence</th></tr></thead><tbody>{''.join(ranking)}</tbody></table>
<p class="note">Rows 1–4 share the same six protocols and three sponsors. Madrid can replace Barcelona, and Toulouse can replace Paris, without changing this overlap. Existing relationships or access to a trials office should decide between these tied options.</p></section>
<section aria-labelledby="method"><h2 id="method">Method and limits</h2><dl class="method">
<dt>Company question</dt><dd>Health Force’s {link(funding_url, '€4.2m seed announcement')} names Germany, France and Spain as expansion markets and clinical-trial operations as a new workflow. Its {link('https://www.healthforce.ai/solutions/clinical-trials', 'clinical-trial early-access programme')} describes activity tracking, sponsor reports and invoicing built with hospital trial offices. This analysis identifies shared protocols for initial conversations; it does not evaluate the product.</dd>
<dt>Source and date</dt><dd>{link(api_url, 'ClinicalTrials.gov API v2')}, retrieved {esc(manifest['retrieved_at_utc'][:10])}; {q['trial_rows_pulled']:,} records downloaded across {len(manifest['pages'])} pages. Search: condition “Cancer”, location “Spain OR Germany OR France”, overall status “RECRUITING”. {link('https://clinicaltrials.gov/policy/protocol-definitions', 'Registry field definitions')} explain the submitted status and location fields.</dd>
<dt>Study filters</dt><dd>Interventional treatment studies; phase II or III component, including combined phases; named industry lead sponsor; at least one drug or biological intervention; an explicit cancer-related term in the condition fields; last update posted from 1 December 2025 to 1 December 2026 inclusive. Condition matching uses a fixed expression covering cancer, carcinoma, sarcoma, leukaemia/leukemia, lymphoma, myeloma, glioma, melanoma, mesothelioma, neuroblastoma, medulloblastoma, retinoblastoma, malignant terms and solid tumours. No manual study labels are used.</dd>
<dt>Site filters</dt><dd>Country exactly Spain, Germany or France; site status explicitly “RECRUITING”; facility and city present. Generic research-site labels and numeric site codes are excluded by a fixed rule. Missing local status is never inferred from overall recruitment. Conflicting statuses for an otherwise identical site–trial pair are excluded. Duplicate site–trial records count once.</dd>
<dt>Name handling</dt><dd>Site keys combine country, city and facility after case-folding, accent removal, punctuation removal and whitespace normalisation. No hand-written alias mapping or fuzzy merging. The {q['named_site_groups']:,} retained site-name groups are <strong>not a count of unique hospitals</strong>: departmental names, spelling variants and alternate city spellings can split one institution and reduce measured overlap. Raw names and normalised keys are retained in the CSV. Sponsor names receive the same mechanical normalisation, without merging subsidiaries.</dd>
<dt>Ranking</dt><dd>Enumerate every three-country site combination sharing at least one retained NCT ID. Rank by the number of common NCT IDs, descending; then the number of distinct normalised lead sponsors on those common trials, descending; then site keys alphabetically. Each shared trial counts once. Counts are independently checked using the intersection of each site’s complete retained trial set. There are no subjective fit weights.</dd>
<dt>Interpretation</dt><dd>Recruitment is sponsor-reported and may lag; a recent study update does not prove the local status was rechecked. A shared NCT ID identifies the same registered study, not necessarily identical protocol versions, visit schedules, contracts, systems or sponsor-report formats at every site. ClinicalTrials.gov is not a complete European trial census; some relevant trials will be absent or missed by the search and condition rule. Site alias fragmentation and anonymous site records may change the ranking. No inference is made about workload, eligible patient numbers, willingness to partner, purchasing authority, current Health Force relationships or hours saved.</dd>
<dt>Existing resources</dt><dd>The registry and products such as the {link('https://ctis.eu/reports/feasibility-pack', 'CTIS.eu feasibility report')} already support trial and site discovery. This brief’s additional work is the explicit three-country intersection, mechanical exclusions, ranked combinations and source-linked shortlist for Health Force’s early-access question. CTIS.eu is a third-party service, not the official EU registry; its data were not used here.</dd>
</dl></section>
<section aria-labelledby="quality"><h2 id="quality">Data quality report</h2><p class="section-intro">Every dropped record has one first-failing reason at each filtering stage. The counts reconcile to the downloaded records and examined locations.</p>
<div class="quality"><div><h3>Trial records</h3><p><strong>{q['trial_rows_pulled']:,} pulled → {q['trials_passing_study_filters']:,} study-eligible → {q['trials_kept']:,} kept</strong></p><ul>{trial_reasons}<li>No eligible named recruiting site after location filters: <strong>{q['trials_without_an_eligible_site']}</strong></li><li>Duplicate trial records removed: <strong>{q['duplicate_trials_removed']}</strong></li></ul></div>
<div><h3>Location records in eligible studies</h3><p><strong>{q['locations_examined']:,} examined → {q['site_trial_rows_kept']:,} kept</strong></p><ul>{location_reasons}<li>Duplicate site–trial rows removed: <strong>{q['duplicate_site_trial_rows_removed']}</strong></li><li>Missing facility, city or local recruitment status: <strong>0</strong></li></ul></div></div>
<h3>10 random retained rows for a manual check</h3><p class="section-intro">Fixed random seed: 20261201. These rows were sampled after filtering; they were not chosen to support the recommendations. All ten have a recorded local status of “RECRUITING”.</p>
<table class="sample"><colgroup><col><col><col><col></colgroup><thead><tr><th scope="col">Trial</th><th scope="col">Registered site</th><th scope="col">Lead sponsor</th><th scope="col">Updated</th></tr></thead><tbody>{sample}</tbody></table></section>
<section class="author" aria-labelledby="author"><h2 id="author">About the author</h2><p>I’m Rounak Das, a second-year medical student at Nottingham, a published co-author on NHS cancer-data research and AI Research Lead Intern at OncoFlow AI. I built this independent brief to give Health Force a checkable starting point for finding trial-office partners as it expands across Europe.</p>
<a class="download" href="cleaned-trial-sites.csv" download>Download the cleaned CSV · {q['site_trial_rows_kept']:,} site–trial records</a>
<footer>Prepared independently; no affiliation with Health Force or the named hospitals. {link('https://github.com/rounakdas07/trial-overlap', 'Source code and reproducibility notes')}.</footer></section>
</main></body></html>'''
    (ROOT / 'index.html').write_text(output)
    print(f'Built index.html: {len(output.encode()):,} bytes; no runtime scripts or external assets')


if __name__ == '__main__':
    main()
