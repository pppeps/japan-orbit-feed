import datetime as dt
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1] / 'scripts'))
from build_catalog import parse_sj

NOW=dt.date(2026,12,4)
DAY='<div id="day"><img src="_img/top_day2701.webp" alt="最強ジャンプ1月号は12/4（金）発売！"></div>'
COVER='<div id="shoei"><img src="_img/top_shoei2701.webp" alt="最強ジャンプ 表紙"></div>'

class TestSaikyoCovers(unittest.TestCase):
    def test_exact_publisher_header_promotes_issue_bound_cover(self):
        rows=parse_sj('<html>'+DAY+COVER+'<p>最強ジャンプ 2027年 1月号</p></html>', NOW)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['key'],'sj:2027:1')
        self.assertEqual(rows[0]['when'],'2026-12-04')
        self.assertEqual(rows[0]['coverCandidate'],'https://www.saikyojump.com/_img/top_shoei2701.webp')
        proof=rows[0]['coverProof']
        self.assertEqual(proof['kind'],'publisher-exact-issue')
        self.assertEqual(proof['method'],'saikyo-banner-cover-code-v1')
        self.assertEqual(proof['issueKey'],'sj:2027:1')
        self.assertEqual(proof['when'],'2026-12-04')
        self.assertEqual(proof['image'],rows[0]['coverCandidate'])
        self.assertEqual(proof['source'],'https://www.saikyojump.com/')
    def test_other_month_cover_does_not_match(self):
        rows=parse_sj(DAY+COVER.replace('top_shoei2701','top_shoei2702'),NOW)
        self.assertEqual(len(rows),1);self.assertNotIn('coverCandidate',rows[0]);self.assertNotIn('coverProof',rows[0])
    def test_other_month_banner_does_not_match(self):
        rows=parse_sj(DAY.replace('top_day2701','top_day2702')+COVER,NOW)
        self.assertEqual(len(rows),1);self.assertNotIn('coverCandidate',rows[0])
    def test_banner_only_never_invents_cover(self):
        rows=parse_sj(DAY,NOW)
        self.assertEqual(len(rows),1);self.assertNotIn('coverCandidate',rows[0])
    def test_old_text_format_remains_supported(self):
        rows=parse_sj('<div>最強ジャンプ1月号は12/4（金）発売！</div>',NOW)
        self.assertEqual(rows[0]['key'],'sj:2027:1')
        self.assertNotIn('coverCandidate',rows[0])
    def test_preview_is_not_a_cover(self):
        rows=parse_sj(DAY+'<img src="_img/news_pict_yokoku2701.webp" alt="次号予告">'+COVER.replace('top_shoei2701','top_shoei2702'),NOW)
        self.assertEqual(len(rows),1);self.assertNotIn('coverCandidate',rows[0])
