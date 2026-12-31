"""Session-scoped HTTP transport for local VietClip tools."""
import hashlib,re,os
from ai_access import Access
import hmac,json,queue,secrets,threading,time,tempfile
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from http.client import HTTPConnection

SESSION=Path(tempfile.gettempdir())/'VietClip-AI-session.json'

CLIENT_KEY=secrets.token_hex(32)

def saved_key(name):
    """One key per client name, encrypted for this Windows account, so an approval can be remembered."""
    try:
        import win32crypt
        folder=Path(os.environ['LOCALAPPDATA'])/'VietClip'/'ai-keys'
        file=folder/(hashlib.sha256(name.encode()).hexdigest()[:24]+'.key')
        if file.exists():return win32crypt.CryptUnprotectData(file.read_bytes(),None,None,None,1)[1].decode()
        folder.mkdir(parents=True,exist_ok=True)
        key=secrets.token_hex(32)
        tmp=file.with_suffix('.'+secrets.token_hex(4))
        tmp.write_bytes(win32crypt.CryptProtectData(key.encode(),'VietClip AI',None,None,None,1))
        tmp.replace(file)
        return key
    except Exception:return CLIENT_KEY

def request(action,*,client_name='API Python',key=None,**args):
    try:
        session=json.loads(SESSION.read_text('utf8'))
        client=HTTPConnection('127.0.0.1',session['port'],timeout=55)
        try:
            client.request('POST','/v1/'+action,json.dumps(args).encode(),{
                'X-VietClip-Key':key or CLIENT_KEY,'X-VietClip-Client':client_name.encode('ascii','replace').decode()[:40],
                'Content-Type':'application/json','Authorization':'Bearer '+session['token']})
            result=json.loads(client.getresponse().read())
        finally:client.close()
    except (OSError,ValueError,KeyError) as exc:
        raise RuntimeError('Mở VietClip và bật AI / API trên máy trước.') from exc
    if 'error' in result:raise ValueError(result['error'])
    return result

class LocalAPI:
    def __init__(self,root,dispatch,session=SESSION):
        self.access=Access(root,Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'VietClip'/'activity.sqlite3')
        self.root=root
        self.dispatch=dispatch
        self.session=session
        self.server=None
        self.timer=None

    def start(self):
        if self.server:return
        self.access.connect()
        calls=queue.Queue(32)
        token=secrets.token_urlsafe(32)
        class Handler(BaseHTTPRequestHandler):
            def setup(self):
                super().setup()
                self.connection.settimeout(5)
            def log_message(self,*args):pass
            def reply(self,status,data):
                body=json.dumps(data,ensure_ascii=False).encode()
                self.send_response(status)
                self.send_header('Content-Type','application/json; charset=utf-8')
                self.send_header('Cache-Control','no-store')
                self.send_header('Content-Length',str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            def do_POST(self):
                if (self.headers.get('Origin') or self.headers.get('Host')!=f'127.0.0.1:{self.server.server_port}'
                    or not hmac.compare_digest(self.headers.get('Authorization','').encode(),('Bearer '+token).encode())):
                    return self.reply(403,{'error':'Không có quyền truy cập.'})
                if not self.path.startswith('/v1/'):return self.reply(404,{'error':'Sai đường dẫn.'})
                try:
                    size=int(self.headers.get('Content-Length','0'))
                    if not 0<size<=32768 or self.headers.get_content_type()!='application/json':raise ValueError()
                    args=json.loads(self.rfile.read(size))
                    if not isinstance(args,dict):raise ValueError()
                except (ValueError,RecursionError):return self.reply(400,{'error':'JSON không hợp lệ.'})
                secret=self.headers.get('X-VietClip-Key','')
                if not re.fullmatch('[0-9a-f]{64}',secret):
                    return self.reply(403,{'error':'Cần khởi động lại cầu nối AI để xin quyền.'})
                key=hashlib.sha256(secret.encode()).hexdigest()
                name=re.sub(r'[^A-Za-z0-9 ._-]','',self.headers.get('X-VietClip-Client',''))[:25].strip() or 'API'
                response=queue.Queue(1)
                try:
                    calls.put_nowait((key,name,self.path[4:],args,response,time.monotonic()+48))
                    code,data=response.get(timeout=50)
                except (queue.Full,queue.Empty):return self.reply(503,{'error':'VietClip đang bận. Kiểm tra trạng thái.'})
                self.reply(code,data)
        def poll():
            if not self.server or self.token!=token:return
            for _ in range(5):
                if not self.server or self.token!=token:return
                try:key,name,action,args,response,deadline=calls.get_nowait()
                except queue.Empty:break
                if time.monotonic()>deadline:continue
                try:
                    active=lambda:bool(self.server) and self.token==token
                    response.put(self.access.execute(key,name,action,args,deadline,active,self.dispatch))
                except (ValueError,TypeError) as exc:response.put((400,{'error':str(exc)}))
                except Exception:response.put((500,{'error':'Lỗi xử lý trong VietClip.'}))
            if self.server and self.token==token:self.timer=self.root.after(80,poll)
        server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        self.token=token
        try:
            with tempfile.NamedTemporaryFile('w',dir=self.session.parent,delete=False) as f:
                json.dump(dict(port=server.server_port,token=token),f)
            Path(f.name).replace(self.session)
        except OSError:
            server.server_close()
            raise
        self.server=server
        self.access.restore()
        threading.Thread(target=server.serve_forever,args=(.1,),daemon=True).start()
        poll()

    def stop(self):
        if not self.server:return
        if self.timer:self.root.after_cancel(self.timer)
        self.access.reset()
        self.server.shutdown()
        self.server.server_close()
        self.server=None
        try:
            if json.loads(self.session.read_text('utf8'))['token']==self.token:self.session.unlink()
        except (OSError,ValueError,KeyError):pass
