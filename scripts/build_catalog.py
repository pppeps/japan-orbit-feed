#!/usr/bin/env python3
"""Japan Orbit: conservative publisher-only release collector.

Only explicit publication dates from recognized Shueisha pages produce confirmed
records. It never generates dates from cadence, images from guesses, or prices.
Failures retain the last good record and are visibly reported.
"""
from __future__ import annotations

import argparse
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
from urllib.parse import urlparse

SCHEMA = 'japan-orbit-feed-v1'
SOURCES = {
    'wsj': 'https://www.shonenjump.com/j/weeklyshonenjump/',
    'sq': 'https://jumpsq.shueisha.co.jp/sq/yokoku.html',
    'sj': 'https://www.saikyojump.com/',
    'vj': 'https://vjump.shueisha.co.jp/nextinfo/',
}
MONITOR_ONLY = {
    'giga': 'https://www.shonenjump.com/j/jumpgiga/',
    'jojo': 'https://www.shonenjump.com/j/',
    'op': 'https://www.shonenjump.com/j/',
}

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
    else:
        issueJP = f'{issue_year}年{int(issue_num)}月号'
        issue = f'{issue_year} n. {int(issue_num)}'
    return dict(key=issue_key(rule, issue_year, issue_num), rule=rule, issue=issue,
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

def parse_sj(page, now):
    text = plain_text(page)
    # Most reliable banner: 最強ジャンプ1月号は12/4（金）発売！
    rx = r'最強ジャンプ\s*(\d{1,2})月号は\s*(\d{1,2})\s*/\s*(\d{1,2})'
    found = []
    for m in re.finditer(rx, text):
        issue_month, month, day = map(int, m.groups())
        publication = date_for(month, day, now)
        if publication and issue_month == (publication.month % 12) + 1:
            issue_year = publication.year + (1 if issue_month < publication.month else 0)
            found.append(build_record('sj', issue_year, str(issue_month), publication, SOURCES['sj']))
    return dedup(found)

def parse_vj(page, now):
    # No date is currently exposed as structured public text in the nextinfo page.
    # NEVER guess one from a generic monthly publication rule.
    return []

def dedup(rows):
    return list({row['key']: row for row in rows}.values())

PARSERS = {'wsj': parse_wsj, 'sq': parse_sq, 'sj': parse_sj, 'vj': parse_vj}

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

def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument('--output', type=Path, default=Path('docs/catalog.json'))
    p.add_argument('--report', type=Path, default=Path('docs/last-run.json'))
    p.add_argument('--fixture-dir', type=Path, default=None, help='For local/offline integration tests only')
    p.add_argument('--now', type=str, default=None)
    args = p.parse_args(argv)
    now = dt.date.fromisoformat(args.now) if args.now else dt.datetime.now(dt.timezone.utc).date()
    started = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace('+00:00', 'Z')
    previous = load_json(args.output, {})
    previous_records = previous.get('releases', []) if previous.get('schema') == SCHEMA else []
    saved = {r['key']: r for r in previous_records if isinstance(r, dict) and 'key' in r}
    statuses = dict(previous.get('sources', {}))
    audit = {'run_at': started, 'source_results': {}, 'added': [], 'changed': [], 'failed': []}
    worked = 0
    for rule, link in SOURCES.items():
        record = {'url': link, 'checked_at': started, 'result': 'error', 'last_success_at': statuses.get(rule, {}).get('last_success_at')}
        try:
            page = (args.fixture_dir / f'{rule}.html').read_text(encoding='utf-8') if args.fixture_dir else download(link)
            batch = PARSERS[rule](page, now)
            if batch:
                for item in batch:
                    old = saved.get(item['key'])
                    if old is None:
                        audit['added'].append(item['key'])
                    elif any(old.get(k) != item.get(k) for k in ('when','issue','issueJP','source')):
                        audit['changed'].append(item['key'])
                    saved[item['key']] = {**item, 'observed_at': started}
                record.update(result='verified', count=len(batch), last_success_at=started)
                worked += 1
            else:
                record.update(result='no-explicit-release', count=0)
        except Exception as exc:
            record['error'] = str(exc)[:240]
            audit['failed'].append(rule)
        statuses[rule] = record
        audit['source_results'][rule] = record['result']
    for rule, link in MONITOR_ONLY.items():
        statuses[rule] = {'url': link, 'checked_at': None, 'result': 'monitor-only', 'last_success_at': None}
        audit['source_results'][rule] = 'monitor-only'
    # Do not publish a fake refresh if no structured official facts were found.
    # Existing feed remains untouched, including old last-verified times.
    if worked == 0:
        audit['error'] = 'No publisher source provided a parseable explicit release.'
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(audit, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
        print(audit['error'], file=sys.stderr)
        return 2
    # Keep recent and future official entries, never delete on one-site failure.
    horizon = now - dt.timedelta(days=45)
    ahead = now + dt.timedelta(days=130)
    rows = sorted([r for r in saved.values() if r.get('when') and horizon.isoformat() <= r['when'] <= ahead.isoformat()], key=lambda r:(r['when'], r['rule'], r['key']))
    payload = {'schema': SCHEMA, 'generated_at': started, 'publisher': 'Japan Orbit / Shueisha source monitor', 'sources': statuses, 'releases': rows}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(audit, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(f'Feed updated: {len(rows)} publisher releases, {len(audit["added"])} new, {len(audit["changed"])} changed, {len(audit["failed"])} sources failed')
    return 0

if __name__ == '__main__':
    raise SystemExit(main())