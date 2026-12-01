"""Bird flu (HPAI) detections in U.S. flocks by state from USDA APHIS confirmed-detection list. Writes data/bird_flu_flocks.json.
Usage: python pipeline/data_hpai.py"""
import csv, gzip, io, json, statistics, urllib.request
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

URL = 'https://publicdashboards.dl.usda.gov/t/MRP_PUB/views/VS_Avian_HPAIConfirmedDetections2022/ExportToCsv.csv'
H = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
     'Accept': 'text/csv,*/*;q=0.8', 'Accept-Language': 'en-US,en;q=0.9', 'Accept-Encoding': 'gzip, deflate'}
MON = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']
b = urllib.request.urlopen(urllib.request.Request(URL, headers=H), timeout=180).read()
if b[:2] == bytes([31, 139]):
    b = gzip.decompress(b)
recs = []
for r in csv.DictReader(io.StringIO(b.decode('utf-8-sig'))):
    p = r['Production'].strip()
    kind = 'backyard' if p.startswith('WOAH') else 'commercial' if p.startswith(('Commercial', 'Primary')) else 'other'
    birds = int(r['Birds Affected (Table)'].replace(',', '') or 0) if r['Birds Affected (Table)'].replace(',', '').strip().isdigit() else 0
    recs.append(dict(d=datetime.strptime(r['Confirmed Diagnosis'], '%Y-%m-%d').date(), state=r['State'].strip(), kind=kind, birds=birds))
assert len(recs) > 1000, len(recs)
last = max(r['d'] for r in recs)
first = min(r['d'] for r in recs)
yr_ago = last - timedelta(days=365)
d30 = last - timedelta(days=30)
s = defaultdict(lambda: {'total': 0, 'backyard': 0, 'commercial': 0, 'birds': 0, 'by12': 0, 'last': None, 'lastb': None})
for r in recs:
    x = s[r['state']]
    x['total'] += 1; x[r['kind']] = x.get(r['kind'], 0) + 1; x['birds'] += r['birds']
    if r['kind'] == 'backyard':
        x['lastb'] = max(x['lastb'] or r['d'], r['d'])
        if r['d'] > yr_ago:
            x['by12'] += 1
    x['last'] = max(x['last'] or r['d'], r['d'])
back = [r for r in recs if r['kind'] == 'backyard']
comm = [r for r in recs if r['kind'] == 'commercial']
recent = [r for r in recs if r['d'] > d30]
rb = [r for r in recent if r['kind'] == 'backyard']
season = Counter(r['d'].month for r in back)
top_m = [m for m, _ in season.most_common(3)]
mig = sum(v for m, v in season.items() if m in (10, 11, 12, 1, 2, 3, 4))
fmt = lambda d: f'{MON[d.month - 1][:3]} {d.day}, {d.year}'
mil = lambda n: f'{n / 1e6:.1f} million' if n >= 1e6 else f'{n:,}'
rows = sorted(s.items(), key=lambda kv: (-kv[1]['backyard'], -kv[1]['total']))
terr = sorted(k for k in s if k in ('Puerto Rico', 'Guam', 'U.S. Virgin Islands', 'District of Columbia', 'Northern Mariana Islands', 'American Samoa'))
ns = len(s) - len(terr)
where = ('all 50 states' if ns == 50 else f'{ns} states') + (' and ' + ' and '.join(terr) if terr else '')
lst = lambda xs: ', '.join(f'{k} ({v})' for k, v in xs)
rstates = Counter(r['state'] for r in rb).most_common(3)
findings = [
    f"Since {MON[first.month - 1]} {first.year}, USDA has confirmed highly pathogenic avian influenza in {len(recs):,} U.S. flocks in {where}: {len(back):,} backyard flocks and {len(comm):,} commercial farms, with {mil(sum(r['birds'] for r in recs))} birds affected.",
    f"In the 30 days through {fmt(last)}, {len(recent)} flocks were confirmed, {len(rb)} of them backyard flocks" + (f", led by {lst(rstates)}." if rstates else '.'),
    f"Backyard cases follow bird migration: {mig / len(back) * 100:.0f}% of backyard detections were confirmed between October and April, and the busiest months have been {', '.join(MON[m - 1] for m in top_m)}.",
    f"Small flocks are not spared: the median backyard flock with a confirmed case had {statistics.median([r['birds'] for r in back if r['birds']]):.0f} birds.",
    f"Most backyard detections since {first.year}: {lst([(k, v['backyard']) for k, v in rows[:3]])}.",
]
out = {
    'title': f'Bird Flu in Backyard and Commercial Flocks by State, through {fmt(last)}',
    'as_of': f'USDA APHIS confirmed detections through {fmt(last)}, retrieved {date.today().isoformat()}',
    'source': 'USDA APHIS, Confirmations of Highly Pathogenic Avian Influenza in Commercial and Backyard Flocks',
    'source_url': 'https://www.aphis.usda.gov/livestock-poultry-disease/avian/avian-influenza/hpai-detections/commercial-backyard-flocks',
    'findings': findings,
    'bars': {'title': f'Backyard flock detections by month of the year, {first.year} to {last.year}',
             'items': [{'label': MON[m - 1][:3], 'value': season.get(m, 0), 'display': str(season.get(m, 0))} for m in range(1, 13)]},
    'note': ('Each row counts flocks with a confirmed HPAI detection since the outbreak began in February 2022. Backyard flocks are the non-commercial flocks USDA lists as WOAH poultry or WOAH non-poultry; '
             'commercial includes table-egg, broiler, turkey, duck, gamebird and breeder operations. Live bird markets count in the total but not in either column. '
             'Birds affected is the flock size USDA reports, not the number of birds that died of the disease. A farm can be counted more than once if it was infected again.'),
    'search_placeholder': 'Search your state…',
    'columns': [{'key': 'state', 'label': 'State', 'primary': True}, {'key': 'backyard', 'label': 'Backyard flocks'}, {'key': 'by12', 'label': 'Backyard, last 12 months'},
                {'key': 'lastb', 'label': 'Latest backyard case'}, {'key': 'commercial', 'label': 'Commercial flocks'}, {'key': 'total', 'label': 'All flocks'}, {'key': 'birds', 'label': 'Birds affected'}],
    'rows': [{'state': k, 'backyard': f"{v['backyard']:,}", 'by12': f"{v['by12']:,}", 'lastb': fmt(v['lastb']) if v['lastb'] else 'None', 'commercial': f"{v['commercial']:,}",
              'total': f"{v['total']:,}", 'birds': f"{v['birds']:,}"} for k, v in rows],
}
Path('data/bird_flu_flocks.json').write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding='utf-8')
print('\n'.join(findings)); print(len(rows), 'states')
