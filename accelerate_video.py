"""Run speech recognition separately to release CUDA memory before translation."""
from performance import threads
import os,sys,subprocess,json
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def transcribe(src,d,ff,log):
    audio=d/'zh.raw'
    ff(d,'-i',str(src),'-vn','-ar','16000','-ac','1','-f','f32le',str(audio))
    for device in ['cuda','cpu']:
        log('Whisper • '+('GPU NVIDIA' if device=='cuda' else 'Chuyển sang CPU'))
        p=subprocess.run([sys.executable,'-X','utf8',str(ROOT/'accelerate_video.py'),str(d),device,str(threads())],
            capture_output=True,creationflags=0x08000000)
        if p.returncode==0:
            return json.loads((d/'spoken.json').read_text(encoding='utf8'))
        if device=='cpu': raise RuntimeError(p.stderr.decode('utf8','replace')[-400:])
        print(p.stderr.decode('utf8','replace')[-300:])

def encode(ff,d,src,audio,duration,vf,out,log,count=1):
    def render(folder,*params):
        import tempfile
        with tempfile.TemporaryFile() as err:
            with subprocess.Popen([ffmpeg,'-loglevel','error','-y','-progress','pipe:1','-stats_period','2',*params],cwd=folder,stdout=subprocess.PIPE,stderr=err,creationflags=0x08000000) as child:
                for line in child.stdout:
                    if line.startswith(b'out_time_us='):
                        value=line.strip().split(b'=')[-1]
                        if value.isdigit():
                            log(f'Xuất video • {int(value)//1000000}/{max(1,round(duration))} giây')
                if child.wait():
                    err.seek(0)
                    raise RuntimeError(err.read().decode(errors='replace')[-600:])
    import imageio_ffmpeg
    ffmpeg=imageio_ffmpeg.get_ffmpeg_exe()
    args=['-filter_threads',str(threads()),'-i',str(src),*audio,'-t',str(duration),'-map','0:v:0','-vf',vf]
    if count>1:args.extend(['-force_key_frames',','.join(f'{i*duration/count:.6f}' for i in range(1,count))])
    tail=['-pix_fmt','yuv420p','-c:a','aac','-b:a','160k','-movflags','+faststart',str(out/'Viet.mp4')]
    try:
        log('Xuất video • GPU NVIDIA NVENC')
        render(d,*args,'-c:v','h264_nvenc','-forced-idr','1','-preset','p4','-cq','19','-b:v','0',*tail)
    except RuntimeError as exc:
        if not any(k in str(exc).lower() for k in ['nvenc','cuda','encoder','device','gpu','memory']):raise
        log('Xuất video • CPU dự phòng')
        render(d,*args,'-c:v','libx264','-threads',str(threads()),'-preset','veryfast','-crf','19',*tail)

if __name__=='__main__':
    import ctypes
    sys.path.insert(0,str(ROOT/'deps'))
    d=Path(sys.argv[1])
    device=sys.argv[2]
    if device=='cuda':
        os.environ['CT2_CUDA_ALLOCATOR']='cub_caching'
        lib=Path(os.environ['LOCALAPPDATA'])/'Programs/Ollama/lib/ollama/cuda_v12'
        if (lib/'cublas64_12.dll').exists():
            handle=os.add_dll_directory(str(lib))
            blas=ctypes.WinDLL(str(lib/'cublas64_12.dll'))
    import numpy as np
    from faster_whisper import WhisperModel
    small=ROOT/'models/small'
    name=str(small) if all((small/f).exists() for f in ['model.bin','tokenizer.json','vocabulary.txt','config.json']) else 'base'
    model=WhisperModel(name,cpu_threads=int(sys.argv[3]) if len(sys.argv)>3 else 4,device=device,compute_type='int8_float16' if device=='cuda' else 'int8',download_root=str(ROOT/'models'),local_files_only=True)
    segs,_=model.transcribe(np.fromfile(d/'zh.raw',dtype='<f4'),language='zh',vad_filter=True,beam_size=5,condition_on_previous_text=False,word_timestamps=True)
    spoken=[]
    for seg in segs:
        if not seg.text.strip() or seg.avg_logprob<-1.1:continue
        if seg.words:
            spoken.extend((w.start,w.end,w.word) for w in seg.words if w.word.strip())
        else:spoken.append((seg.start,seg.end,seg.text))
    (d/'spoken.json').write_text(json.dumps(spoken,ensure_ascii=False),encoding='utf8')
