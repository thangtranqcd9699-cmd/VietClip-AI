"""Connection and scheduled upload for desktop users' own developer applications."""
import os, sys, time, threading, secrets, base64, hashlib, json, re, webbrowser
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlencode, urlsplit, parse_qs
from pathlib import Path
import requests,webpost
ROOT=Path(__file__).resolve().parent
META='https://graph.facebook.com/v23.0'
TOKEN='https://oauth2.googleapis.com/token'
REDIRECT='http://localhost:48961/callback'
def protect(data,encode):
    import site
    site.addsitedir(str(ROOT/'ai_engine'))
    import win32crypt
    if encode:return win32crypt.CryptProtectData(data,'VietClip',None,None,None,1)
    return win32crypt.CryptUnprotectData(data,None,None,None,1)[1]

def call(method,url,**kw):
    res=requests.request(method,url,timeout=(12,240),allow_redirects=False,**kw)
    if not 200<=res.status_code<300:raise ValueError(f'Nền tảng trả lỗi HTTP {res.status_code}. Kiểm tra quyền, tài khoản và hạn mức.')
    return res

def auth(service,cfg):
    google=service=='yt'
    state=secrets.token_urlsafe(32)
    verifier=secrets.token_urlsafe(48)
    result={}
    class Callback(BaseHTTPRequestHandler):
        def log_message(self,*a):pass
        def do_GET(self):
            parsed=urlsplit(self.path)
            values=parse_qs(parsed.query)
            if parsed.path!='/callback' or values.get('state')!=[state]:
                self.send_error(400);return
            result.update(values)
            self.send_response(200)
            self.send_header('Content-Type','text/plain; charset=utf-8')
            self.send_header('Cache-Control','no-store')
            self.end_headers()
            self.wfile.write('Quay lại VietClip để kiểm tra kết nối. Có thể đóng thẻ này.'.encode())
    with HTTPServer(('127.0.0.1',0 if google else 48961),Callback) as http:
        uri=f'http://127.0.0.1:{http.server_port}/callback' if google else REDIRECT
        args=dict(client_id=cfg['client_id'],redirect_uri=uri,state=state,response_type='code')
        if google:
            base='https://accounts.google.com/o/oauth2/v2/auth'
            args.update(scope='https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly',
                prompt='consent',access_type='offline',code_challenge_method='S256',
                code_challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('='))
        else:
            base='https://www.facebook.com/v23.0/dialog/oauth'
            args.update(scope='pages_show_list,pages_read_engagement,pages_manage_posts')
        webbrowser.open(base+'?'+urlencode(args))
        http.timeout=1
        end=time.monotonic()+180
        while not result and time.monotonic()<end:http.handle_request()
        if 'code' not in result:raise ValueError('Đã hủy hoặc hết thời gian đăng nhập.')
    params=dict(client_id=cfg['client_id'],client_secret=cfg['client_secret'],redirect_uri=uri,code=result['code'][0])
    if google:
        response=call('POST',TOKEN,data=dict(params,grant_type='authorization_code',code_verifier=verifier)).json()
        channels=call('GET','https://www.googleapis.com/youtube/v3/channels',params=dict(part='snippet',mine='true'),
                      headers={'Authorization':'Bearer '+response['access_token']}).json()['items']
        return [dict(id=x['id'],name=x['snippet']['title'],refresh=response['refresh_token']) for x in channels[:1]]
    short=call('POST',META+'/oauth/access_token',data=params).json()['access_token']
    token=call('GET',META+'/oauth/access_token',params=dict(grant_type='fb_exchange_token',
        client_id=cfg['client_id'],client_secret=cfg['client_secret'],fb_exchange_token=short)).json()['access_token']
    pages=call('GET',META+'/me/accounts',headers={'Authorization':'Bearer '+token},
        params=dict(fields='name,id,access_token',limit=100)).json()['data']
    return [dict(id=p['id'],name=p['name'],token=p['access_token']) for p in pages if p.get('access_token')]

def unchanged(job):
    path=Path(job['path'])
    if (path.stat().st_size,path.stat().st_mtime_ns)!=(job['size'],job['modified']):
        raise ValueError('Video đã thay đổi sau khi đặt lịch. Hãy tạo lịch mới.')
    return path

