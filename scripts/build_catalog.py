#!/usr/bin/env python3
"""Japan Orbit: conservative publisher-only release collector.

Only explicit publication dates from recognized Shueisha pages produce confirmed
records. It never generates dates from cadence, images from guesses, or prices.
Failures retain the last good record and are visibly reported.
"""
from __future__ import annotations

import argparse
import hashlib
import datetime as dt
import html
import json
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse, urljoin

SCHEMA = 'japan-orbit-feed-v1'
SOURCES = {
    'wsj': 'https://www.shonenjump.com/j/weeklyshonenjump/',
    'sq': 'https://jumpsq.shueisha.co.jp/sq/yokoku.html',
    'sj': 'https://www.saikyojump.com/',
    'vj': 'https://vjump.shueisha.co.jp/newinfo/',
    'giga': 'https://www.shonenjump.com/j/jumpgiga/',
    # These are known item pages, not discovery feeds for ALL future editions.
    'jojo': 'https://jojo-portal.com/special/14/',
    'op': 'https://one-piece.com/news/81107/index.html',
}
EXTRA_SOURCES = {'vj': ('https://vjump.shueisha.co.jp/nextinfo/',)}
LIMITED_SOURCES = frozenset({'jojo', 'op'})
SEASONS = {'SPRING': 1, 'SUMMER': 2, 'AUTUMN': 3, 'WINTER': 4}
SOURCE_DOMAINS = {'www.shonenjump.com', 'shonenjump.com', 'www.saikyojump.com',
                  'saikyojump.com', 'vjump.shueisha.co.jp', 'jumpsq.shueisha.co.jp',
                  'www.shueisha.co.jp', 'jojo-portal.com', 'one-piece.com'}

class VisibleText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden = 0
    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style', 'svg', 'noscript'):
            self.hidden += 1
    def handle_endtag(self, tag):
        if tag in ('script', 'style', 'svg', 'noscript') and self.hidden:
            self.hidden -= 1
    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)

