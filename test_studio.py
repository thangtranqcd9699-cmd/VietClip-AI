import app,studio,editorial,publishing,subprocess,tempfile,time,json,sys
from pathlib import Path
from unittest.mock import patch,Mock
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    app.ff(d,'-f','lavfi','-i','color=blue:s=320x180:d=2','-c:v','libx264','sample.mp4')
    data=[str(d/'sample.mp4'),['Giữ tiếng nhân vật',1],[False,False,1,None,0,False,True],str(d),None,2]
    code="""import app,contextual,runpy
contextual.checked=lambda d,duration:('Chuột Nhỏ đi chợ',[(0,1,'Xin chào')],[],None)
runpy.run_path('studio.py',run_name='__main__')"""
    p=subprocess.run([sys.executable,'-X','utf8','-c',code],input=json.dumps(data).encode(),capture_output=True)
    print(p.stdout.decode(),p.stderr.decode()[-500:])
    folder=d/'Chuột Nhỏ đi chợ'
    video=folder/'Chuột Nhỏ đi chợ.mp4'
    assert video.is_file() and (folder/'Thumbnail.jpg').is_file()
    print(next(app.imageio_ffmpeg.read_frames(str(video)))['size'])
    assert studio.identity('https://www.douyin.com/jingxuan?modal_id=123')==studio.identity('https://www.douyin.com/video/123')
    studio.write(d/'lib.json',[dict(state='Tạm dừng'),dict(state='Đã xuất',path=video)])
    assert studio.read(d/'lib.json')[0]['state']=='Chờ'
    with patch('requests.get') as get,patch('requests.put') as put,patch('requests.post') as post:
        get.return_value.json.return_value=dict(uploadUrl='https://example.org/upload',accessUrl='https://example.org/video')
        post.return_value.json.return_value=dict(status='scheduled')
        publishing.send(video,'demo',['facebook','youtube','tiktok'],'Test','2030-01-01T00:00:00Z')
        assert post.call_args.kwargs['json']['youTubeOptions']['shorts']
    import numpy as np
    audio=np.concatenate([np.sin(2*np.pi*f*np.arange(16000)/16000) for f in [120,220]]).astype('f')
    audio.tofile(d/'zh.raw')
    with patch('contextual.ready',return_value=False):
        print(editorial.casting(d,[(0,1,'a'),(1,2,'b')],folder,print))
    root=Mock()
    renderer=studio.Render(root,print,print,data)
    renderer.pause()
    assert renderer.paused
    renderer.pause()
    assert not renderer.paused
    renderer.cancel()
    renderer.p.wait(timeout=5)
    print('Studio OK')