def publish(job,account,cfg):
    path=unchanged(job)
    title,desc=job['title'],job['desc']
    with path.open('rb') as file:
        if job['platform']=='yt':
            token=call('POST',TOKEN,data=dict(client_id=cfg['client_id'],client_secret=cfg['client_secret'],
                grant_type='refresh_token',refresh_token=account['refresh'])).json()['access_token']
            headers={'Authorization':'Bearer '+token,'X-Upload-Content-Type':'video/mp4','X-Upload-Content-Length':str(job['size'])}
            res=call('POST','https://www.googleapis.com/upload/youtube/v3/videos',params=dict(uploadType='resumable',part='snippet,status'),
                headers=headers,json=dict(snippet=dict(title=title,description=desc),
                status=dict(privacyStatus=job['privacy'],selfDeclaredMadeForKids=job['kids'],containsSyntheticMedia=job['synthetic'])))
            uri=res.headers['Location']
            u=urlsplit(uri)
            if u.scheme!='https' or not (u.hostname or '').endswith('.googleapis.com'):raise ValueError('Địa chỉ tải lên không hợp lệ')
            data=call('PUT',uri,data=file,headers={'Content-Type':'video/mp4'}).json()
            return 'YouTube nhận video • '+data['id']+' • '+data.get('status',{}).get('privacyStatus','Đang xử lý')
        headers={'Authorization':'OAuth '+account['token']}
        url=META+'/'+account['id']+'/video_reels'
        init=call('POST',url,headers=headers,data=dict(upload_phase='start')).json()
        upload=init['upload_url']
        if urlsplit(upload).scheme!='https' or urlsplit(upload).hostname!='rupload.facebook.com':raise ValueError('Sai địa chỉ tải Reels')
        res=call('POST',upload,headers={**headers,'offset':'0','file_size':str(job['size']),'Content-Type':'application/octet-stream'},data=file)
        if not res.json().get('success'):raise ValueError('Tải Reels chưa hoàn tất.')
        finished=call('POST',url,headers=headers,data=dict(upload_phase='finish',video_id=init['video_id'],video_state='PUBLISHED',title=title,description=desc))
        if not finished.json().get('success'):raise ValueError('Facebook chưa nhận video.')
        return 'Facebook nhận yêu cầu • '+str(init['video_id'])