class CoverCandidateParser(HTMLParser):
    """Offer a LINK to a plausible official cover, never certify the image."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.images=[]
    def handle_starttag(self,tag,attrs):
        if tag != 'img':return
        data=dict(attrs)
        alt=data.get('alt','') or ''
        if '表紙' not in alt or '次号' in alt or '予告' in alt:return
        src=(data.get('data-src') or data.get('src') or '').strip()
        if src:self.images.append(src)

def candidate_cover(page:str, source:str) -> str:
    parser=CoverCandidateParser()
    try:parser.feed(page)
    except (ValueError,TypeError):return ''
    for path in parser.images:
        resolved=urljoin(source,path)
        u=urlparse(resolved)
        if u.scheme!='https' or u.hostname not in SOURCE_DOMAINS:continue
        if not re.search(r'\.(jpg|jpeg|png|webp)(?:$|\?)',resolved,re.I):continue
        if len(resolved)<=350:return resolved
    return ''

def plain_text(page: str) -> str:
    p = VisibleText()
    p.feed(page)
    t = html.unescape(' '.join(p.parts))
    return re.sub(r'\s+', ' ', unicodedata.normalize('NFKC', t)).strip()

def date_for(month: int, day: int, now: dt.date, issue_year: int | None = None):
    """Resolve year near the crawl date; reject distant/implausible announcements."""
    options = []
    for y in range(now.year - 1, now.year + 2):
        if issue_year is not None and y not in (issue_year, issue_year - 1):
            continue
        try:
            d = dt.date(y, month, day)
        except ValueError:
            continue
        dist = (d - now).days
        if -40 <= dist <= 110:
            options.append((abs(dist), 0 if dist >= 0 else 1, d))
    return min(options)[2] if options else None

def issue_key(rule: str, year: int, number: str):
    return f'{rule}:{year}:{number}'

def build_record(rule, issue_year, issue_num, when, source):
    if rule == 'wsj':
        issueJP = f'{issue_year}年{issue_num}号'
        issue = f'{issue_year} n. {issue_num}'
    elif rule in ('vj', 'sj', 'sq'):
        issueJP = f'{issue_year}年{int(issue_num)}月号'
        issue = f'{issue_year} n. {int(issue_num)}'
    elif rule == 'giga':
        season = next((name for name, val in SEASONS.items() if val == int(issue_num)), None)
        if season is None:
            raise ValueError('invalid GIGA season')
        issueJP = f'ジャンプGIGA {issue_year} {season}'
        issue = f'{issue_year} {season}'
    elif rule == 'jojo':
        season = next((name for name, val in SEASONS.items() if val == int(issue_num)), None)
        if season is None:
            raise ValueError('invalid JOJO season')
        issueJP = f'JOJO magazine {issue_year} {season}'
        issue = f'{issue_year} {season}'
    elif rule == 'op':
        issueJP = f'ONE PIECE magazine Vol.{int(issue_num)}'
        issue = f'Vol. {int(issue_num)}'
    else:
        raise ValueError('unrecognized rule')
    return dict(key=issue_key(rule, issue_year, str(issue_num)), rule=rule, issue=issue,
                issueJP=issueJP, when=when.isoformat(), source=source,
                confirmed=True, issueConfirmed=True, evidence='publisher-explicit-date')

def parse_wsj(page, now):
    text = plain_text(page)
    results = {}
    # Upcoming: 2027年 1号 12/7(月)発売; combined issue 4・5号.
    pattern = r'(20\d{2})\s*年\s*(\d{1,2})(?:\s*[・･\-]\s*(\d{1,2}))?\s*(?:合併)?号\s*(\d{1,2})\s*/\s*(\d{1,2})\s*\('
    for m in re.finditer(pattern, text):
        year, left, right, month, day = m.groups()
        issue_number = left + ('-' + right if right else '')
        publication = date_for(int(month), int(day), now, int(year))
        if publication:
            item = build_record('wsj', int(year), issue_number, publication, SOURCES['wsj'])
            results[item['key']] = item
    # Current: 11/30(月)発売 2026年 53号
    pattern2 = r'(\d{1,2})\s*/\s*(\d{1,2})\s*\([^)]{0,6}\)\s*発売\s*(20\d{2})\s*年\s*(\d{1,2})(?:\s*[・･\-]\s*(\d{1,2}))?\s*(?:合併)?号'
    for m in re.finditer(pattern2, text):
        month, day, year, n, other = m.groups()
        number = n + ('-' + other if other else '')
        publication = date_for(int(month), int(day), now, int(year))
        if publication:
            item = build_record('wsj', int(year), number, publication, SOURCES['wsj'])
            results[item['key']] = item
    return list(results.values())

def parse_sq(page, now):
    text = plain_text(page)
    # Next: ジャンプSQ.1月特大号12月4日（金）発売
    rx = r'ジャンプ\s*SQ[.．]?\s*(\d{1,2})月(?:特大号|号)?\s*(\d{1,2})月\s*(\d{1,2})日'
    found = []
    for m in re.finditer(rx, text, flags=re.I):
        issue_month, month, day = map(int, m.groups())
        publication = date_for(month, day, now)
        if publication and issue_month == (publication.month % 12) + 1:
            issue_year = publication.year + (1 if issue_month < publication.month else 0)
            found.append(build_record('sq', issue_year, str(issue_month), publication, SOURCES['sq']))
    return dedup(found)

class SaikyoImageTags(HTMLParser):
    """Keep the image ALTs: they contain issue dates omitted by visible-text extraction."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.images = []
    def handle_starttag(self, tag, attrs):
        if tag == 'img':
            info = dict(attrs)
            self.images.append({'alt': unicodedata.normalize('NFKC', info.get('alt', '') or ''),
                                'src': (info.get('src') or info.get('data-src') or '').strip()})


