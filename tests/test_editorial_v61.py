import datetime as dt
import json
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1] / 'scripts'))
from build_catalog import parse_vj,parse_giga,parse_op,parse_jojo,candidate_cover,main
NOW=dt.date(2026,12,4)
class TestV61Sources(unittest.TestCase):
 def test_vjump_full_year_with_bonus(self):
  html='''<h1>最新号情報</h1><p>2026年11月20日（金）発売のVジャンプ1月特大号!!</p><p>付録カードは「ケフラ」！</p>'''
  rows=parse_vj(html,NOW);self.assertEqual(len(rows),1);r=rows[0];self.assertEqual(r['when'],'2026-11-20');self.assertEqual(r['issueJP'],'2027年1月号');self.assertEqual(r['key'],'vj:2027:1');self.assertEqual(r['bonusHighlights'],['ケフラ'])
 def test_vjump_next_issue_no_year(self):
  rows=parse_vj('Vジャンプ2月特大号（12月21日発売）',NOW)
  self.assertEqual(len(rows),1);self.assertEqual(rows[0]['when'],'2026-12-21');self.assertEqual(rows[0]['issueJP'],'2027年2月号')
 def test_vjump_filters_other_products(self):
  self.assertFalse(parse_vj('2027年1月23日発売のカードゲーム基本パック',NOW))
  self.assertFalse(parse_vj('Vジャンプ9月特大号（7月21日発売）',NOW))
  self.assertFalse(parse_vj('Vジャンプ14月特大号（12月21日発売）',NOW))
 def test_giga_season_and_bonus(self):
  html='<div>ジャンプGIGA 2026 AUTUMN 2026/10/30(金)発売</div><h2>超豪華付録が盛りだくさん！</h2>『ハイキュー!!』特製缶バッジ(全4種) 『魔男のイチ』ポスター ※電子版では付録なし'
  rows=parse_giga(html,NOW);self.assertEqual(len(rows),1);r=rows[0];self.assertEqual(r['key'],'giga:2026:3');self.assertEqual(r['issue'],'2026 AUTUMN');self.assertEqual(r['when'],'2026-10-30');self.assertTrue(r['bonusHighlights'])
 def test_op_pinned_edition(self):
  html='<h1>ONE PIECE magazine 特集 ヒロインズ 021 カード付き同梱版</h1><p>紙版 2026年12月11日発売</p><p>同梱版はONE PIECE カードゲームのカード付き</p><p>※発売日は2026年9月4日から延期</p>'
  rows=parse_op(html,NOW);self.assertEqual(len(rows),1);self.assertEqual(rows[0]['when'],'2026-12-11');self.assertEqual(rows[0]['key'],'op:2026:21');self.assertTrue(rows[0]['bonusHighlights'])
 def test_cover_candidates_are_official_and_not_auto_verified(self):
  source='https://www.shonenjump.com/j/weeklyshonenjump/'
  html='<img alt="表紙" src="/assets/2026-53.jpg"><img alt="次号の表紙" src="/assets/future.jpg">'
  self.assertEqual(candidate_cover(html,source),'https://www.shonenjump.com/assets/2026-53.jpg')
  self.assertEqual(candidate_cover('<img alt="表紙" src="https://evil.example/cover.png">',source),'')
  self.assertEqual(candidate_cover('<img alt="表紙" src="/assets/logo.svg">',source),'')
 def test_date_change_is_event_not_duplicate(self):
  with tempfile.TemporaryDirectory() as root:
   p=Path(root); f=p/'fixtures';f.mkdir();(f/'op.html').write_text('ONE PIECE magazine 特集 ヒロインズ 021 カード付き同梱版 紙版 2026年12月11日発売')
   args=['--fixture-dir',str(f),'--now','2026-12-04','--output',str(p/'catalog.json'),'--report',str(p/'report.json')]
   old={'schema':'japan-orbit-feed-v1','generated_at':'2026-12-01T10:00:00Z','sources':{},'releases':[{'key':'op:2026:21','rule':'op','issue':'Vol. 21','issueJP':'ONE PIECE magazine Vol.21','when':'2026-09-04','source':'https://www.shueisha.co.jp/books/items/contents.html?isbn=978-4-08-102441-4','confirmed':True,'issueConfirmed':True}], 'events':[]}
   (p/'catalog.json').write_text(json.dumps(old))
   self.assertEqual(main(args),0)
   output=json.loads((p/'catalog.json').read_text())
   op=[r for r in output['releases'] if r['rule']=='op']
   self.assertEqual(len(op),1)
   self.assertEqual(op[0]['when'],'2026-12-11')
   self.assertEqual(len([e for e in output['events'] if e['type']=='date']),1)
 def test_jojo_does_not_invent_new_issue(self):
  html='<h1>JOJO magazine 2026 SPRING</h1><div>紙版 2026年3月23日発売</div><p>付録は特製ステッカー2枚組</p>'
  self.assertEqual(parse_jojo(html,NOW),[])
 def test_e2e_new_events_and_idempotence(self):
  with tempfile.TemporaryDirectory() as root:
   p=Path(root); f=p/'fixtures';f.mkdir();(f/'wsj.html').write_text('<p>2027年 1号 12/7(月)発売</p>');(f/'giga.html').write_text('ジャンプGIGA 2026 AUTUMN 2026/10/30(金)発売');(f/'op.html').write_text('ONE PIECE magazine 特集 ヒロインズ 021 カード付き同梱版 紙版 2026年12月11日発売');(f/'vj.html').write_text('<p>2026年11月20日（金）発売のVジャンプ1月特大号!!</p>')
   args=['--fixture-dir',str(f),'--now','2026-12-04','--output',str(p/'catalog.json'),'--report',str(p/'report.json')]
   self.assertEqual(main(args),0);x=json.loads((p/'catalog.json').read_text());self.assertGreaterEqual(len(x['releases']),4); self.assertTrue(x['events']);self.assertIn('op',x['sources']);self.assertEqual(x['sources']['jojo']['result'],'known-page-only')
   ids={z['id'] for z in x['events']};self.assertEqual(main(args),0);y=json.loads((p/'catalog.json').read_text());self.assertEqual(len(y['events']),len(ids));self.assertEqual(json.loads((p/'report.json').read_text())['added'],[])
if __name__=='__main__':unittest.main()
