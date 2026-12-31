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
    api.session=ai_local.SESSION
    api.access.path=Path(tmp)/'events.sqlite3'
    panel=root.vietclip_panel
    panel.open()
    decisions=['Cho phép phiên này','Cho phép phiên này','Từ chối']
    prompts=[]
    def answer():
        w=api.access.pending
        if w and w.winfo_exists():
            def walk(parent):
                for child in parent.winfo_children():
                    yield child
                    yield from walk(child)
            label=decisions.pop(0) if decisions else 'Từ chối'
            prompts.append(label)
            next(x for x in walk(w) if isinstance(x,app.tk.Button) and x.cget('text')==label).invoke()
        root.after(40,answer)
    root.after(40,answer)
    panel.toggle_btn.invoke()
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
            with subprocess.Popen([cmd['command'],*cmd['args']],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                    text=True,encoding='utf8',creationflags=subprocess.CREATE_NO_WINDOW) as proc:
                timer=threading.Timer(20,proc.kill)
                timer.start()
                try:
                    replies={}
                    for msg in messages:
                        print(msg,file=proc.stdin,flush=True)
                        if 'id' in json.loads(msg):
                            reply=json.loads(proc.stdout.readline())
                            replies[reply['id']]=reply['result']
                    assert len(replies[2]['tools'])==11 and not replies[3]['isError'],replies[3]
                finally:
                    proc.stdin.close()
                    proc.wait(timeout=5)
                    timer.cancel()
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
            assert len(prompts)==2
            def revoke():
                people=panel.people
                people.selection_set(people.get_children()[-1])
                panel.select()
                panel.revoke_btn.invoke()
            root.after(0,revoke)
            for attempt in range(2):
                try:call('resume')
                except ValueError:pass
                else:raise AssertionError('revocation did not block request')
            assert len(prompts)==2
            with patch.object(ai_local,'CLIENT_KEY','a'*64):
                for attempt in range(2):
                    try:call('status')
                    except ValueError:pass
                    else:raise AssertionError('denied call accepted')
            assert len(prompts)==3
            import sqlite3
            from contextlib import closing
            with closing(sqlite3.connect(api.access.path)) as db:
                rows=db.execute('SELECT * FROM events').fetchall()
                assert any('test · ' in row[2] for row in rows)
                assert sum(row[-1]=='Bị chặn' for row in rows)==4
                assert 'Đã thu hồi' in str(api.access.clients)
                assert url not in str(rows) and ai_local.CLIENT_KEY not in str(rows)
                assert any(row[-1]=='Lỗi' for row in rows)
            previous=api.token
            reset=threading.Event()
            def restart():
                panel.toggle()
                panel.toggle()
                reset.set()
            root.after(0,restart)
            assert reset.wait(4)
            assert not api.access.clients and api.token!=previous
            decisions.append('Cho phép phiên này')
            assert call('status')['total']==2 and len(prompts)==4
            assert call('pause')['paused']
            print('Approval, revoke, log and reauthorization OK')
        except BaseException as exc:failures.append(exc)
        finally:root.after(0,root.quit)
    threading.Thread(target=run,daemon=True).start()
    app.tk.Misc.mainloop(root)
    api.stop()
    assert not api.access.clients
    api.access.db.close()
    root.destroy()
    if failures:raise failures[0]
with tempfile.TemporaryDirectory() as tmp,patch.object(app,'OUT',Path(tmp)/'out'),patch.object(app.tk.Tk,'mainloop',test),patch.object(q.studio,'Render',Fake):
    import os
    with patch.dict(os.environ,TEMP=tmp,TMP=tmp),patch.object(ai_local,'SESSION',Path(tmp)/'VietClip-AI-session.json'):
        app.main()