def parse_sj(page, now):
    text = plain_text(page)
    images = SaikyoImageTags()
    images.feed(page)
    # The current issue banner is an <img alt>, not visible HTML text.
    # Require exact matching publisher YYYY/MM tokens in banner AND cover,
    # never use a next-issue preview or another month's artwork.
    rx = r'最強ジャンプ\s*(\d{1,2})月号は\s*(\d{1,2})\s*/\s*(\d{1,2})'
    found = {}
    mentions = [(m, None) for m in re.finditer(rx, text)]
    mentions += [(m, im) for im in images.images for m in re.finditer(rx, im['alt'])]
    for m, banner in mentions:
        issue_month, month, day = map(int, m.groups())
        publication = date_for(month, day, now)
        if not publication or not 1 <= issue_month <= 12 or issue_month != (publication.month % 12) + 1:
            continue
        issue_year = publication.year + (1 if issue_month < publication.month else 0)
        item = build_record('sj', issue_year, str(issue_month), publication, SOURCES['sj'])
        token = f'{issue_year % 100:02d}{issue_month:02d}'
        aligned = [im for im in images.images
                   if re.search(r'(?:^|/)top_day' + token + r'\.(?:png|webp|jpe?g)$', im['src'], re.I)
                   and re.search(rx, im['alt'])]
        if aligned and any(tuple(map(int, x.groups())) == (issue_month, month, day)
                           for im in aligned for x in re.finditer(rx, im['alt'])):
            covers = [im for im in images.images if im['alt'].replace(' ', '') == '最強ジャンプ表紙'
                      and re.search(r'(?:^|/)top_shoei' + token + r'\.(?:png|webp|jpe?g)$', im['src'], re.I)]
            if covers:
                url = urljoin(SOURCES['sj'], covers[0]['src'])
                loc = urlparse(url)
                if loc.scheme == 'https' and loc.hostname in ('www.saikyojump.com', 'saikyojump.com') and len(url) <= 350:
                    item['coverCandidate'] = url
                    item['coverCandidateEvidence'] = 'publisher-current-issue-asset; matched source banner and exact cover code'
                    # Strict, machine-readable proof: issue/year, dated release banner and cover
                    # share the publisher's same issue-month token. The frontend may grant a
                    # verified badge only after the actual image loads with sufficient pixels.
                    item['coverProof'] = {
                        'kind': 'publisher-exact-issue',
                        'method': 'saikyo-banner-cover-code-v1',
                        'issueKey': item['key'], 'when': item['when'], 'image': url,
                        'source': SOURCES['sj'],
                        'checkedAt': dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace('+00:00', 'Z'),
                    }
        old = found.get(item['key'])
        if not old or (item.get('coverCandidate') and not old.get('coverCandidate')):
            found[item['key']] = item
    return list(found.values())


def _vjump_number(issue_month: int, published: dt.date, source: str) -> dict:
    if not 1 <= issue_month <= 12:
        raise ValueError('invalid V Jump month')
    issue_year = published.year + (1 if issue_month < published.month else 0)
    record = build_record('vj', issue_year, str(issue_month), published, source)
    return record


def _short_physical_bonuses(text: str, max_items=4):
    """Only literal issue extras/card names, never a guess about printed contents."""
    names = []
    for match in re.finditer(r'付録(?:カード|シール|ポスター|ステッカー)?(?:は|に|として|で)?[、:\s]*[「『]([^」』]{2,70})[」』]', text):
        item = match.group(1).strip()
        if item not in names:
            names.append(item)
    return names[:max_items]


def parse_vj(page, now):
    text = plain_text(page)
    results = {}
    # Exact magazine-specific wording: year/month/day PLUS V Jump issue month.
    patterns = [
        r'(20\d{2})年(\d{1,2})月(\d{1,2})日[^。]{0,20}?発売のVジャンプ(\d{1,2})月特大号',
        r'(20\d{2})年(\d{1,2})月(\d{1,2})日[^。]{0,20}?発売[^。]{0,50}?Vジャンプ(\d{1,2})月特大号',
    ]
    for pattern in patterns:
        for m in re.finditer(pattern, text, re.I):
            yr, month, day, issue_month = map(int, m.groups())
            try:
                published = dt.date(yr, month, day)
            except ValueError:
                continue
            if -55 <= (published-now).days <= 110:
                row = _vjump_number(issue_month, published, SOURCES['vj'])
                results[row['key']] = row
    # Where the year is absent, limit inference to a small window around now.
    limited_patterns = [
        r'Vジャンプ(\d{1,2})月特大号[（(](\d{1,2})月(\d{1,2})日発売',
        r'(\d{1,2})月(\d{1,2})日[^。]{0,14}?発売のVジャンプ(\d{1,2})月特大号',
    ]
    for pattern in limited_patterns:
        for m in re.finditer(pattern, text):
            vals = list(map(int, m.groups()))
            if pattern.startswith('Vジャンプ'):
                issue_month, month, day = vals
            else:
                month, day, issue_month = vals
            publication = date_for(month, day, now)
            if publication and (publication-now).days >= -55 and 1 <= issue_month <= 12:
                row=_vjump_number(issue_month, publication, SOURCES['vj'])
                results[row['key']]=row
    if results:
        # Bonus evidence is attached to the issue identified on this exact page,
        # not used as a claim about all issues, and never alters user's notes.
        extras = _short_physical_bonuses(text)
        for row in results.values():
            if extras:
                row['bonusHighlights'] = extras
                row['bonusEvidence'] = SOURCES['vj']
    return list(results.values())


