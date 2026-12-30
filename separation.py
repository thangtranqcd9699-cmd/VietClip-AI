"""MRX soundtrack separation. Model and license in models/mrx."""
from pathlib import Path
import subprocess,re,math
import numpy as np
import onnxruntime as ort

SR=44100
HOP=256
SIZES=(1024,2048,8192)
WINDOWS=[np.hanning(n+1)[:-1].astype('f') for n in SIZES]

def session():
    opt=ort.SessionOptions()
    from performance import threads
    opt.intra_op_num_threads=threads()
    opt.inter_op_num_threads=1
    opt.enable_cpu_mem_arena=False
    return ort.InferenceSession(str(Path(__file__).parent/'models/mrx/mrx.int8.onnx'),opt,providers=['CPUExecutionProvider'])

def estimate(net,x):
    spectra=[]
    feed={}
    for n,w in zip(SIZES,WINDOWS):
        sig=np.pad(x,n//2,mode='reflect')
        frames=np.lib.stride_tricks.sliding_window_view(sig,n)[::HOP]
        z=np.fft.rfft(frames*w,norm='ortho').astype('complex64')
        spectra.append(z)
        feed[f'mag_{n}']=np.ascontiguousarray(abs(z).T[None])
    masks=net.run(None,feed)
    result=np.zeros_like(x)
    for n,w,z,m in zip(SIZES,WINDOWS,spectra,masks):
        # The three MRX heads are music, dialogue, and effects.
        z*=(m[0,1]+m[0,2]).T
        frames=np.fft.irfft(z,norm='ortho').astype('f')*w
        acc=np.zeros(len(x)+n,'f')
        weight=np.zeros_like(acc)
        ww=w*w
        for k in range(0,n,HOP):
            end=k+len(frames)*HOP
            acc[k:end]+=frames[:,k:k+HOP].reshape(-1)
            weight[k:end].reshape(-1,HOP)[:]+=ww[k:k+HOP]
        result+=(acc/np.maximum(weight,1e-8))[n//2:n//2+len(x)]
    return result

def separate(src,folder,ffmpeg,duration,log,offset=0):
    folder=Path(folder)
    raw=folder/'mrx_input.raw'
    dest=folder/'dialog_effects.f32'
    args=[ffmpeg,'-hide_banner','-nostats','-y','-ss',str(offset),'-i',str(src),'-vn','-t',str(duration),'-ac','2','-ar',str(SR),'-af','ebur128=framelog=verbose','-f','f32le',str(raw)]
    proc=subprocess.run(args,stderr=subprocess.PIPE,creationflags=0x08000000)
    if proc.returncode or not raw.stat().st_size:
        raise RuntimeError('Không đọc được âm thanh để tách nhạc.')
    lu=re.findall(r'I:\s+([-\d.]+) LUFS',proc.stderr.decode(errors='replace'))
    gain=10**(min(24,-27-float(lu[-1]))/20) if lu else 1.
    samples=np.fromfile(raw,dtype='<f4').reshape(-1,2)
    length=len(samples)
    mono=np.max(abs(samples[:,0]-samples[:,1]))<1e-6
    net=session()
    block=SR*12
    context=SR
    with dest.open('wb') as stream:
        for pos in range(0,length,block):
            log(f'Tách nhạc gốc • Giữ thoại và hiệu ứng • {pos//block+1}/{math.ceil(length/block)}')
            a=max(0,pos-context)
            b=min(length,pos+block+context)
            # Both sides of each cut have one second of recurrent context.
            chunk=samples[a:b]*np.float32(gain)
            left=estimate(net,chunk[:,0])
            right=left if mono else estimate(net,chunk[:,1])
            data=np.column_stack((left,right))/np.float32(gain)
            if not np.isfinite(data).all(): raise RuntimeError('Lỗi tách nhạc gốc.')
            data[pos-a:pos-a+block].astype('<f4').tofile(stream)
    del samples
    raw.unlink()
    return dest


