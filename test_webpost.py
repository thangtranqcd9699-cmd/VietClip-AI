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
TT='''<input type=file hidden onchange="e.hidden=false;setTimeout(()=>b.removeAttribute('data-disabled'),1200);setTimeout(()=>o.hidden=false,2500)"><div id=e hidden contenteditable=true>ten-file</div>
<button id=b data-e2e=post_video_button data-disabled=true onclick="post()">Post</button>
<div id=o hidden role=dialog style="position:fixed;inset:0;background:#ccc">Bật kiểm tra nội dung tự động?<button onclick="o.hidden=true">Hủy</button><button onclick="changed=1;o.hidden=true">Bật</button></div>
<script>let changed=0;async function post(){await fetch('/post',{method:'POST',body:JSON.stringify({text:changed?'changed a setting':e.innerText})});location='/tiktokstudio/content'}</script>'''
FB='''<input type=file hidden onchange="a.hidden=false"><div id=a hidden><div id=e role=textbox contenteditable=true></div><div role=button aria-label="Tiếp" onclick="text=e.innerText;a.hidden=true;c.hidden=false">Tiếp</div></div>
<div id=c hidden><div role=button aria-label="Đăng" onclick="post()">Đăng</div></div>
<script>let text='';async function post(){await fetch('/post',{method:'POST',body:JSON.stringify({text})});location='/facebook.com/me'}</script>'''
posts=[];pages={'/yt':YT,'/tt':TT,'/reels/create':FB,'/me':'<title>(3) Xóm Thú Nhỏ | Facebook</title>'}
class Site(http.server.BaseHTTPRequestHandler):
    def log_message(self,*a):pass
    def reply(self,body,cookie=''):
        self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8')
        for c in filter(None,cookie.split(',')):self.send_header('Set-Cookie',c+'; Max-Age=86400; Path=/')
        self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
    def do_GET(self):
        self.reply(('<!doctype html><meta charset=utf-8>'+pages.get(self.path,'ok')).encode(),{'/login/c_user':'c_user=5,i_user=77','/as/88':'i_user=88','/as/77':'i_user=77'}.get(self.path) or (self.path[7:]+'=1' if self.path.startswith('/login/') else ''))
    def do_POST(self):
        import json
        posts.append(json.loads(self.rfile.read(int(self.headers['Content-Length']))));self.reply(b'ok')

def check_browser():
    with tempfile.TemporaryDirectory() as tmp:
        names=dict(chrome='Google/Chrome/Application/chrome.exe',edge='Microsoft/Edge/Application/msedge.exe')
        folders={'ProgramFiles':Path(tmp)/'a','ProgramFiles(x86)':Path(tmp)/'b','LOCALAPPDATA':Path(tmp)/'c'}
        def put(base,name):
            p=folders[base]/names[name];p.parent.mkdir(parents=True);p.write_bytes(b'');return p
        with patch.dict(webpost.os.environ,{k:str(v) for k,v in folders.items()}):
            edge=put('ProgramFiles(x86)','edge');assert webpost.browser()==edge and webpost.Web(tmp).profile.name=='web-profile-edge'
            # Chrome installed for one user only still comes before Edge
            chrome=put('LOCALAPPDATA','chrome');assert webpost.browser()==chrome and webpost.Web(tmp).profile.name=='web-profile-chrome'

def background():
    server=http.server.ThreadingHTTPServer(('127.0.0.1',0),Site)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    base=f'http://127.0.0.1:{server.server_port}'
    sites={k:dict(v,login=f'{base}/login/{v["cookies"][0]}',home=base+'/',me=base+'/me',upload=base+path) for (k,v),path in zip(webpost.SITES.items(),('/yt','/tt','/reels/create'))}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp,patch.object(webpost,'SITES',sites),patch.object(webpost,'REVIEW',3):
        web=webpost.Web(tmp)
        # Chrome may keep running without a window. Signing in must still finish and keep the session.
        import ctypes
        def hide():
            import subprocess
            pid=web.window.pid;user=ctypes.WinDLL('user32')
            proto=ctypes.WINFUNCTYPE(ctypes.c_bool,ctypes.c_void_p,ctypes.c_void_p)
            def each(h,_):
                owner=ctypes.c_ulong();user.GetWindowThreadProcessId(ctypes.c_void_p(h),ctypes.byref(owner))
                if owner.value==pid and user.IsWindowVisible(ctypes.c_void_p(h)):user.ShowWindow(ctypes.c_void_p(h),0)
                return True
            user.EnumWindows(proto(each),None)
        threading.Timer(4,hide).start()
        assert web.sign_in('fb',['--window-position=-2600,-2600'])['id']=='77'
        # A browser left behind by a closed VietClip does not block the next sign-in or post
        left=webpost.subprocess.Popen([str(webpost.browser()),'--user-data-dir='+str(web.profile),'--no-first-run','--window-position=-2600,-2600',base+'/'])
        web.window=left;time.sleep(4)
        try:web.clear_leftover()
        except ValueError as exc:assert 'vẫn đang mở' in str(exc)
        else:raise AssertionError('closed a visible window')
        hide();web.clear_leftover();assert left.poll() is not None
        print('Background browser OK',flush=True)
    server.shutdown()

