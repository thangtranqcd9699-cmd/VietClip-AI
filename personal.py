"""Local Vietnamese reference voice. No microphone access until Record is pressed."""
import sys,threading,tempfile,os,wave
from functools import lru_cache
from pathlib import Path
import tkinter as tk
from tkinter import filedialog,messagebox
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'personal_engine'))
PROFILE=ROOT/'Voices'/'my_voice.npz'
LABEL='Giọng của tôi • AI'
SAMPLE='Chào bạn, đây là giọng đọc thử của tôi. Hôm nay chúng ta sẽ cùng khám phá một câu chuyện thú vị.'

@lru_cache(maxsize=1)
def engine():
    from vieneu import Vieneu
    return Vieneu(mode='v3nano',onnx_dir=str(ROOT/'models/vieneu'),threads=4)

def load():
    import numpy as np
    if not PROFILE.exists():raise ValueError('Bấm Giọng của tôi để tạo và lưu giọng trước.')
    with np.load(PROFILE,allow_pickle=False) as z:
        return dict(speaker_emb=z['speaker_emb'],style=z['style'])

def render(text,path,profile=None,speed=1.0):
    import numpy as np
    result=engine().infer(text,voice=load() if profile is None else profile,speed=speed)
    if not len(result) or not np.isfinite(result).all():raise ValueError('Không tổng hợp được giọng.')
    with wave.open(str(path),'wb') as w:
        w.setparams((1,2,24000,0,'NONE','not compressed'))
        w.writeframes((np.clip(result,-1,1)*32767).astype('<i2').tobytes())

def create(path,folder,ff):
    import numpy as np
    clean=folder/'ref.wav'
    ff(folder,'-i',str(path),'-vn','-t','30','-ac','1','-ar','24000','-c:a','pcm_s16le',str(clean))
    with wave.open(str(clean),'rb') as f:
        x=np.frombuffer(f.readframes(f.getnframes()),'<i2').astype('f')/32768
    if len(x)<5*24000 or np.mean(abs(x)>.006)<.03:
        raise ValueError('Mẫu quá ngắn hoặc quá nhỏ. Hãy nói rõ ít nhất 5 giây.')
    sp,st=engine().encode_reference(clean)
    profile=dict(speaker_emb=sp,style=st)
    render(SAMPLE,folder/'demo.wav',profile)
    return profile

def dialog(root,ff,select):
    import winsound
    win=tk.Toplevel(root)
    win.title('Giọng của tôi • VietClip')
    if root.winfo_viewable():win.transient(root)
    else:
        # Opened from Studio while the old window is hidden: a transient window would stay hidden too.
        win.attributes('-topmost',True)
        win.lift()
    win.grab_set()
    win.configure(bg='#f3f6fc')
    tmp=tempfile.TemporaryDirectory()
    folder=Path(tmp.name)
    state={'busy':False,'candidate':None}
    def stop(): winsound.PlaySound(None,0)
    def close():
        if state['busy']:return
        stop()
        tmp.cleanup()
        win.destroy()
    win.protocol('WM_DELETE_WINDOW',close)
    def label(t,size=10):
        w=tk.Label(win,text=t,font=('Segoe UI',size),bg='#f3f6fc',fg='#172842',wraplength=505,justify='left',anchor='w')
        w.pack(fill='x',padx=24,pady=6)
        return w
    label('Tạo giọng đọc từ giọng của bạn',16)
    label('Đọc tự nhiên ở nơi yên tĩnh, chỉ có tiếng bạn. Chọn mẫu 5–30 giây hoặc thu âm trực tiếp. Tệp dài hơn sẽ lấy 30 giây đầu.')
    label('“Sáng nay trời thật đẹp. Tôi mở cửa sổ, pha một tách cà phê và bắt đầu ngày mới. Bạn có muốn cùng tôi đi dạo một vòng không?”',11)
    label('VietClip xử lý mẫu trên máy. Khi bấm Lưu, hồ sơ giọng mới sẽ thay hồ sơ cũ. Bản thu tạm được dọn khi đóng cửa sổ.')
    status=label('Đã có giọng được lưu.' if PROFILE.exists() else 'Chưa lưu giọng.')
    def play():
        winsound.PlaySound(str(folder/'demo.wav'),winsound.SND_FILENAME|winsound.SND_ASYNC|winsound.SND_NODEFAULT)
    def finish(candidate,error):
        state.update(busy=False,candidate=candidate)
        refresh()
        status.config(text=error or 'Bấm Nghe thử để kiểm tra trước khi lưu.')
    def start(path=None):
        if state['busy']:return
        stop()
        state.update(busy=True,candidate=None)
        refresh()
        status.config(text='Đang đọc mẫu…' if path else 'Đang thu 12 giây • Hãy bắt đầu nói.')
        def job():
            try:
                source=path
                if not source:
                    import sounddevice as sd
                    import soundfile as sf
                    rate=int(sd.query_devices(kind='input')['default_samplerate'])
                    buf=sd.rec(rate*12,samplerate=rate,channels=1,dtype='float32',blocking=True)
                    source=folder/'mic.wav'
                    sf.write(source,buf,rate)
                win.after(0,lambda:status.config(text='Đang tạo giọng mô phỏng trên máy…'))
                profile=create(source,folder,ff)
                win.after(0,finish,profile,'')
            except Exception as e:win.after(0,finish,None,str(e)[:150])
        threading.Thread(target=job,daemon=True).start()
    def choose():
        path=filedialog.askopenfilename(parent=win,filetypes=[('Âm thanh','*.wav *.mp3 *.m4a *.aac *.ogg *.flac *.mp4 *.webm')])
        if path:start(path)
    def save():
        import numpy as np
        with tempfile.NamedTemporaryFile(dir=PROFILE.parent,delete=False) as f:
            np.savez(f,**state['candidate'])
        os.replace(f.name,PROFILE)
        select(True)
        close()
    def forget():
        if messagebox.askyesno('Giọng của tôi','Xóa hồ sơ giọng đã lưu trên máy?',parent=win):
            PROFILE.unlink(missing_ok=True)
            select(False)
            close()
    buttons=[]
    for row in [[('Thu âm 12 giây',start),('Chọn tệp mẫu',choose),('Xóa hồ sơ',forget)],[('Nghe thử',play),('Lưu và sử dụng',save),('Đóng',close)]]:
        box=tk.Frame(win,bg='#f3f6fc')
        box.pack(padx=20,pady=7)
        for name,fn in row:
            b=tk.Button(box,text=name,command=fn,width=17,font=('Segoe UI',10),bg='#dce6f6',relief='flat',pady=6)
            b.pack(side='left',padx=4)
            buttons.append(b)
    def refresh():
        for i,b in enumerate(buttons):
            enabled=not state['busy'] and (i!=2 or PROFILE.exists()) and (i not in (3,4) or state['candidate'] is not None)
            b.config(state='normal' if enabled else 'disabled')
    refresh()
    return win

