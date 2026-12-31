import os,sys,threading,subprocess,tkinter as tk
from tkinter import ttk
from pathlib import Path
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'monitor_lib'))
import psutil
setting=root/'performance.txt'
count=os.cpu_count() or 1
modes={'Normal':min(count,2),'Pro':min(count,4),'Super':min(count,8),'Max':count}
local=threading.local()
def threads():
    return getattr(local,'n',min(count,4))
def configure(n):
    local.n=n

def gpu():
    try:
        line=subprocess.check_output(['nvidia-smi','--query-gpu=utilization.gpu,memory.used,memory.total','--format=csv,noheader,nounits'],creationflags=0x08000000,timeout=3).splitlines()[0]
        use,a,b=map(float,line.split(b','))
        return (use,f'{use:.0f}%'),(100*a/b,f'{a/1024:.1f} / {b/1024:.1f} GB')
    except (OSError,subprocess.SubprocessError,ValueError,IndexError,ZeroDivisionError):
        return ((0,'—'),)*2

def panel(r):
    box=tk.Frame(r,bg='white')
    box.place(x=705,y=18,width=257,height=654)
    def label(y,s='',size=10,bold=False):
        w=tk.Label(box,text=s,bg='white',fg='#173458',font=('Segoe UI',size,'bold' if bold else 'normal'),anchor='w',justify='left')
        w.place(x=15,y=y,width=229)
        return w
    label(12,'Tài nguyên toàn máy',13,True)
    rows=[]
    for i,name in enumerate(['CPU','RAM','GPU NVIDIA','VRAM']):
        y=55+i*55
        w=label(y,name)
        bar=ttk.Progressbar(box)
        bar.place(x=17,y=y+28,width=220,height=7)
        rows.append((name,w,bar))
    label(278,'VietClip • phiên này',11,True)
    usage=label(306)
    label(356,'Chế độ xử lý',13,True)
    try: saved=setting.read_text().strip()
    except OSError: saved=''
    mode=tk.StringVar(value=saved if saved in modes else 'Auto')
    info=label(493)
    active=label(531,'Sẵn sàng',10,True)
    label(578,'Đổi chế độ áp dụng cho\nvideo tiếp theo. GPU được\nưu tiên khi hỗ trợ.',9)
    last_cpu=[psutil.cpu_percent()]
    shown=['Đang đo…']
    def budget():
        ram=psutil.virtual_memory()
        cpu=last_cpu[0]
        auto='Normal' if cpu>75 or ram.percent>85 else 'Pro' if cpu>45 or ram.percent>75 else 'Super' if cpu>20 or ram.percent>65 else 'Max'
        return modes.get(mode.get(),modes[auto])
    def update():
        info.config(text=f'{mode.get()}  •  {budget()} luồng CPU dự kiến')
    def save():
        update()
        try: setting.write_text(mode.get())
        except OSError: info.config(text='Chỉ lưu trong phiên này')
    def choose(name):
        if name not in (*modes,'Auto'):raise ValueError('Sai chế độ xử lý.')
        mode.set(name)
        save()
    # Studio shows the same numbers and the same choice.
    r.performance=dict(state=lambda:dict(mode=mode.get(),modes=['Auto',*modes],threads=budget(),usage=shown[0]),choose=choose)
    for i,name in enumerate([*modes,'Auto']):
        tk.Radiobutton(box,text=name,variable=mode,value=name,indicatoron=False,command=save,relief='flat',bg='#eef3fc',selectcolor='#a5ccff',fg='#15335e',font=('Segoe UI',10,'bold')).place(x=16+i%3*76,y=400+i//3*43,width=72,height=36)
    proc=psutil.Process()
    known={proc.pid:proc}
    result=[]
    def sample():
        stats=gpu()
        ram=psutil.virtual_memory()
        cpu=rss=0
        live={}
        for p in [proc]+proc.children(recursive=True):
            try:
                p=known.get(p.pid,p)
                cpu+=p.cpu_percent()/count
                rss+=p.memory_info().rss
                live[p.pid]=p
            except psutil.Error: pass
        known.clear()
        known.update(live)
        result.append(([(psutil.cpu_percent(interval=0.35),''),(ram.percent,f'{ram.used/2**30:.1f} / {ram.total/2**30:.1f} GB'),*stats],f'CPU {cpu:.0f}%    RAM {rss/2**20:.0f} MB'))
    def refresh():
        worker=threading.Thread(target=sample,daemon=True)
        worker.start()
        def render():
            if worker.is_alive():
                r.after(150,render)
                return
            if result:
                data,msg=result.pop()
                last_cpu[0]=data[0][0]
                for (name,w,bar),(v,s) in zip(rows,data):
                    bar['value']=v
                    w.config(text=name+'    '+(s or f'{v:.0f}%'))
                usage.config(text=msg)
                shown[0]=' · '.join(name+' '+(s or f'{v:.0f}%') for (name,_,_),(v,s) in zip(rows,data))
            update()
            r.after(2000,refresh)
        render()
    def start():
        n=budget()
        active.config(text=f'Đang chạy • {mode.get()} • {n} luồng')
        return n
    update()
    r.after(200,refresh)
    return start,lambda:active.config(text='Sẵn sàng')


