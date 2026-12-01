# Shared cancer trials across three European markets

Prepared independently for **Health Force** by **Rounak Das**, 1 December 2026.

**Live brief:** https://rounakdas07.github.io/trial-overlap/

The question: which combination of one named trial site in Spain, one in Germany and one in France shares the most currently recruiting, industry-sponsored phase II/III cancer studies?

## Finding

2,609 registry records were screened. 336 trials and 5,323 site–trial records survive the filters; 142 trials have an eligible site in each of the three countries. All 174,263 combinations with at least one shared trial were evaluated.

Four combinations share the highest overlap: **six trials, three lead sponsors**. Each uses **LungenClinic Grosshansdorf**, either **Hospital Universitari Vall d’Hebron** or **Hospital Universitario 12 de Octubre**, and either **Institut Curie** or **CHU de Toulouse – Hopital Larrey**. They share the same six protocols. The page presents the first combination in fixed alphabetical order; this is not evidence that it is a better partner than the other three.

This is a concrete starting point for investigating common trial-office workflows in Health Force’s expansion countries. It is not a ranking of hospital quality, workload, recruitment performance, purchasing intent or readiness to adopt Health Force.

## Reproduce

Python 3.10+ standard library only. No API key is required.

```bash
python scripts/fetch_trials.py
python scripts/analyse.py > data/quality-report.txt
python scripts/build_page.py
python -m unittest discover -s tests -v
```

The fetch downloads all pages and writes a manifest containing public request URLs, retrieval time, record counts and response hashes. Raw responses are cached locally in `data/raw/` and excluded from git: they include unnecessary registry contact fields. The public cleaned CSV contains no personal contact fields. The analysis verifies each raw page against its manifest before use.

The published brief is a **fixed 1 December 2026 snapshot**. A later live fetch is a new dataset, not a reconstruction of this snapshot. To create a new dated edition, change the as-of date and update window, review the research question and refresh the snapshot-specific prose and tests. With the saved raw responses, the analysis is deterministic. Without them, the retained snapshot can still be independently checked and reranked from `cleaned-trial-sites.csv`.

```bash
python - <<'PY'
import csv, sys
sys.path.insert(0, 'scripts')
from analyse import rank_trios
rows = list(csv.DictReader(open('cleaned-trial-sites.csv')))
ranking, eligible_trials = rank_trios(rows)
print(len(ranking), len(eligible_trials), ranking[:4])
PY
```

## Method

- Query ClinicalTrials.gov API v2: condition `Cancer`; location `Spain OR Germany OR France`; overall recruitment status `RECRUITING`.
- Keep interventional treatment studies with a phase II or III component, a named industry lead sponsor, at least one drug/biological intervention and a matching cancer-related term in the condition fields.
- Require last update posted between 1 December 2025 and 1 December 2026 inclusive. Partial or invalid dates fail the filter.
- Keep only named sites in the three countries whose own status is explicitly `RECRUITING`. Missing status is never imputed from overall status. Remove generic/coded facilities, incomplete locations, conflicting same-site statuses and duplicate site–trial pairs.
- Keys are country + city + facility after case-folding, accent/punctuation removal and whitespace normalisation. There are no manual aliases or fit labels. Sponsor keys use the same mechanical normalisation; subsidiaries are not merged.
- Enumerate every three-country site combination with a common NCT ID. Rank by shared trial count, then distinct lead-sponsor count on those shared trials, both descending. Use site keys alphabetically only for deterministic tie display.
- Check every combination against the intersection of the three sites’ full retained trial sets. Ten retained rows are sampled with seed `20261201` for manual inspection.

The exact condition and generic-name expressions, first-failing exclusion order and assertions are in `scripts/analyse.py`. The page includes all filtering counts and the ten-row sample. `data/trial-exclusions.json` records the trial-level disposition of every downloaded study; `data/analysis.json` contains the top 20 combinations and raw spelling variants of their site groups.

## Limits

ClinicalTrials.gov does not contain every European trial. Cancer search expansion and the explicit condition expression can miss studies. Site aliases and departmental names are deliberately not hand-merged, so **2,387 site-name groups does not mean 2,387 hospitals**, and overlap can be understated. Generic-site exclusions can remove otherwise relevant trial participation. A current overall record update does not separately verify every site’s recruitment status. Shared registered studies need not have identical protocol versions, contracts, report formats or hospital systems locally. No clinical or operational outcome, financial saving, partnership availability or permission to access hospital data is inferred.

## Files and publishing

- `index.html`: complete, static, source-linked brief; no JavaScript, runtime fetches, external fonts or browser storage.
- `cleaned-trial-sites.csv`: the single downloadable data file; all retained records, raw site names, normalised keys and source links.
- `data/`: reproducibility and quality audit outputs.
- `scripts/`: retrieval, filtering/ranking and page generation.
- `tests/`: checks for unsupported recruitment inference, duplicates, conflicts, country coverage, ties and published evidence.

GitHub Pages serves `main` at the repository root. `.nojekyll` keeps the output static. This repository belongs to this brief alone.

## Why this work

Health Force’s [seed announcement](https://stepventure.eu/article/health-force-raises-eur4-2m-to-scale-ai-agents-for-hospital-operations-across-europe/) connects the three expansion markets to new hospital workflows. Its [clinical-trial early-access page](https://www.healthforce.ai/solutions/clinical-trials) describes co-development with trial offices. A generic hospital list would duplicate existing feasibility products. This brief instead calculates the specific cross-country overlap and provides the protocols to use in first discussions; see `RESEARCH_DECISION.md`.

No affiliation with Health Force, the named hospitals or trial sponsors is implied. No outreach is sent by this repository.
