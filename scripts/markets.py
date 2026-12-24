"""Fetch display-only economic context into site/data/markets.json.

Series:
  brent     Daily Europe Brent spot price, US$/barrel (U.S. EIA, with FRED as backup).
  rial      Daily open-market US dollar rate in Iranian rials, closing value (tgju.org; unofficial market data).
  inflation Annual consumer-price inflation for Iran, % (World Bank, FP.CPI.TOTL.ZG).

These indicators never score claims or change assessments.
Each series is fetched on its own. On failure, the previous rows for that series are kept and the error is recorded.
"""
import csv
import datetime
import io
import json
import pathlib
import re
import subprocess
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / 'site/data/markets.json'
START = '2019-01-01'
FRED_CSV = 'https://fred.stlouisfed.org/graph/fredgraph.csv?id=DCOILBRENTEU'
UA = {'User-Agent': 'Mozilla/5.0 (compatible; IranEvidenceMonitor/1.0; public research)'}
MON = {m: i + 1 for i, m in enumerate(['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'])}

META = {
    'brent': {
        'name': 'Brent crude oil spot price',
        'unit': 'US dollars per barrel',
        'source': 'U.S. EIA, Europe Brent Spot Price FOB (daily)',
        'url': 'https://www.eia.gov/dnav/pet/hist/RBRTED.htm',
    },
    'rial': {
        'name': 'US dollar in Iranian rials, open market',
        'unit': 'rials per US dollar',
        'source': 'tgju.org daily closing rate (unofficial market data, not the official central-bank rate)',
        'url': 'https://www.tgju.org/profile/price_dollar_rl',
    },
    'inflation': {
        'name': 'Iran consumer-price inflation',
        'unit': 'percent per year',
        'source': 'World Bank, Inflation, consumer prices (annual %), FP.CPI.TOTL.ZG',
        'url': 'https://data.worldbank.org/indicator/FP.CPI.TOTL.ZG?locations=IR',
    },
}


def get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode('utf-8', 'replace')


def check_daily(rows, lo, hi):
    assert rows, 'no rows returned'
    dates = [r[0] for r in rows]
    assert dates == sorted(dates) and len(set(dates)) == len(dates), 'dates must be unique and ascending'
    for d, v in rows:
        datetime.date.fromisoformat(d)
        assert lo < v < hi, (d, v)
    return rows


def brent():
    html = get('https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&s=RBRTE&f=D')
    rows = []
    # Each table row is one week: "YYYY Mon-DD to Mon-DD", then five cells for Monday to Friday.
    for m in re.finditer(r"class='B6'>(?:&nbsp;)*(\d{4}) (\w{3})-\s*(\d+) to[^<]*</td>((?:\s*<td class='B3'>[^<]*</td>){5})", html):
        monday = datetime.date(int(m[1]), MON[m[2]], int(m[3]))
        cells = re.findall(r"<td class='B3'>([^<]*)</td>", m[4])
        for i, c in enumerate(cells):
            c = c.strip()
            if c:
                d = (monday + datetime.timedelta(days=i)).isoformat()
                if d >= START:
                    rows.append([d, round(float(c), 2)])
    return check_daily(rows, 5, 500)


def fred_brent():
    # curl is available on both the Mac and the Linux runner. urllib timed out on this CSV.
    result = subprocess.run(
        ['curl', '--disable', '-fsSL', '--max-time', '60', '--retry', '1', FRED_CSV],
        capture_output=True, text=True, timeout=130,
    )
    if result.returncode:
        raise ValueError(result.stderr.strip() or f'curl exited {result.returncode}')
    reader = csv.DictReader(io.StringIO(result.stdout.lstrip('\ufeff')))
    if reader.fieldnames != ['observation_date', 'DCOILBRENTEU']:
        raise ValueError('Unexpected FRED columns')
    rows = []
    for row in reader:
        date, price = row['observation_date'], row['DCOILBRENTEU']
        if date >= START and price not in ('', '.'):
            rows.append([date, round(float(price), 2)])
    return check_daily(rows, 5, 500)


def refresh_brent(previous):
    # Both providers publish the same EIA series. Never replace a complete history with a partial one.
    known = {d for d, _ in previous.get('rows', [])}
    errors = []
    for provider, fetch in [('EIA', brent), ('FRED', fred_brent)]:
        try:
            rows = fetch()
            if known.difference(d for d, _ in rows):
                raise ValueError('Download omits previously published dates')
            if rows[-1][0] > datetime.date.today().isoformat():
                raise ValueError('Future observation')
            series = dict(META['brent'], rows=rows, provider=provider)
            if provider == 'FRED':
                series.update(source='U.S. EIA via FRED, Europe Brent spot price (daily)',
                              url='https://fred.stlouisfed.org/series/DCOILBRENTEU',
                              fallback_reason=errors[0])
            return series
        except Exception as exc:
            errors.append(f'{provider}: {exc}')
    raise ValueError(' / '.join(errors))


def rial():
    data = json.loads(get('https://api.tgju.org/v1/market/indicator/summary-table-data/price_dollar_rl'))
    rows = []
    # Row: [open, low, high, close, change, change %, Gregorian date, Persian date]
    for r in data['data']:
        d = r[6].replace('/', '-')
        if d >= START:
            rows.append([d, int(r[3].replace(',', ''))])
    rows.sort()
    return check_daily(rows, 10_000, 100_000_000)


def inflation():
    data = json.loads(get('https://api.worldbank.org/v2/country/IRN/indicator/FP.CPI.TOTL.ZG?format=json&per_page=100'))
    rows = sorted([int(r['date']), round(r['value'], 1)] for r in data[1] if r['value'] is not None and int(r['date']) >= 2000)
    assert rows, 'no rows returned'
    for y, v in rows:
        assert -50 < v < 1000, (y, v)
    return rows


def main():
    now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
    old = json.loads(OUT.read_text()) if OUT.exists() else {}
    out = {'note': 'Display-only context. Not scored; never changes a level.'}
    for key, fetch in (('brent', refresh_brent), ('rial', rial), ('inflation', inflation)):
        prev = old.get(key, {})
        try:
            s = fetch(prev) if key == 'brent' else dict(META[key], rows=fetch())
            s['retrieved_at'] = now
            s['error'] = None
        except Exception as e:  # keep the last good rows, provider and timestamp together
            s = dict(META[key], rows=[], retrieved_at=None)
            s.update(prev)
            s['error'] = f'{now}: {e}'
        if not s['error'] and s.get('fallback_reason'):
            print(f"{key}: using FRED after {s['fallback_reason']}")
        out[key] = s
        print(f"{key}: {len(s['rows'])} rows; last {s['rows'][-1][0] if s['rows'] else 'none'}; error {s['error']}")
    OUT.write_text(json.dumps(out, separators=(',', ':')) + '\n')


if __name__ == '__main__':
    main()
