"""Offline tests with no real account credentials or network calls."""
import app,channels3 as c,tempfile,time
from pathlib import Path
from unittest.mock import patch,Mock
with tempfile.TemporaryDirectory() as tmp,patch.object(c,'protect',lambda data,enc:data),patch.object(c.requests,'request',side_effect=AssertionError('network disabled')):
    d=Path(tmp)
    channels=c.Channels(d)
    files=[d/f'{i}.mp4' for i in range(3)]
    for p in files:p.write_bytes(b'test')
    channels.data['accounts']={'yt':[dict(id='C',name='Test',refresh='example')],'fb':[dict(id='P',name='Test',token='example')]}
    channels.data['config']={'yt':dict(client_id='example',client_secret='example'),'fb':{}}
    opts=dict(title='Ví dụ',desc='test',privacy='private',kids=False,synthetic=True,targets=['yt:C','fb:P'],at=int(time.time()+3600),gap=30)
    assert channels.book(files,opts)==6
    channels=c.Channels(d)
    assert len(channels.summary()['schedule'])==6
    assert [j['at'] for j in channels.data['jobs'][:3]]==[opts['at']+1800*i for i in range(3)]
    try:channels.book(files,opts)
    except ValueError:pass
    else:raise AssertionError()
    channels.cancel(channels.data['jobs'][2]['uid'])
    def response(data):
        r=Mock()
        r.json.return_value=data
        r.headers={'Location':'https://www.googleapis.com/upload/example'}
        return r
    for j in channels.data['jobs'][:4:3]:
        p=j['platform']
        if p=='fb':
            answers=[response(dict(upload_url='https://rupload.facebook.com/example',video_id='123')),response(dict(success=True)),response(dict(success=True))]
        else:answers=[response(dict(access_token='example')),response({}),response(dict(id='321',status=dict(privacyStatus='private')))]
        with patch.object(c,'call',side_effect=answers) as mock:
            assert c.publish(j,channels.data['accounts'][p][0],channels.data['config'][p])
            assert mock.call_count==3
    j=channels.data['jobs'][0]
    j['at']=int(time.time())-1
    with patch.object(c,'publish',return_value='OK') as mock:
        channels.tick()
        for i in range(50):
            if not channels.busy:break
            time.sleep(.02)
        channels.tick()
        assert mock.call_count==1 and j['state']=='OK'
    channels.unlink('fb')
    assert 'example' not in str(channels.summary())
    # Browser sign-in: linked per site, posts go through the browser, signing out cancels what waits
    def settle():
        end=time.monotonic()+5
        while channels.login or channels.busy:
            assert time.monotonic()<end;time.sleep(.02)
    with patch.object(channels.web,'sign_in',return_value=None):channels.web_sign_in('tt');settle()
    assert not channels.data['accounts']['web'] and 'Chưa thấy' in channels.note
    with patch.object(channels.web,'sign_in',return_value={}):
        for site in ('tt','yt'):channels.web_sign_in(site);settle()
    assert [w['linked'] for w in channels.summary()['web']]==[True,True,False]
    assert channels.book(files[:1],{**opts,'targets':['web:tt','web:yt']})==2
    mine=[j for j in channels.data['jobs'] if j['platform']=='web']
    due=next(j for j in mine if j['account']=='tt');due['at']=int(time.time())-1
    with patch.object(channels.web,'publish',return_value='Đã gửi') as sent:channels.tick();settle()
    assert due['state']=='Đã gửi' and sent.call_args.args[0] is due and sent.call_args.args[2] is False
    # Facebook remembers the chosen Page, and every post is tied to the Page it was booked for
    page=dict(id='77',page=True,name='Xóm Thú Nhỏ')
    with patch.object(channels.web,'sign_in',return_value=page):channels.web_sign_in('fb');settle()
    assert channels.summary()['web'][2]['who']=='Trang Xóm Thú Nhỏ' and 'Trang Xóm Thú Nhỏ' in channels.note
    channels.book(files[:1],{**opts,'targets':['web:fb']})
    assert channels.data['jobs'][-1]['who']==page and 'Xóm Thú Nhỏ' in channels.data['jobs'][-1]['dest']
    with patch.object(channels.web,'sign_in',return_value=dict(id='5',page=False,name='')):channels.web_sign_in('fb');settle()
    assert 'trang cá nhân' in channels.note and channels.data['jobs'][-1]['who']==page
    channels.data['accounts']['web'][-1].pop('who')
    try:channels.book(files[:1],{**opts,'at':opts['at']+60,'targets':['web:fb']})
    except ValueError as exc:assert 'ghi nhớ Trang' in str(exc)
    else:raise AssertionError('booked without a Page')
    with patch.object(channels.web,'sign_out'):channels.web_sign_out('yt');settle()
    assert next(j for j in mine if j['account']=='yt')['state']=='Đã hủy' and not channels.summary()['web'][0]['linked']
    # Two channels at the same time: a slow first upload must not drop the second one.
    import threading
    def scenario(finish):
        folder=d/finish.__name__
        folder.mkdir()
        ch=c.Channels(folder)
        ch.data.update(accounts={'yt':[dict(id='C',name='Test')],'fb':[dict(id='P',name='Test')]},config={'yt':{},'fb':{}})
        start=time.time()+3600
        ch.book(files[:1],{**opts,'at':start})
        start=int(start)
        gate=threading.Event()
        def wait():
            end=time.monotonic()+5
            while ch.busy and time.monotonic()<end:time.sleep(.02)
            assert not ch.busy
        def at(seconds):
            with patch.object(c.time,'time',lambda:start+seconds):ch.tick()
        with patch.object(c,'publish',side_effect=lambda *a:gate.wait(5) and 'OK'):
            finish(at,gate,wait)
        return sorted(j['state'] for j in ch.data['jobs'])
    def slow(at,gate,wait):
        for t in range(1,900,200):at(t)
        gate.set();wait();at(900);wait()
    def slept(at,gate,wait):
        at(1);at(9);gate.set();wait();at(7200)
    def late(at,gate,wait):
        gate.set();at(301);at(309)
    assert scenario(slow)==['OK','OK']
    missed='Lỡ lịch hoặc mất kết nối • Chưa gửi'
    assert scenario(slept)==[missed,'OK']
    assert scenario(late)==[missed,missed]
print('Schedule OK')
