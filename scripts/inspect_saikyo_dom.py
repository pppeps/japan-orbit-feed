#!/usr/bin/env python3
"""Temporary inspector for publisher cover image semantics (no data persisted)."""
import html
import re
import urllib.request
from html.parser import HTMLParser
from urllib.parse import urljoin

URL='https://www.saikyojump.com/'
class Images(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.items=[]
    def handle_starttag(self,tag,attrs):
        if tag in ('img','source'):
            d=dict(attrs);self.items.append(d)
req=urllib.request.Request(URL,headers={'User-Agent':'JapanOrbitReleaseTracker/1.0','Accept':'text/html'})
with urllib.request.urlopen(req,timeout=22) as r:
    page=r.read(1400000).decode('utf-8','replace')
parser=Images();parser.feed(page)
print('IMG COUNT',len(parser.items),'SOURCE LENGTH',len(page))
for n,a in enumerate(parser.items):
    alt=a.get('alt','')
    src=a.get('src') or a.get('data-src') or a.get('srcset') or a.get('data-original') or ''
    if ('表紙' in alt or 'cover' in alt.lower() or any(v in (src or '').lower() for v in ['cover','hyoushi','hyou','magazine','top_pict','main']) or n<25):
        print('IMAGE',n,'ALT',repr(alt[:140]),'SRC',repr(src[:500]),'OTHER',repr({k:v[:140] for k,v in a.items() if k not in ('alt','src','srcset','data-src')}))
for token in ['最強ジャンプ 表紙','12/4','1月号','2027年']:
    idx=page.find(token)
    print('TEXT',token,idx,repr(page[max(0,idx-260):idx+280] if idx>=0 else ''))

# Inspect the official issue cover resource header for image dimensions.
src='https://www.saikyojump.com/_img/top_shoei2701.webp'
try:
    with urllib.request.urlopen(urllib.request.Request(src,headers={'User-Agent':'Mozilla/5.0'}),timeout=15) as result:
        raw=result.read(128)
        print('COVER HTTP',result.status,'MIME',result.headers.get('Content-Type'), 'CONTENT-LENGTH',result.headers.get('Content-Length'),'BYTES',raw[:30].hex())
        if raw[:4]==b'RIFF' and raw[8:12]==b'WEBP':
            fmt=raw[12:16]
            if fmt==b'VP8X': w=int.from_bytes(raw[24:27],'little')+1;h=int.from_bytes(raw[27:30],'little')+1
            elif fmt==b'VP8 ':
                k=raw.find(b'\x9d\x01\x2a');w=int.from_bytes(raw[k+3:k+5],'little')&16383;h=int.from_bytes(raw[k+5:k+7],'little')&16383
            elif fmt==b'VP8L':
                n=int.from_bytes(raw[21:25],'little');w=(n&16383)+1;h=((n>>14)&16383)+1
            else:w=h=0
            print('COVER WEBP',fmt,w,h)
except Exception as error:
    print('COVER FETCH ERROR',repr(error))
