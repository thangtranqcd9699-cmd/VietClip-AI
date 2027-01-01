import app, tempfile, pathlib, subprocess, json, sys
from pathlib import Path
with tempfile.TemporaryDirectory() as tmp:
 d=Path(tmp)
 app.ff(d,'-f','lavfi','-i','testsrc2=s=320x180:r=25:d=6','-c:v','libx264','s.mp4')
 app.ff(d,'-f','lavfi','-i','sine=frequency=340:duration=1','song.wav')
 for width,num,orient in [(720,3,'doc'),(1080,2,'ngang'),(2160,1,'goc')]:
    opts=dict(quality=width,parts=num,loop=True,studio=True,raw=False,subs=True,cues=[[0,2.6,'Xin chào'],[2.8,5.6,'Chúng ta cùng thử nhé.']],pos=15,size=11,name='Kiểm tra',orient=orient)
    args=[str(d/'s.mp4'),['Giữ tiếng nhân vật',1],[False,False,1,str(d/'song.wav'),.2,False,True,'Video',opts],str(d),str(width),2]
    p=subprocess.run([sys.executable,'-X','utf8','studio.py'],input=json.dumps(args).encode(),capture_output=True,timeout=120)
    print(orient,p.stdout.decode()[-500:],p.stderr.decode()[-200:],flush=True)
    files=sorted((d/str(width)).glob('*.mp4'))
    assert len(files)==num
    for f in files:
        meta=next(app.imageio_ffmpeg.read_frames(str(f)))
        print(f.name,meta['size'],meta['duration'],flush=True)
        assert meta['size']==((width,width*16//9) if orient=='doc' else (width*16//9,width)) and meta.get('audio_codec') and abs(meta['duration']-6/num)<.3
        assert f.with_suffix('.srt').is_file()
