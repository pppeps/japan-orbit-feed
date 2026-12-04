import datetime as dt
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1] / 'scripts'))
from build_catalog import parse_wsj, parse_sq, parse_sj, parse_vj, main

NOW=dt.date(2026,12,3)
class TestPublisherDates(unittest.TestCase):
    def test_wsj_next_year_issue(self):
        html='<html><div>次号のジャンプ情報 2027年 1号 12/7(月)発売</div></html>'
        items=parse_wsj(html,NOW)
        self.assertEqual(items[0]['when'],'2026-12-07')
        self.assertEqual(items[0]['issueJP'],'2027年1号')
    def test_wsj_current(self):
        rows=parse_wsj('<p>11/30(月)発売 2026年 53号</p>',NOW)
        self.assertEqual(rows[0]['when'],'2026-11-30')
    def test_sq_month_rollover(self):
        rows=parse_sq('<h1>ジャンプSQ.1月特大号12月4日（金）発売!!</h1>',NOW)
        self.assertEqual(rows[0]['issueJP'],'2027年1月号')
        self.assertEqual(rows[0]['when'],'2026-12-04')
    def test_sj_month_rollover(self):
        rows=parse_sj('<div>最強ジャンプ1月号は12/4（金）発売！</div>',NOW)
        self.assertEqual(rows[0]['when'],'2026-12-04')
    def test_no_date_no_confirmation(self):
        self.assertEqual(parse_vj('<div>Vジャンプ1月特大号 好評発売中</div>',NOW),[])
        self.assertEqual(parse_wsj('<p>次号は来週発売です</p>',NOW),[])
    def test_malformed_date_rejected(self):
        self.assertEqual(parse_sj('<p>最強ジャンプ13月号は12/42発売</p>',NOW),[])
    def test_feed_fail_closed(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            out=root/'catalog.json'
            fixtures=root/'fixtures'; fixtures.mkdir()
            for name in ('wsj','sj','sq','vj'):
                (fixtures/f'{name}.html').write_text('<p>情報準備中</p>',encoding='utf-8')
            self.assertEqual(main(['--fixture-dir',str(fixtures),'--now','2026-12-03','--output',str(out),'--report',str(root/'report.json')]),2)
            self.assertFalse(out.exists())
            (fixtures/'wsj.html').write_text('<div>2027年1号 12/7(月)発売</div>',encoding='utf-8')
            self.assertEqual(main(['--fixture-dir',str(fixtures),'--now','2026-12-03','--output',str(out),'--report',str(root/'report.json')]),0)
            self.assertEqual(len(__import__('json').loads(out.read_text())['releases']),1)

if __name__=='__main__': unittest.main()