#!/usr/bin/env python3
"""Download a complete public ClinicalTrials.gov query with an audit manifest."""
import datetime as dt
import gzip
import hashlib
import json
from pathlib import Path
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / 'data' / 'raw'
BASE = 'https://clinicaltrials.gov/api/v2/studies'
PARAMS = {'query.cond': 'Cancer', 'query.locn': 'Spain OR Germany OR France',
          'filter.overallStatus': 'RECRUITING', 'format': 'json',
          'pageSize': 1000, 'countTotal': 'true'}


def get(url):
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'RounakDas-ResearchBrief/1.0'})
            with urllib.request.urlopen(req, timeout=90) as response:
                return response.read()
        except urllib.error.HTTPError as exc:
            if (exc.code < 500 and exc.code != 429) or attempt == 2:
                raise
        except (TimeoutError, urllib.error.URLError):
            if attempt == 2:
                raise
        time.sleep(2 ** attempt)


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    pages, token, totals, number = [], None, [], 0
    while True:
        number += 1
        params = dict(PARAMS)
        if token:
            params['pageToken'] = token
        url = BASE + '?' + urllib.parse.urlencode(params)
        body = get(url)
        data = json.loads(body)
        name = f'clinicaltrials-{number:03d}.json.gz'
        (RAW / name).write_bytes(gzip.compress(body, mtime=0))
        pages.append({'file': name, 'url': url, 'records': len(data['studies']),
                      'sha256_uncompressed': hashlib.sha256(body).hexdigest()})
        if 'totalCount' in data:
            totals.append(data['totalCount'])
        print(f'Page {number}: {len(data["studies"])} records', flush=True)
        token = data.get('nextPageToken')
        if not token:
            break
    downloaded = sum(p['records'] for p in pages)
    assert len(set(totals)) == 1 and totals[0] == downloaded, 'Incomplete or changing result set; fetch again'
    manifest = {'as_of': '2026-12-01', 'retrieved_at_utc': dt.datetime.now(dt.timezone.utc).isoformat(),
                'source': BASE, 'parameters': PARAMS, 'reported_total': totals[0],
                'downloaded_records': downloaded, 'pages': pages}
    (ROOT / 'data' / 'source-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')


if __name__ == '__main__':
    main()