class Channels:
    def __init__(self,folder):
        self.file=Path(folder)/'channels3.dat'
        self.web=webpost.Web(folder)
        self.signing=''
        self.hints={}
        self.lock=threading.RLock()
        self.note=''
        self.login=False
        self.busy=False
        self.due=set()
        self.ticked=0
        self.data=json.loads(protect(self.file.read_bytes(),False)) if self.file.exists() else dict(config={},accounts={},jobs=[])
        for j in self.data['jobs']:
            if j['state']=='Đang gửi':j['state']='Bị gián đoạn • Kiểm tra trên kênh'
        if self.file.exists():self.save()

    def save(self):
        tmp=self.file.with_suffix('.tmp')
        tmp.write_bytes(protect(json.dumps(self.data).encode(),True))
        tmp.replace(self.file)

    def summary(self):
        with self.lock:
            linked={a['id'] for a in self.data['accounts'].get('web',[])}
            return dict(note=self.note,login=self.login,signing=self.signing,webauto=bool(self.data.get('webauto')),
                web=[dict(id=k,name=v['name'],linked=k in linked,who=self.who(k)) for k,v in webpost.SITES.items()],configured=list(self.data['config']),
                accounts=[dict(platform=p,id=a['id'],name=a['name']) for p,items in self.data['accounts'].items() for a in items],
                schedule=[dict({k:j[k] for k in ('uid','title','dest','at','state')},hint=self.hints.get(j['uid'],'')) for j in self.data['jobs'][-100:][::-1]])

    def setup(self,p,path):
        obj=json.loads(Path(path).read_text('utf-8-sig'))
        obj=obj.get('installed',{}) if p=='yt' else obj
        cid=obj.get('client_id') or obj.get('app_id')
        secret=obj.get('client_secret') or obj.get('app_secret')
        if not cid or not secret:raise ValueError('Chọn JSON Desktop app của Google hoặc JSON có app_id, app_secret của Meta.')
        with self.lock:
            if self.data['accounts'].get(p) or self.login:raise ValueError('Ngắt liên kết trước khi thay cấu hình.')
            self.data['config'][p]=dict(client_id=str(cid),client_secret=str(secret))
            self.save()
            self.note='Đã lưu cấu hình. Bấm đăng nhập để cấp quyền.'

    def connect(self,p):
        if self.login:raise ValueError('Đang chờ đăng nhập.')
        if p not in self.data['config']:raise ValueError('Chọn cấu hình OAuth trước.')
        self.login=True
        self.note='Đang đợi xác nhận trong trình duyệt…'
        def run():
            try:
                accounts=auth(p,self.data['config'][p])
                if not accounts:raise ValueError('Không tìm thấy kênh hoặc Fanpage được cấp quyền.')
                with self.lock:
                    self.data['accounts'][p]=accounts
                    self.save()
                    self.note='Đã kết nối.'
            except Exception as exc:
                self.note=str(exc) if type(exc) is ValueError else 'Không kết nối được. Kiểm tra OAuth, cổng callback và quyền.'
            finally:self.login=False
        threading.Thread(target=run,daemon=True).start()

    def who(self,site):
        """The Page or profile that posts go to, in words. Empty for sites without Pages."""
        a=next((a for a in self.data['accounts'].get('web',[]) if a['id']==site),None)
        if not a or site!='fb':return ''
        return webpost.label(a['who']) if (a.get('who') or {}).get('id') else 'chưa rõ Trang, hãy đăng nhập lại'

    def web_sign_in(self,site):
        name=webpost.SITES[site]['name']
        with self.lock:
            if self.login or self.busy:raise ValueError('Hãy đợi tác vụ hiện tại hoàn tất.')
            window=webpost.browser_name()
            self.login,self.signing=True,site
            self.note=f'Đăng nhập {name} trong cửa sổ {window} vừa mở, '+('chuyển sang Trang muốn đăng, ' if site=='fb' else '')+'rồi bấm Tôi đã đăng nhập xong. Sau đó đợi tối đa một phút.'
        def run():
            try:
                found=self.web.sign_in(site)
                ok=found is not None
                with self.lock:
                    accounts=[a for a in self.data['accounts'].get('web',[]) if a['id']!=site]
                    if ok:accounts.append(dict(id=site,name=name+(' · '+webpost.label(found) if found else ''),who=found))
                    self.data['accounts']['web']=accounts
                    self.save()
                self.note=(f'Đã đăng nhập {name}.'+(f' Video sẽ đăng lên {webpost.label(found)}.' if found else '')+
                    (' Nếu muốn đăng lên Trang, bấm Đăng nhập lại và chuyển sang Trang trước.' if found and not found['page'] else '')) if ok else f'Chưa thấy đăng nhập {name}. Thử lại và đợi trang chính hiện ra rồi mới bấm xong.'
            except Exception as exc:
                self.note=str(exc) if type(exc) is ValueError else 'Không mở được trình duyệt đăng bài. Đóng cửa sổ đăng nhập cũ rồi thử lại.'
            finally:self.login,self.signing=False,''
        threading.Thread(target=run,daemon=True).start()

    def web_sign_out(self,site):
        with self.lock:
            if self.login or self.busy:raise ValueError('Hãy đợi tác vụ hiện tại hoàn tất.')
            for j in self.data['jobs']:
                if j['platform']=='web' and j['account']==site and j['state']=='Chờ':j['state']='Đã hủy'
            self.data['accounts']['web']=[a for a in self.data['accounts'].get('web',[]) if a['id']!=site]
            self.save()
            self.login=True
            self.note='Đang xóa phiên đăng nhập trên máy…'
        def run():
            try:
                self.web.sign_out(site)
                self.note='Đã xóa phiên đăng nhập trên máy và hủy lịch chờ tương ứng.'
            except Exception:self.note='Chưa xóa được phiên đăng nhập. Đăng nhập lại rồi bấm Đăng xuất lần nữa.'
            finally:self.login=False
        threading.Thread(target=run,daemon=True).start()

    def web_auto(self,on):
        with self.lock:
            self.data['webauto']=bool(on)
            self.save()

    def unlink(self,p):
        with self.lock:
            if self.login or self.busy:raise ValueError('Hãy đợi tác vụ hiện tại hoàn tất.')
            for j in self.data['jobs']:
                if j['platform']==p and j['state']=='Chờ':j['state']='Đã hủy'
            self.data['accounts'].pop(p,None)
            self.note='Đã xóa liên kết trên máy và hủy lịch chờ tương ứng.'
            self.save()

    def waiting(self,path):
        return any(j['state'] in ('Chờ','Đang gửi') and Path(j['path'])==Path(path) for j in self.data['jobs'])

    def cancel(self,uid):
        with self.lock:
            for j in self.data['jobs']:
                if j['uid']==uid and j['state']=='Chờ':
                    j['state']='Đã hủy'
                    self.save()
                    return
            raise ValueError('Lịch không còn chờ.')

    def book(self,paths,data):
        if not paths or not data['targets'] or not data['title'].strip():raise ValueError('Chọn video, kênh và nhập tiêu đề.')
        at=int(data['at'])
        gap=int(data['gap'])
        if not time.time()+10<at<time.time()+366*86400 or gap not in (30,60,180,1440):raise ValueError('Chọn giờ đăng hợp lệ trong tương lai.')
        if data['privacy'] not in ('private','public','unlisted'):raise ValueError('Sai quyền hiển thị')
        pending=[]
        with self.lock:
            for target in set(data['targets']):
                p,ident=target.split(':',1)
                a=next((a for a in self.data['accounts'].get(p,[]) if a['id']==ident),None)
                if not a:raise ValueError('Tài khoản chưa được liên kết.')
                if target=='web:fb' and not (a.get('who') or {}).get('id'):raise ValueError('Đăng nhập lại Facebook trong Cài đặt để VietClip ghi nhớ Trang sẽ đăng.')
                for i,path in enumerate(paths):
                    when=at+gap*60*i
                    if any(j['at']==when and j['platform']==p and j['account']==ident and j['state']=='Chờ' for j in self.data['jobs']):
                        raise ValueError('Kênh đã có lịch lúc này.')
                    pending.append(dict(uid=secrets.token_hex(8),platform=p,account=ident,path=str(path),
                        size=path.stat().st_size,modified=path.stat().st_mtime_ns,at=when,state='Chờ',
                        dest={'yt':'YouTube','fb':'Reels'}.get(p,'Trình duyệt')+' · '+a['name'],
                        title=data['title'][:80]+(f' · Phần {i+1}' if len(paths)>1 else ''),desc=data['desc'][:2000],
                        privacy=data['privacy'],kids=bool(data['kids']),synthetic=bool(data['synthetic']),who=a.get('who') or {}))
            self.data['jobs'].extend(pending)
            try:self.save()
            except Exception:
                del self.data['jobs'][-len(pending):]
                raise
        return len(pending)

    def tick(self):
        with self.lock:
            now=time.time()
            # A long gap means the PC slept, so jobs held before it are stale.
            if now-self.ticked>300:self.due.clear()
            self.ticked=now
            waiting=[x for x in self.data['jobs'] if x['state']=='Chờ' and x['at']<=now]
            # Jobs that came due on time stay valid while another upload is running.
            self.due.update(x['uid'] for x in waiting if now-x['at']<=300)
            if self.busy or not waiting:return
            j=waiting[0]
            a=next((x for x in self.data['accounts'].get(j['platform'],[]) if x['id']==j['account']),None)
            if not a or j['uid'] not in self.due:
                j['state']='Lỡ lịch hoặc mất kết nối • Chưa gửi'
                self.save()
                return
            j['state']='Đang gửi'
            self.save()
            self.busy=True
        def send():
            try:
                if j['platform']=='web':
                    unchanged(j)
                    result=self.web.publish(j,lambda text:self.hints.update({j['uid']:text}),bool(self.data.get('webauto')))
                else:result=publish(j,a,self.data['config'][j['platform']])
            except Exception as exc:
                result='Lỗi • '+(str(exc) if type(exc) is ValueError else 'Kiểm tra tệp, mạng và trạng thái trên kênh.')
            with self.lock:
                j['state']=result
                self.hints.pop(j['uid'],None)
                self.busy=False
                self.save()
        threading.Thread(target=send,daemon=True).start()
