"""Session-scoped HTTP transport for local VietClip tools."""
import hmac,json,queue,secrets,threading,time,tempfile
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from http.client import HTTPConnection

SESSION=Path(tempfile.gettempdir())/'VietClip-AI-session.json'

def request(action,**args):
    try:
        session=json.loads(SESSION.read_text('utf8'))
        client=HTTPConnection('127.0.0.1',session['port'],timeout=15)
        try:
            client.request('POST','/v1/'+action,json.dumps(args).encode(),{
                'Content-Type':'application/json','Authorization':'Bearer '+session['token']})
            result=json.loads(client.getresponse().read())
        finally:client.close()
    except (OSError,ValueError,KeyError) as exc:
        raise RuntimeError('Mở VietClip và bật AI / API trên máy trước.') from exc
    if 'error' in result:raise ValueError(result['error'])
    return result

class LocalAPI:
    def __init__(self,root,dispatch,session=SESSION):
        self.root=root
        self.dispatch=dispatch
        self.session=session
        self.server=None
        self.timer=None

    def start(self):
        if self.server:return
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
                response=queue.Queue(1)
                try:
                    calls.put_nowait((self.path[4:],args,response,time.monotonic()+10))
                    code,data=response.get(timeout=12)
                except (queue.Full,queue.Empty):return self.reply(503,{'error':'VietClip đang bận. Kiểm tra trạng thái.'})
                self.reply(code,data)
        def poll():
            if not self.server or self.token!=token:return
            for _ in range(5):
                try:action,args,response,deadline=calls.get_nowait()
                except queue.Empty:break
                if time.monotonic()>deadline:continue
                try:response.put((200,self.dispatch(action,args)))
                except (ValueError,TypeError) as exc:response.put((400,{'error':str(exc)}))
                except Exception:response.put((500,{'error':'Lỗi xử lý trong VietClip.'}))
            self.timer=self.root.after(80,poll)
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
        threading.Thread(target=server.serve_forever,args=(.1,),daemon=True).start()
        poll()

    def stop(self):
        if not self.server:return
        if self.timer:self.root.after_cancel(self.timer)
        self.server.shutdown()
        self.server.server_close()
        self.server=None
        try:
            if json.loads(self.session.read_text('utf8'))['token']==self.token:self.session.unlink()
        except (OSError,ValueError,KeyError):pass