def parse_giga(page, now):
    text = plain_text(page)
    results = {}
    for m in re.finditer(r'(?:ジャンプGIGA\s*)?(20\d{2})\s+(SPRING|SUMMER|AUTUMN|WINTER)\s+(20\d{2})/(\d{1,2})/(\d{1,2})\([^)]{0,6}\)発売', text, re.I):
        issue_year, season, release_year, month, day = m.groups()
        try:
            published = dt.date(int(release_year), int(month), int(day))
        except ValueError:
            continue
        if int(issue_year) != published.year or (published-now).days < -55 or (published-now).days > 110:
            continue
        row=build_record('giga', int(issue_year), str(SEASONS[season.upper()]), published, SOURCES['giga'])
        # Publisher's "超豪華付録" section: collect named extras only, not product prices.
        bonus_section=re.search(r'超豪華付録が盛りだくさん[!！\s]*(.{0,1100}?)(?:※|大注目|カラー掲載|新作読切)',text)
        if bonus_section:
            items=[]
            for b in re.finditer(r'『([^』]{2,55})』\s*([^『』※]{4,80})',bonus_section.group(1)):
                label=(b.group(1)+' — '+b.group(2).strip(' 、。!！')).strip()
                if label not in items:items.append(label[:110])
            if items:
                row['bonusHighlights']=items[:5]
                row['bonusEvidence']=SOURCES['giga']
        results[row['key']]=row
    return list(results.values())


def parse_op(page, now):
    text=plain_text(page)
    if not re.search(r'ONE\s*PIECE\s*magazine[^\d]{0,70}0?21\b',text,re.I):
        return []
    # Prefer the explicitly changed date over the old postponed date.
    m=re.search(r'変更後の発売日[：:\s]*(20\d{2})年(\d{1,2})月(\d{1,2})日',text)
    if not m:m=re.search(r'(20\d{2})年(\d{1,2})月(\d{1,2})日発売',text)
    if not m:return []
    try: published=dt.date(*map(int,m.groups()))
    except ValueError:return []
    if not -55 <= (published-now).days <= 130:return []
    row=build_record('op',published.year,'21',published,SOURCES['op'])
    if 'カード付き同梱版' in text:
        row['edition']='Carta inclusa - edizione abbinata (カード付き同梱版)'
        row['bonusHighlights']=['Carta ONE PIECE Card Game nell’edizione abbinata (non nella versione normale)']
        row['bonusEvidence']=SOURCES['op']
    return [row]


def parse_jojo(page, now):
    text=plain_text(page)
    m=re.search(r'JOJO\s*magazine\s*(20\d{2})\s*(SPRING|SUMMER|AUTUMN|WINTER)',text,re.I)
    if not m:return []
    date_match=re.search(r'(20\d{2})年(\d{1,2})月(\d{1,2})日発売',text)
    if not date_match:date_match=re.search(r'(20\d{2})[./](\d{1,2})[./](\d{1,2})\s*\[',text)
    if not date_match:return []
    try: published=dt.date(*map(int,date_match.groups()))
    except ValueError:return []
    if int(m.group(1))!=published.year or not -55 <= (published-now).days <= 130:return []
    row=build_record('jojo',published.year,str(SEASONS[m.group(2).upper()]),published,SOURCES['jojo'])
    if '付録' in text and 'ステッカー2枚組' in text:
        row['bonusHighlights']=['特製ステッカー2枚組']
        row['bonusEvidence']=SOURCES['jojo']
    return [row]


