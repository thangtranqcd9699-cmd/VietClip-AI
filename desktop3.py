"""VietClip 3 desktop UI. All local files are explicitly picked through native dialogs."""
from pathlib import Path
import os,json,secrets,sys,time,threading,subprocess,re,webbrowser,hmac,shutil,math,mimetypes
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from tkinter import filedialog,messagebox
from urllib.parse import urlsplit
import app,channels3,output3,export_queue,planner,personal
ROOT=Path(__file__).resolve().parent
# Shown in the window. Raise it with every installed update: 3.1.1 for fixes, 3.2 for new features.
VERSION='3.2.2'
RELEASED='01/01/2027'
DATA=Path(os.environ.get('LOCALAPPDATA',Path.home()))/'VietClip'
def filespec(t):
    return {'video':'*.mp4 *.mov *.webm *.mkv *.avi *.m4v','music':'*.mp3 *.wav *.m4a *.aac *.ogg *.flac',
            'srt':'*.srt','config':'*.json','image':'*.jpg *.png'}[t]

class Desktop:
    def __init__(self,r,folder=DATA):
        self.r=r
        self.folder=folder
        folder.mkdir(exist_ok=True,parents=True)
        self.channels=channels3.Channels(folder)
        self.assets={}
        self.samples={}
        for name,key in app.voices.items():
            if key in (None,'auto_cast','personal'):continue
            path=(ROOT/'Voices'/(key+'.wav') if key in app.omni_engine.VOICES.values()
                  else app.speaker.sample_path(key))
            if path.is_file():
                self.samples[name]=self.register(path,'music')['id']
        self.token=secrets.token_urlsafe(32)
        self.stock=self.register(app.MUSIC,'music') if app.MUSIC.is_file() else None
        self.prefs_file=folder/'studio3.json'
        try:self.prefs=json.loads(self.prefs_file.read_text('utf8'))
        except (OSError,ValueError):self.prefs={}
        self.song=None
        try:
            if self.prefs.get('song'):self.song=dict(self.register(self.prefs['song'],'music'),name=self.prefs.get('songname') or 'Nhạc nền')
        except ValueError:pass
        self.mine=None
        self.download=None
        self.analysis={}
        self.scene={}
        self.work=threading.Lock()
        self.edit=r.editor3
        self.auto=folder/'ai-auto.txt'
        self.local=r.vietclip_api.dispatch
        self.planner=planner.Planner(folder/'planned.json',self.local,export_queue.check_add)
        r.vietclip_api.dispatch=self.remote

    def register(self,path,kind,origin=None):
        path=Path(path)
        if not path.is_file() or path.suffix.lower() not in [x[1:] for x in filespec(kind).split()]:
            raise ValueError('Tệp không hợp lệ.')
        key=secrets.token_hex(24)
        self.assets[key]=(path,kind,origin)
        result=dict(id=key,name=path.name)
        if kind=='video':
            try:
                meta=next(app.imageio_ffmpeg.read_frames(str(path)))
                result.update(seconds=meta['duration'],width=meta['size'][0],height=meta['size'][1])
            except Exception:raise ValueError('Không đọc được video này.')
            if origin:
                title=path.parent/'caption.txt'
                if title.exists():result['name']=title.read_text('utf8')[:120] or path.name
                cover=app.douyin_profile.kept_cover(path.parent)
                if cover:result['cover']=self.register(cover,'image')['id']
        return result

    def remember(self,d):
        """Keep the export choices, so new links and the next start use them again."""
        kept={k:d[k] for k in ('mode','voice','quality','parts','orient','show','subs','clean','hide','deep','strip','loop',
            'size','pos','volume','gain','dub','theme') if isinstance(d.get(k),(str,int,float,bool))}
        if kept.get('mode') not in ('translate','raw'):kept['mode']='translate'
        if d.get('music') in self.assets:kept.update(song=str(self.assets[d['music']][0]),songname=str(d.get('songname') or '')[:120])
        self.song=dict(id=d['music'],name=kept['songname']) if 'song' in kept else None
        export_queue.studio.write(self.prefs_file,kept)
        self.prefs=kept

    def saved(self):
        """The remembered choices as an export configuration, or None."""
        p=self.prefs
        try:
            song=self.register(p['song'],'music')['id'] if p.get('song') and Path(p['song']).is_file() else None
            return self.options(dict(p,music=song,cues=[],title='',notes=''))
        except (KeyError,ValueError,TypeError):return None

    def select(self,kind):
        w=app.tk.Toplevel(self.r)
        w.withdraw()
        w.attributes('-topmost',True)
        try:return filedialog.askopenfilename(parent=w,title='VietClip • Chọn tệp',filetypes=[('VietClip',filespec(kind))])
        finally:w.destroy()

    def options(self,d):
        q=int(d['quality']);parts=int(d['parts'])
        if q not in (720,1080,2160) or parts not in (1,2,3) or d.get('orient','doc') not in ('doc','ngang','goc'):raise ValueError('Kiểm tra cấu hình xuất.')
        song=None
        if d.get('music'):
            song,kind,_=self.assets[d['music']]
            if kind!='music':raise ValueError('Chọn lại nhạc nền.')
        mode=d['mode']
        cues=d.get('cues',[]) if mode=='srt' else []
        if mode=='srt' and not cues:raise ValueError('Chưa có lời thoại. Bấm Tạo lời thoại Việt hoặc Nhập SRT.')
        if mode not in ('raw','srt','translate'):raise ValueError('Sai chế độ')
        for a,b,t in cues:
            if not 0<=a<b<86400 or not isinstance(t,str):raise ValueError('Sai mốc SRT')
        settings=dict(quality=q,parts=parts,raw=mode=='raw',cues=cues,studio=True,orient=d.get('orient','doc'),notes=str(d.get('notes') or '')[:1500],
            loop=bool(d['loop']),subs=bool(d['subs']),pos=max(5,min(40,int(d['pos']))),
            size=max(7,min(20,round(int(d['size'])*.77))))
        voice=d['voice'] if mode!='raw' else 'Giữ tiếng nhân vật'
        if voice not in app.voices:raise ValueError('Chọn giọng đọc.')
        if voice==personal.LABEL and not personal.PROFILE.exists():raise ValueError('Chưa có giọng của bạn. Mở Kho giọng đọc rồi bấm Tạo giọng của tôi.')
        title=(d['title'].strip()[:140] or None) if d['show'] else ''
        return [[voice,max(0,min(1,int(d['gain'])/100))],[bool(d['clean']),mode=='translate' and bool(d.get('hide',True)),max(0,min(1.5,int(d.get('dub',100))/100)),str(song) if song else None,
            max(0,min(1,int(d['volume'])/100)),bool(d['strip']),not d.get('deep',True),title,settings]]

    def remote(self,action,args):
        """Commands from approved AI clients. Scheduling lives here, the rest in the export queue."""
        if action=='schedule':return self.planner.add(args)
        if action=='cancel':return self.planner.cancel(args.get('id'))
        if action=='schedules':
            data=self.channels.summary()
            return dict(exports=self.planner.summary(),
                posts=[dict(id=j['uid'],title=j['title'],channel=j['dest'],at=planner.show(j['at']),state=j['state']) for j in data['schedule']],
                channels=[dict(target=a['platform']+':'+a['id'],name={'yt':'YouTube','fb':'Facebook Reels'}.get(a['platform'],'Trình duyệt')+' · '+a['name']) for a in data['accounts']])
        if action=='post':
            targets,title,desc=args.get('targets'),args.get('title'),args.get('description') or ''
            if not isinstance(targets,list) or not all(isinstance(t,str) and ':' in t for t in targets):raise ValueError('Chọn kênh từ danh sách lịch.')
            if not isinstance(title,str) or not isinstance(desc,str):raise ValueError('Cần tiêu đề và mô tả dạng chữ.')
            privacy=args.get('privacy') or 'private'
            if privacy!='public' and any(t.startswith('fb:') or t in ('web:fb','web:tt') for t in targets):
                raise ValueError('Facebook và TikTok luôn đăng công khai. Hỏi người dùng rồi chọn privacy là public.')
            count=self.channels.book(self.edit('files',args.get('id')),dict(targets=targets,title=title,desc=desc,
                at=planner.moment(args.get('at')),gap=args.get('gap') or 60,privacy=privacy,kids=args.get('kids') is True,synthetic=True))
            return dict(posts=count)
        if action=='unpost':
            self.channels.cancel(args.get('id'))
            return dict(cancelled=args.get('id'))
        return self.local(action,args)

    def links(self,raw):
        from urllib.parse import urlparse
        items=export_queue.douyin_links(raw)
        if not items or len(items)>100:raise ValueError('Nhập 1–100 link video Douyin hoặc Bilibili.')
        for s in items:
            u=urlparse(s)
            if u.scheme!='https' or not (app.bili_source.links(s) or re.fullmatch(r'https://(?:www\.douyin\.com/video/[0-9]{19}|v\.douyin\.com/[\w-]+/?)',s)):
                raise ValueError('Cần link video. Với trang cá nhân, bấm Quét trang.')
        return items

    def command(self,cmd,d):
        api=self.r.vietclip_api
        if cmd=='state':
            state=self.edit('state')
            state.update(voices=list(app.voices),samples=self.samples,channels=self.channels.summary(),api=bool(api.server),
                auto=self.auto.exists(),tasks=self.planner.summary(),
                mine=personal.PROFILE.exists(),stock=self.stock,performance=self.r.performance['state'](),
                clients=[dict(id=i['name'],state=i['state'],saved=bool(i.get('saved')),publish=bool(i.get('publish'))) for i in api.access.clients.values()],
                download=self.download,prefs=self.prefs,song=self.song)
            if d.get('history'):
                state['history']=api.access.connect().execute('SELECT stamp,client,action,result FROM events ORDER BY id DESC LIMIT 1000').fetchall()
            return state
        if cmd=='prefs':return self.remember(d)
        if cmd=='analyze':
            key=d['source']
            src,kind,origin=self.assets[key]
            if kind!='video':raise ValueError('Chọn video trước.')
            if self.analysis.get('busy'):raise ValueError('Đang tạo lời thoại.')
            if self.scene.get('source')!=key:self.scene=dict(source=key)
            scene=self.scene
            notes=str(d.get('notes') or '')[:1500]
            job=self.analysis=dict(source=key,busy=True,message='Đọc video…')
            def analyze():
                try:
                    def progress(msg):job['message']=str(msg)[:180]
                    title,rows,boxes=app.process(str(src),'Giữ tiếng nhân vật',1,progress,fast=not d.get('deep',True),
                        settings=dict(scene=scene,notes=notes,**({'cached':str(src)} if origin else {})),preview=True)
                    job.update(title=title,cues=rows,boxes=boxes,people=scene.get('people') or {},zh=scene.get('zh') or [])
                except Exception as e:job['error']=str(e)[:240] or 'Không thể tạo lời thoại.'
                finally:job['busy']=False
            threading.Thread(target=analyze,daemon=True).start()
            return
        if cmd=='analysis':
            job=self.analysis
            if job.get('source')!=d['source']:raise ValueError('Đã đổi video.')
            return {k:v for k,v in job.items() if k!='boxes'}
        if cmd=='pick':
            kind=d['kind']
            if kind not in ('video','music','srt'):raise ValueError('Sai loại')
            path=self.select(kind)
            if not path:return None
            if kind=='srt':return output3.subtitles(path)
            return self.register(path,kind)
        if cmd=='load':
            if self.download and self.download.get('busy'):raise ValueError('Đang tải video.')
            link=self.links(d['url'])[0]
            self.download={'busy':True}
            def get():
                try:
                    base=self.folder/'sources'/secrets.token_hex(8)
                    base.mkdir(parents=True)
                    path=app.source(link,base)
                    app.douyin_profile.keep_cover(base)
                    self.download=dict(asset=self.register(path,'video',link))
                except Exception as exc:self.download=dict(error=str(exc)[:230])
            threading.Thread(target=get,daemon=True).start()
            return
        if cmd=='ack':self.download=None;return
        if cmd=='create':
            items=[]
            if d.get('source'):
                src,kind,origin=self.assets[d['source']]
                if kind!='video':raise ValueError('Chọn video trước.')
                cfg=self.options(d)
                settings=cfg[1][-1]
                if d.get('generated') and d['source']==self.analysis.get('source') and settings.get('cues') and d.get('hide',True):
                    settings['preview_boxes']=self.analysis.get('boxes')
                if origin:settings['cached']=str(src)
                settings['name']=d['title'].strip()[:90] or d['name'][:90] or src.stem
                items.append([origin or str(src),cfg,settings['name']])
            else:
                for url in self.links(d['url']):
                    cfg=self.options(d)
                    items.append([url,cfg,'Video '+url.split('/')[-1][:32]])
            return self.edit('add',dict(items=items,now=d.get('now')))
        if cmd=='folder':
            w=app.tk.Toplevel(self.r)
            w.withdraw()
            w.attributes('-topmost',True)
            try:return self.edit('folder',w)
            finally:w.destroy()
        if cmd in ('legacy','pause','cancel','show','start','open','openfolder'):return self.edit(cmd,d.get('value'))
        if cmd in ('rename','remove'):return self.edit(cmd,d)
        if cmd=='performance':return self.r.performance['choose'](d['mode'])
        if cmd=='myvoice':
            if self.edit('state')['running']:raise ValueError('Đang xuất video. Đợi xong rồi tạo giọng.')
            if self.mine and self.mine.winfo_exists():self.mine.lift();return
            self.mine=personal.dialog(self.r,app.ff,lambda saved:None)
            return
        if cmd=='profile':
            self.edit('legacy')
            return self.edit('profile',d['url'])
        if cmd=='thumb':
            path,kind,_=self.assets[d['source']]
            if kind!='video':raise ValueError('Cần video.')
            w=app.tk.Toplevel(self.r)
            w.withdraw()
            w.attributes('-topmost',True)
            dest=filedialog.asksaveasfilename(parent=w,initialfile=path.stem+'-thumbnail.png',defaultextension='.png',filetypes=[('PNG','*.png')])
            w.destroy()
            if not dest:return
            if Path(dest).suffix.lower()!='.png':raise ValueError('Chọn tên tệp PNG.')
            app.ff(ROOT,'-ss',str(max(0,float(d['time']))),'-i',str(path),'-frames:v','1','-update','1',dest)
            if not Path(dest).is_file():raise ValueError('Hãy chọn khung hình trước điểm cuối.')
            return dest
        if cmd=='savecover':
            path,kind,_=self.assets[d['cover']]
            if kind!='image':raise ValueError('Video này không có ảnh bìa gốc.')
            w=app.tk.Toplevel(self.r)
            w.withdraw()
            w.attributes('-topmost',True)
            try:dest=filedialog.asksaveasfilename(parent=w,initialfile='Anh bia goc'+path.suffix,defaultextension=path.suffix,filetypes=[('Ảnh','*'+path.suffix)])
            finally:w.destroy()
            if not dest:return
            shutil.copyfile(path,dest)
            return dest
        if cmd=='ai':
            if d['on']!=bool(api.server):self.r.vietclip_panel.toggle()
            return
        if cmd=='autoai':
            if d['on']:self.auto.write_text('1')
            else:self.auto.unlink(missing_ok=True)
            return
        if cmd=='untask':return self.planner.cancel(d['id'])
        if cmd=='revoke':
            for k,i in api.access.clients.items():
                if i['name']==d['id']:api.access.revoke(k);return
            raise ValueError('Kết nối này không còn hoạt động.')
        if cmd=='webauto':return self.channels.web_auto(d['on'])
        if cmd=='webdone':return self.channels.web.finish_sign_in()
        if cmd in ('weblogin','weblogout'):
            if d['site'] not in channels3.webpost.SITES:raise ValueError('Sai nền tảng')
            return self.channels.web_sign_in(d['site']) if cmd=='weblogin' else self.channels.web_sign_out(d['site'])
        if cmd in ('setup','link','unlink'):
            p=d['platform']
            if p not in ('fb','yt'):raise ValueError('Sai nền tảng')
            if cmd=='setup':
                path=self.select('config')
                if path:self.channels.setup(p,path)
            elif cmd=='link':self.channels.connect(p)
            else:self.channels.unlink(p)
            return
        if cmd=='outputs':return [p.name for p in self.edit('files',d['uid'])]
        if cmd=='schedule':return self.channels.book(self.edit('files',d['uid']),d)
        if cmd=='unschedule':return self.channels.cancel(d['uid'])
        if cmd=='exit':
            self.r.after(300,self.r.vcclose)
            return
        raise ValueError('Không hỗ trợ lệnh.')

    def start(self):
        ui=self
        class HTTP(BaseHTTPRequestHandler):
            def log_message(self,*a):pass
            def valid(self):
                return self.headers.get('Host')==f'127.0.0.1:{self.server.server_port}'
            def senddata(self,body,kind='application/json',code=200):
                self.send_response(code)
                self.send_header('Content-Type',kind)
                self.send_header('Cache-Control','no-store')
                self.send_header('X-Content-Type-Options','nosniff')
                self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; media-src 'self' blob:; frame-ancestors 'none'; object-src 'none'; base-uri 'none'")
                self.send_header('Content-Length',str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            def do_GET(self):
                if not self.valid():return self.send_error(403)
                if self.path in ('/','/desktop3.js','/VietClip.ico'):
                    f=ROOT/(self.path[1:] or 'desktop3.html')
                    body=f.read_bytes()
                    if f.suffix=='.html':body=body.replace(b'{{VERSION}}',VERSION.encode()).replace(b'{{RELEASED}}',RELEASED.encode())
                    return self.senddata(body,mimetypes.guess_type(f.name)[0] or 'application/octet-stream')
                key=self.path.removeprefix('/asset/')
                if key not in ui.assets:return self.send_error(404)
                file,kind,_=ui.assets[key]
                length=file.stat().st_size
                m=re.fullmatch(r'bytes=(\d+)-(\d*)',self.headers.get('Range',''))
                a,b=(int(m[1]),min(length-1,int(m[2] or length-1))) if m else (0,length-1)
                if a>b:return self.send_error(416)
                self.send_response(206 if m else 200)
                self.send_header('Content-Type',{'wav':'audio/wav','m4a':'audio/mp4','mp3':'audio/mpeg'}.get(file.suffix[1:].lower()) or mimetypes.guess_type(file.name)[0] or 'application/octet-stream')
                self.send_header('Cross-Origin-Resource-Policy','same-origin')
                self.send_header('X-Content-Type-Options','nosniff')
                self.send_header('Accept-Ranges','bytes')
                self.send_header('Cache-Control','no-store')
                if m:self.send_header('Content-Range',f'bytes {a}-{b}/{length}')
                self.send_header('Content-Length',str(b-a+1))
                self.end_headers()
                try:
                    with file.open('rb') as f:
                        f.seek(a)
                        while a<=b:
                            block=f.read(min(262144,b-a+1))
                            if not block:break
                            self.wfile.write(block);a+=len(block)
                except (ConnectionError,OSError):pass
            def do_POST(self):
                if not self.valid() or self.headers.get('Origin')!=ui.origin or not hmac.compare_digest(self.headers.get('X-VietClip','').encode(),ui.token.encode()):return self.send_error(403)
                try:
                    length=int(self.headers.get('Content-Length','0'))
                    if self.path=='/music':
                        import tempfile
                        if not 0<length<=512*1024*1024:raise ValueError('Chọn nhạc có dung lượng từ 1 byte đến 512 MB.')
                        folder=ui.folder/'music'
                        folder.mkdir(exist_ok=True)
                        with tempfile.TemporaryDirectory(dir=folder) as td:
                            tmp=Path(td)
                            with (tmp/'input').open('wb') as f:
                                while length:
                                    data=self.rfile.read(min(length,262144))
                                    if not data:raise ValueError('Chưa nhận đủ tệp nhạc.')
                                    f.write(data)
                                    length-=len(data)
                            try:
                                app.ff(tmp,'-protocol_whitelist','file','-format_whitelist','mp3,wav,mov,mp4,m4a,3gp,3g2,mj2,aac,ogg,flac','-i','input','-map','0:a:0','-vn','-ac','2','-c:a','aac','-b:a','192k','-movflags','+faststart','music.m4a')
                            except RuntimeError:raise ValueError('Không đọc được âm thanh. Thử tệp MP3, WAV hoặc M4A.')
                            path=folder/(secrets.token_hex(16)+'.m4a')
                            (tmp/'music.m4a').replace(path)
                        return self.senddata(json.dumps(dict(value=ui.register(path,'music'))).encode())
                    if not 0<length<=8000000:raise ValueError('Dữ liệu quá lớn')
                    data=json.loads(self.rfile.read(length))
                    reply={}
                    done=threading.Event()
                    def handle():
                        try:reply['value']=ui.command(self.path[1:],data)
                        except Exception as exc:reply['error']=str(exc)[:400]
                        finally:done.set()
                    ui.r.after(0,handle)
                    if not done.wait(300):raise ValueError('Hết thời gian chờ.')
                    self.senddata(json.dumps(reply,default=str).encode())
                except Exception as e:self.senddata(json.dumps(dict(error=str(e)[:180])).encode(),code=400)
        self.server=ThreadingHTTPServer(('127.0.0.1',0),HTTP)
        self.origin='http://127.0.0.1:'+str(self.server.server_port)
        threading.Thread(target=self.server.serve_forever,daemon=True).start()
        self.url=self.origin+'/#'+self.token
        def tick():
            try:
                self.channels.tick()
                self.planner.tick()
            finally:self.r.after(8000,tick)
        self.r.after(2000,tick)
        if self.auto.exists() and not self.r.vietclip_api.server:self.r.vietclip_panel.toggle()

    def open(self):
        edge=Path(os.environ.get('ProgramFiles(x86)',''))/'Microsoft/Edge/Application/msedge.exe'
        if edge.exists():
            subprocess.Popen([str(edge),'--app='+self.url,'--window-size=1250,900','--no-first-run'])
        else:webbrowser.open(self.url)

def launch(root):
    ui=root.ui=Desktop(root)
    ui.start()
    root.title(f'VietClip {VERSION} • Công cụ nâng cao và dịch vụ lịch đăng')
    app.ttk.Button(root,text='Mở Studio '+VERSION,command=ui.open).place(x=185,y=28,width=100,height=34)
    root.withdraw()
    root.protocol('WM_DELETE_WINDOW',root.withdraw)
    def wake():
        if sys.platform=='win32' and hasattr(root,'wake_event') and ctypes.windll.kernel32.WaitForSingleObject(root.wake_event,0)==0:ui.open()
        root.after(800,wake)
    if __name__=='__main__':
        root.wake_event=event
        wake()
    root.after(250,ui.open)

if __name__=='__main__':
    import ctypes
    from ctypes import wintypes
    ctypes.windll.kernel32.CreateEventW.restype=wintypes.HANDLE
    ctypes.windll.kernel32.WaitForSingleObject.argtypes=[wintypes.HANDLE,wintypes.DWORD]
    ctypes.windll.kernel32.SetEvent.argtypes=[wintypes.HANDLE]
    event=ctypes.windll.kernel32.CreateEventW(None,False,False,'Local\\VietClip3Wake')
    mutex=ctypes.windll.kernel32.CreateMutexW(None,False,'Local\\VietClip3Studio')
    if ctypes.windll.kernel32.GetLastError()==183:
        ctypes.windll.kernel32.SetEvent(event)
    else:
        sys.modules['desktop3']=sys.modules[__name__]
        app.main(desktop=True)
