import app,studio,export_queue as q,douyin_profile as dp,bili_source as b
import json,threading,tempfile,yt_dlp
from unittest.mock import patch
from pathlib import Path
from yt_dlp.extractor.bilibili import BilibiliSpaceVideoIE,BiliBiliIE,BiliIntlIE
from yt_dlp.postprocessor.ffmpeg import FFmpegPostProcessor
video=b.BASE+'BV13x41117TL'
part=video+'?p=2'
tv='https://www.bilibili.tv/vi/video/123456'
profile='https://space.bilibili.com/3985676'
assert q.douyin_links(video+'/?foo=1&p=2 '+video+' '+tv)==[part,video,tv]
assert studio.identity(part)!=studio.identity(video)
assert studio.identity(video+'/?p=1')==studio.identity(video)
assert b.links('https://b23.tv/abC1?test=2')==['https://b23.tv/abC1']
assert b.links('https://evilbilibili.com/video/BV13x41117TL')==[]
assert BiliBiliIE.suitable(part) and BiliIntlIE.suitable(tv)
assert BilibiliSpaceVideoIE.suitable(dp.profile(profile))
pages=[]
def fixture(self,url,vid,**kw):
    page=kw['query']['pn']
    pages.append(page)
    return dict(code=0,data=dict(page=dict(ps=30,count=32),list=dict(vlist=[dict(bvid='BV%010d'%i) for i in range(30*(page-1),min(32,30*page))])))
with patch.object(BilibiliSpaceVideoIE,'_download_json',fixture),patch.object(BilibiliSpaceVideoIE,'_sign_wbi',lambda self,q,v:q):
    urls,complete=dp.scan(profile,threading.Event(),print)
    assert complete and len(urls)==32 and pages==[1,2],(len(urls),pages)
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    def extract(y,url):
        assert url==part and y.params['noplaylist']
        assert FFmpegPostProcessor(y).available
        (d/'input.mp4').touch()
        return dict(id='BV13x41117TL',title='标题',description='说明',thumbnail='https://example.com/cover.jpg',ext='mp4')
    with patch.object(yt_dlp.YoutubeDL,'extract_info',extract):
        assert app.source(part,d)==d/'input.mp4'
    assert json.loads((d/'original.json').read_text(encoding='utf8'))==['标题',['https://example.com/cover.jpg'],'https://www.bilibili.com/']
print('Bili OK')
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    app.ff(d,'-f','lavfi','-i','color=black:s=320x180:d=1','-an','v.mp4')
    app.ff(d,'-f','lavfi','-i','sine=frequency=400:duration=1','-vn','a.m4a')
    with ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory=tmp)) as server:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        base=f'http://127.0.0.1:{server.server_port}/'
        def media(self,url):
            return dict(id='BV13x41117TL',title='Demo',formats=[
                dict(url=base+'v.mp4',format_id='v',height=180,vcodec='h264',acodec='none'),
                dict(url=base+'a.m4a',format_id='a',vcodec='none',acodec='aac')])
        try:
            with patch.object(BiliBiliIE,'_real_extract',media):
                merged=app.source(video,d)
                app.ff(d,'-i',str(merged),'-map','0:v:0','-map','0:a:0','-f','null','-')
        finally:server.shutdown()
print('Audio + video OK')
