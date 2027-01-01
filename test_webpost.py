"""Browser posting against local copies of the page structure. No real site or account is used."""
import http.server,tempfile,threading,time
from pathlib import Path
from unittest.mock import patch
import webpost

YT='''<input type=file hidden onchange="start()"><div id=form hidden>
<div id=title-textarea><div id=textbox contenteditable=true>ten-file</div></div><div id=description-textarea><div id=textbox contenteditable=true></div></div>
<div name=VIDEO_MADE_FOR_KIDS_MFK onclick="kids=1">K</div><div name=VIDEO_MADE_FOR_KIDS_NOT_MFK onclick="kids=0">N</div>
<button id=toggle-button onclick="more.hidden=false">More</button><div id=more hidden><div name=VIDEO_HAS_ALTERED_CONTENT_YES onclick="ai=1">AI</div></div></div>
<div id=vis hidden><div name=PRIVATE onclick="p='private'">P</div><div name=PUBLIC onclick="p='public'">C</div></div>
<button id=next-button onclick="if(++n==3)vis.hidden=false">Next</button>
<ytcp-video-upload-progress uploading>..</ytcp-video-upload-progress>
<button id=done-button onclick="post()">Done</button><ytcp-video-share-dialog hidden>Shared</ytcp-video-share-dialog>
<script>let n=0,kids,ai,p,up=true
function start(){form.hidden=false;setTimeout(()=>{up=false;document.querySelector('ytcp-video-upload-progress').removeAttribute('uploading')},1500)}
async function post(){const t=document.querySelectorAll('#textbox');await fetch('/post',{method:'POST',body:JSON.stringify({title:t[0].innerText,desc:t[1].innerText,kids,ai,p,up,file:document.querySelector('input').files[0].name})});document.querySelector('ytcp-video-share-dialog').hidden=false}</script>'''
TT='''<input type=file hidden onchange="e.hidden=false;setTimeout(()=>b.removeAttribute('data-disabled'),1200)"><div id=e hidden contenteditable=true>ten-file</div>
<button id=b data-e2e=post_video_button data-disabled=true onclick="post()">Post</button>
<script>async function post(){await fetch('/post',{method:'POST',body:JSON.stringify({text:e.innerText})});location='/tiktokstudio/content'}</script>'''
FB='''<input type=file hidden onchange="a.hidden=false"><div id=a hidden role=button aria-label="Tiếp" onclick="a.hidden=true;c.hidden=false">Tiếp</div>
<div id=c hidden><div id=e role=textbox contenteditable=true></div><div role=button aria-label="Đăng" onclick="post()">Đăng</div></div>
<script>async function post(){await fetch('/post',{method:'POST',body:JSON.stringify({text:e.innerText})});location='/facebook.com/me'}</script>'''
posts=[];pages={'/yt':YT,'/tt':TT,'/reels/create':FB}
class Site(http.server.BaseHTTPRequestHandler):
    def log_message(self,*a):pass
    def reply(self,body,cookie=''):
        self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8')
        if cookie:self.send_header('Set-Cookie',cookie+'=1; Max-Age=86400; Path=/')
        self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
    def do_GET(self):
        self.reply(('<!doctype html><meta charset=utf-8>'+pages.get(self.path,'ok')).encode(),self.path[7:] if self.path.startswith('/login/') else '')
    def do_POST(self):
        import json
        posts.append(json.loads(self.rfile.read(int(self.headers['Content-Length']))));self.reply(b'ok')

def main():
    server=http.server.ThreadingHTTPServer(('127.0.0.1',0),Site)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    base=f'http://127.0.0.1:{server.server_port}'
    sites={k:dict(v,login=f'{base}/login/{v["cookies"][0]}',home=base+'/',upload=base+path) for (k,v),path in zip(webpost.SITES.items(),('/yt','/tt','/reels/create'))}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp,patch.object(webpost,'SITES',sites),patch.object(webpost,'REVIEW',3):
        web=webpost.Web(tmp);web.headless=True
        video=Path(tmp)/'v.mp4';video.write_bytes(b'x'*5000)
        job=dict(path=str(video),title='Tiêu đề thử',desc='Dòng một\n#PhimNgan',privacy='private',kids=False,synthetic=True,account='yt')
        hints=[]
        def fails(text,**k):
            try:web.publish({**job,**k},hints.append,True)
            except ValueError as exc:assert text in str(exc),exc
            else:raise AssertionError('posted')
        fails('Chưa đăng nhập')
        # The person signs in in a plain browser window. Closing it is what ends the step.
        for site in sites:
            threading.Timer(4,web.finish_sign_in).start()
            assert web.sign_in(site,['--window-position=-2600,-2600']),site
        print('Sign-in OK',flush=True)
        # Without the automatic button nothing is posted
        assert not posts
        try:web.publish(job,hints.append,False)
        except ValueError as exc:assert 'Chưa xác nhận' in str(exc)
        assert not posts and any('Chờ bạn kiểm tra' in h for h in hints)
        assert 'Đã đăng' in web.publish(job,hints.append,True)
        assert posts.pop()==dict(title='Tiêu đề thử',desc='Dòng một\n#PhimNgan',kids=0,ai=1,p='private',up=False,file='v.mp4'),posts
        for site in ('tt','fb'):
            assert 'Đã gửi' in web.publish({**job,'account':site},hints.append,True)
            assert posts.pop()['text'].split()==['Tiêu','đề','thử','Dòng','một','#PhimNgan'] and not posts
        print('Posting OK',flush=True)
        # A changed page never counts as posted, even when it moved somewhere else
        with patch.dict(webpost.STEPS,fb=lambda page,job,tell:(page.goto(base+'/facebook.com/home'),page.locator('#none').click(timeout=300))):
            fails('Chưa xác nhận',account='fb')
        assert not posts and 'cần xác minh' in hints[-1]
        web.sign_out('tt')
    server.shutdown()
    print('Browser posting OK')
main()
