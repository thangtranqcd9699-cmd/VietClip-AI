"""Remembered AI clients, scheduled exports and the posting permission. No network, no real export."""
import app,ai_local,desktop3,planner,export_queue as q
import json,os,tempfile,threading,time
from pathlib import Path
from unittest.mock import patch

URL='https://www.bilibili.com/video/BV13x41117TL'

def refused(fn,*a,text='',**k):
    try:fn(*a,**k)
    except ValueError as exc:assert text in str(exc),exc
    else:raise AssertionError('accepted')

def clock_checks(folder):
    now=time.time()
    assert planner.show(planner.moment(planner.show(now+3600)))==planner.show(now+3600)
    refused(planner.moment,'mai');refused(planner.moment,planner.show(now-3600))
    calls=[];state=dict(running=True)
    def dispatch(action,args):
        calls.append(action)
        return dict(running=state['running']) if action=='status' else dict(ids=['x'])
    file=folder/'plan.json'
    p=planner.Planner(file,dispatch,lambda a:None)
    first=p.add(dict(urls=[URL],at=planner.show(now+3600)))
    second=p.add(dict(urls=[URL],at=planner.show(now+7200)))
    p.tick();assert calls==[]
    with patch('planner.time.time',return_value=now+3700):
        p.tick();assert calls==['status']                       # waits for the running export
        state['running']=False
        p.tick();assert calls[-2:]==['add','export']
        count=len(calls);p.tick();assert len(calls)==count      # never twice
    p=planner.Planner(file,dispatch,lambda a:None)              # survives a restart
    assert [t['state'] for t in p.summary()]==['Chờ','Đã bắt đầu • 1 video']
    with patch('planner.time.time',return_value=now+7200+planner.LATE+100):p.tick()
    assert p.summary()[0]['state']=='Lỡ lịch' and first['id']!=second['id']
    refused(p.cancel,second['id'])

class Fake:
    paused=False
    def __init__(self,r,log,done,data):Fake.data=data
    def pause(self):self.paused=not self.paused

def test(root):
    root.withdraw()
    ui=desktop3.Desktop(root,tmp/'data')
    ui.start()
    api=root.vietclip_api
    api.session=ai_local.SESSION
    api.access.path=tmp/'events.sqlite3'
    prompts=[];grant=dict(save=True,publish=False)
    def approve(name,action,seconds):prompts.append(name);return dict(grant)
    api.access.approve=approve
    assert not api.server
    ui.command('autoai',dict(on=True));assert ui.command('state',{})['auto']
    api.start()
    failures=[]
    def main(fn):
        done=threading.Event();box=[]
        root.after(0,lambda:(box.append(fn()),done.set()))
        assert done.wait(10)
        return box[0]
    def run():
        try:
            def call(action,key='a'*64,**args):return ai_local.request(action,client_name='claude',key=key,**args)
            assert call('status')['total']==0 and len(prompts)==1
            # Remembered after the API restarts, without a new prompt
            main(lambda:(api.stop(),api.start()))
            assert call('status')['total']==0 and len(prompts)==1
            made=call('schedule',urls=[URL],at=planner.show(time.time()+3600),voice='OmniVoice • Nữ Việt',notes='Hai bạn xưng tớ, gọi cậu')
            assert call('schedules')['exports'][0]['id']==made['id']
            refused(call,'schedule',urls=['file:///C:/a.mp4'],at=planner.show(time.time()+3600))
            refused(call,'schedule',urls=[URL],at='2020-01-01 10:00')
            # Posting needs its own permission
            refused(call,'post',id='x',text='quyền đăng');refused(call,'unpost',id='x',text='quyền đăng')
            with patch('planner.time.time',return_value=time.time()+3700):main(ui.planner.tick)
            assert call('status')['running'] and Fake.data[2][-1]=={'notes':'Hai bạn xưng tớ, gọi cậu'},Fake.data
            # A second client may post, but Reels need an explicit public choice
            grant.update(publish=True,save=False)
            video=tmp/'v.mp4';video.write_bytes(b'x')
            ui.edit=lambda action,data=None:[video] if action=='files' else root.editor3(action,data)
            ui.channels.data['accounts']={'yt':[dict(id='1',name='Kênh')],'fb':[dict(id='2',name='Trang')]}
            ui.channels.save=lambda:None
            args=dict(key='b'*64,id='x',title='Bài',at=planner.show(time.time()+3600))
            refused(call,'post',targets=['fb:2'],text='công khai',**args)
            assert call('post',targets=['yt:1'],**args)['posts']==1
            job=ui.channels.data['jobs'][0]
            assert job['privacy']=='private' and job['synthetic'] and call('schedules')['channels'][0]=={'target':'yt:1','name':'YouTube · Kênh'}
            assert call('unpost',key='b'*64,id=job['uid']) and job['state']=='Đã hủy'
            # Only the first client was remembered. Revoking forgets it for good.
            stored=json.loads((tmp/'ai-trusted.json').read_text('utf8'))
            assert len(stored)==1 and 'a'*64 not in str(stored)
            main(lambda:api.access.revoke(next(iter(stored))))
            refused(call,'status')
            assert json.loads((tmp/'ai-trusted.json').read_text('utf8'))=={}
            count=len(prompts)
            main(lambda:(api.stop(),api.start()))
            call('status');assert len(prompts)==count+1
            # The bridge keeps one encrypted key per client name
            with patch.dict(os.environ,LOCALAPPDATA=str(tmp)):
                key=ai_local.saved_key('claude')
                assert key==ai_local.saved_key('claude')!=ai_local.saved_key('codex') and len(key)==64
                assert all(key.encode() not in f.read_bytes() for f in (tmp/'VietClip'/'ai-keys').iterdir())
            print('Remote access and schedules OK')
        except BaseException as exc:failures.append(exc)
        finally:root.after(0,root.quit)
    threading.Thread(target=run,daemon=True).start()
    app.tk.Misc.mainloop(root)
    api.stop();api.access.db.close()
    ui.server.shutdown();ui.server.server_close()
    root.destroy()
    if failures:raise failures[0]

with tempfile.TemporaryDirectory() as folder:
    tmp=Path(folder)
    clock_checks(tmp)
    with (patch.object(app,'OUT',tmp/'out'),patch.object(app.tk.Tk,'mainloop',test),
          patch.object(q.studio,'Render',Fake),patch.object(ai_local,'SESSION',tmp/'session.json')):
        app.main()