def posting():
    server=http.server.ThreadingHTTPServer(('127.0.0.1',0),Site)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    base=f'http://127.0.0.1:{server.server_port}'
    sites={k:dict(v,login=f'{base}/login/{v["cookies"][0]}',home=base+'/',me=base+'/me',upload=base+path) for (k,v),path in zip(webpost.SITES.items(),('/yt','/tt','/reels/create'))}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp,patch.object(webpost,'SITES',sites),patch.object(webpost,'REVIEW',3):
        web=webpost.Web(tmp);web.headless=True
        video=Path(tmp)/'v.mp4';video.write_bytes(b'x'*5000)
        job=dict(path=str(video),title='Tiêu đề thử',desc='Dòng một\n#PhimNgan',privacy='private',kids=False,synthetic=True,account='yt')
        hints=[]
        def fails(text,**k):
            try:web.publish({**job,**k},hints.append,True)
            except ValueError as exc:assert text in str(exc),exc
            else:raise AssertionError('posted')
        # Sessions as the sign-in step leaves them
        with web.playwright() as pw:
            ctx=web.context(pw,True);tab=ctx.new_page()
            for v in sites.values():tab.goto(v['login'])
            ctx.close()
        job['who']=dict(id='77',page=True,name='Xóm Thú Nhỏ')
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

def main():
    check_browser()
    print('Browser:',webpost.browser_name(),flush=True)
    server=http.server.ThreadingHTTPServer(('127.0.0.1',0),Site)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    base=f'http://127.0.0.1:{server.server_port}'
    sites={k:dict(v,login=f'{base}/login/{v["cookies"][0]}',home=base+'/',me=base+'/me',upload=base+path) for (k,v),path in zip(webpost.SITES.items(),('/yt','/tt','/reels/create'))}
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
            who=web.sign_in(site,['--window-position=-2600,-2600'])
            assert who==(dict(id='77',page=True,name='Xóm Thú Nhỏ') if site=='fb' else {}),(site,who)
        print('Sign-in OK',flush=True)
        # Without the automatic button nothing is posted
        assert not posts
        try:web.publish(job,hints.append,False)
        except ValueError as exc:assert 'Chưa xác nhận' in str(exc)
        assert not posts and any('Chờ bạn kiểm tra' in h for h in hints)
        assert 'Đã đăng' in web.publish(job,hints.append,True)
        assert posts.pop()==dict(title='Tiêu đề thử',desc='Dòng một\n#PhimNgan',kids=0,ai=1,p='private',up=False,file='v.mp4'),posts
        job['who']=dict(id='77',page=True,name='Xóm Thú Nhỏ')
        # Wrong Page, or no Page remembered: refused before anything is uploaded
        fails('Chưa biết',account='fb',who={})
        def switch(ident):
            with web.playwright() as pw:
                ctx=web.context(pw,True);ctx.new_page().goto(base+'/as/'+ident);ctx.close()
        switch('88');fails('không phải Trang Xóm Thú Nhỏ',account='fb')
        switch('77')
        def moved(page,job,tell):
            button=facebook(page,job,tell);page.context.new_page().goto(base+'/as/88');return button
        facebook=webpost.STEPS['fb']
        with patch.dict(webpost.STEPS,fb=moved):fails('không phải Trang Xóm Thú Nhỏ',account='fb')
        assert not posts
        print('Page lock OK',flush=True)
    server.shutdown()
    print('Browser posting OK')
if __name__=='__main__':main()