PARSERS = {'wsj': parse_wsj, 'sq': parse_sq, 'sj': parse_sj, 'vj': parse_vj,
           'giga': parse_giga, 'jojo': parse_jojo, 'op': parse_op}

def dedup(rows):
    return list({row['key']: row for row in rows}.values())


def download(url):
    req = urllib.request.Request(url, headers={
        'User-Agent': 'JapanOrbitReleaseTracker/1.0 (+public editorial metadata; GitHub Actions)',
        'Accept': 'text/html,application/xhtml+xml',
    })
    with urllib.request.urlopen(req, timeout=25) as response:
        if response.status != 200:
            raise RuntimeError(f'HTTP {response.status}')
        raw = response.read(2_500_001)
        if len(raw) > 2_500_000:
            raise RuntimeError('Page exceeds 2.5 MB safety limit')
        return raw.decode('utf-8', errors='replace')

def load_json(path, fallback):
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
        return data if isinstance(data, dict) else fallback
    except (OSError, ValueError):
        return fallback

def change_signature(record):
    return {name: record.get(name) for name in ('when','issue','issueJP','source','bonusHighlights','edition','coverCandidate')}


def make_event(key, kind, timestamp, record, summary):
    identity = key+'|'+kind+'|'+summary
    eid = hashlib.sha256(identity.encode('utf-8')).hexdigest()[:16]
    return dict(id=eid,key=key,rule=record['rule'],type=kind,at=timestamp,
                issue=record['issue'],when=record['when'],source=record['source'],summary=summary[:180])


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument('--output', type=Path, default=Path('catalog.json'))
    p.add_argument('--report', type=Path, default=Path('last-run.json'))
    p.add_argument('--fixture-dir', type=Path, default=None, help='For local/offline integration tests only')
    p.add_argument('--now', type=str, default=None)
    args = p.parse_args(argv)
    now = dt.date.fromisoformat(args.now) if args.now else dt.datetime.now(dt.timezone.utc).date()
    started = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace('+00:00', 'Z')
    previous = load_json(args.output, {})
    old_records = previous.get('releases', []) if previous.get('schema') == SCHEMA else []
    saved = {r['key']: r for r in old_records if isinstance(r, dict) and 'key' in r}
    statuses = dict(previous.get('sources', {}))
    prior_events = previous.get('events', []) if previous.get('schema') == SCHEMA else []
    events = {e['id']:e for e in prior_events if isinstance(e,dict) and isinstance(e.get('id'),str)}
    audit = {'run_at': started, 'source_results': {}, 'added': [], 'changed': [],
             'bonus_updates': [], 'failed': []}
    worked = 0
    for rule, link in SOURCES.items():
        old_status=statuses.get(rule,{})
        rec_status = {'url': link, 'checked_at': started, 'result': 'error',
                      'last_success_at': old_status.get('last_success_at'),
                      'scope': 'edizione nota, non scoperta automatica' if rule in LIMITED_SOURCES else 'pagina editoriale corrente'}
        try:
            if args.fixture_dir:
                path=args.fixture_dir / f'{rule}.html'
                page=path.read_text(encoding='utf-8') if path.exists() else '<p>Fonte non pubblicata</p>'
            else:page=download(link)
            batch=PARSERS[rule](page,now)
            # Record official-image candidates only for the *current* issue.
            # Never change image selection or cover-verification status in the client.
            if rule in ('wsj','giga') and batch:
                current=[r for r in batch if r['when']<=now.isoformat()]
                cover=candidate_cover(page,link)
                if current and cover:
                    latest=max(current,key=lambda r:r['when'])
                    latest['coverCandidate']=cover
                    latest['coverCandidateEvidence']='official-issue-page-image; review required'
            for extra_url in EXTRA_SOURCES.get(rule,()):
                # A failure in a secondary page must not invalidate an official result.
                try:
                    if args.fixture_dir:
                        other=args.fixture_dir / (rule+'_next.html')
                        extra_page=other.read_text(encoding='utf-8') if other.exists() else '<p>Non disponibile</p>'
                    else: extra_page=download(extra_url)
                    extra_rows=PARSERS[rule](extra_page,now)
                    for extra_row in extra_rows:
                        extra_row['source']=extra_url
                        if extra_row.get('bonusHighlights'):extra_row['bonusEvidence']=extra_url
                    # The main current-issue page wins if both list the same issue.
                    batch=dedup(extra_rows+batch)
                except Exception:pass
            if batch:
                worked+=1
                for item in batch:
                    old=saved.get(item['key'])
                    if old is None:
                        audit['added'].append(item['key'])
                        label='Nuova uscita annunciata' if item['when']>=now.isoformat() else 'Numero storico riconosciuto'
                        ev=make_event(item['key'],'new',started,item,f"{label}: {item['issue']} · {item['when']}")
                        events[ev['id']]=ev
                    else:
                        if any(old.get(k)!=item.get(k) for k in ('when','issue','issueJP','source')):
                            audit['changed'].append(item['key'])
                            kind='date' if old.get('when')!=item['when'] else 'details'
                            ev=make_event(item['key'],kind,started,item,f"{item['issue']}: {old.get('when','?')} → {item['when']}" if kind=='date' else f"Aggiornamento numero/fonte: {item['issue']}")
                            events[ev['id']]=ev
                        if old.get('bonusHighlights')!=item.get('bonusHighlights') and item.get('bonusHighlights'):
                            audit['bonus_updates'].append(item['key'])
                            ev=make_event(item['key'],'bonus',started,item,f"Allegati annunciati per {item['issue']} (fonte editore)")
                            events[ev['id']]=ev
                        if old.get('coverCandidate')!=item.get('coverCandidate') and item.get('coverCandidate'):
                            ev=make_event(item['key'],'cover-candidate',started,item,
                                f"Nuova candidata copertina per {item['issue']} · verifica richiesta")
                            events[ev['id']]=ev
                    saved[item['key']]={**old,**item,'observed_at':started} if old else {**item,'observed_at':started}
                rec_status.update(result='verified' if rule not in LIMITED_SOURCES else 'verified-known-edition',
                                  count=len(batch),last_success_at=started)
            else:
                rec_status.update(result='known-page-only' if rule in LIMITED_SOURCES else 'no-explicit-release',count=0)
        except Exception as exc:
            rec_status['error']=str(exc)[:240]
            audit['failed'].append(rule)
        statuses[rule]=rec_status
        audit['source_results'][rule]=rec_status['result']
    if worked == 0:
        audit['error']='No publisher source provided a parseable explicit release.'
        args.report.parent.mkdir(parents=True,exist_ok=True)
        args.report.write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print(audit['error'],file=sys.stderr)
        return 2
    horizon=now-dt.timedelta(days=55)
    ahead=now+dt.timedelta(days=130)
    rows=sorted([r for r in saved.values() if r.get('when') and horizon.isoformat()<=r['when']<=ahead.isoformat()],key=lambda r:(r['when'],r['rule'],r['key']))
    cutoff=(dt.datetime.fromisoformat(started.replace('Z','+00:00'))-dt.timedelta(days=120)).isoformat()
    recent_events=[e for e in events.values() if e.get('at','')>=cutoff.replace('+00:00','Z')]
    recent_events.sort(key=lambda e:(e.get('at',''),e['id']),reverse=True)
    payload={'schema':SCHEMA,'generated_at':started,'publisher':'Japan Orbit / publisher-source monitor',
             'sources':statuses,'releases':rows,'events':recent_events[:80]}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(payload,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    args.report.parent.mkdir(parents=True,exist_ok=True)
    args.report.write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(f'Feed updated: {len(rows)} publisher releases, {len(audit["added"])} new, '
          f'{len(audit["changed"])} changed, {len(audit["bonus_updates"])} bonus changes, '
          f'{len(audit["failed"])} sources failed')
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
