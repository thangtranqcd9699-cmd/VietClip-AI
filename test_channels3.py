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
print('Schedule OK')
