import app,ai_local,threading,json,tempfile,subprocess,sys
from unittest.mock import patch
from pathlib import Path
from http.client import HTTPConnection
import export_queue as q

class Fake:
    paused=False
    def __init__(self,r,log,done,data):self.src=data[0]
    def pause(self):self.paused=not self.paused
def test(root):
    root.withdraw()
    api=root.vietclip_api
    assert not api.server
    api.start()
    failures=[]
    def run():
        try:
            client=HTTPConnection('127.0.0.1',api.server.server_port,timeout=5)
            client.request('POST','/v1/status',b'{}')
            assert client.getresponse().status==403
            def rpc(n,method,**params):
                return json.dumps(dict(jsonrpc='2.0',id=n,method=method,params=params))
            messages=[rpc(1,'initialize',protocolVersion='2025-06-18',capabilities={},clientInfo=dict(name='test',version='1')),
                      '{"jsonrpc":"2.0","method":"notifications/initialized"}',rpc(2,'tools/list'),
                      rpc(3,'tools/call',name='vietclip_status',arguments={})]
            cmd=dict(command=sys.executable,args=['-I','-X','utf8',str(Path(__file__).resolve().with_name('vietclip_mcp.py'))])
            p=subprocess.run([cmd['command'],*cmd['args']],input='\n'.join(messages)+'\n',capture_output=True,text=True,encoding='utf8',timeout=25)
            replies={x['id']:x['result'] for x in map(json.loads,p.stdout.splitlines())}
            assert len(replies[2]['tools'])==6 and not replies[3]['isError'],(p.stdout,p.stderr)
            print('MCP OK')
            call=ai_local.request
            assert call('status')['total']==0
            try:call('add',urls=['file:///C:/abc.mp4'])
            except ValueError:pass
            else:raise AssertionError()
            url='https://www.bilibili.com/video/BV13x41117TL'
            ids=call('add',urls=[url,url,url+'?p=2'],title='',voice='OmniVoice • Nữ Việt')['ids']
            assert len(ids)==2
            call('export',ids=ids[1:])
            assert call('status')['current']==ids[1]
            assert call('pause')['paused'] and not call('resume')['paused']
            print('API OK')
        except BaseException as exc:failures.append(exc)
        finally:root.after(0,root.quit)
    threading.Thread(target=run,daemon=True).start()
    app.tk.Misc.mainloop(root)
    api.stop()
    root.destroy()
    if failures:raise failures[0]
with tempfile.TemporaryDirectory() as tmp,patch.object(app,'OUT',Path(tmp)/'out'),patch.object(app.tk.Tk,'mainloop',test),patch.object(q.studio,'Render',Fake):
    app.main()
