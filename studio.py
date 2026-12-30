import re,json,os,time,sys,subprocess,threading,queue
from pathlib import Path
import tempfile
import performance
from performance import psutil

def identity(src):
    import bili_source
    if src.startswith('https://'):
        urls=bili_source.links(src)
        if urls:return urls[0]
    m=re.search(r'(?:modal_id=|/video/|aweme_id=)(\d+)',src)
    if m:return 'id:'+m[1]
    if src.startswith('https://'):return src.split('?')[0].rstrip('/')
    return os.path.normcase(os.path.abspath(src))

def write(file,data):
    tmp=file.with_suffix('.new')
    with tmp.open('w',encoding='utf8') as f:
        json.dump(data,f,ensure_ascii=False,default=str)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp,file)

def read(file):
    if not file.exists():return []
    rows=json.loads(file.read_text(encoding='utf8'))
    for j in rows:
        if 'path' in j:j['path']=Path(j['path'])
        if j['state'] in ('Đang xuất','Tạm dừng'):j['state']='Chờ'
    return rows

def percent(msg):
    m=re.search(r'(\d+)/(\d+)',msg)
    ratio=min(1,int(m[1])/max(1,int(m[2]))) if m else 0
    for text,start,size in [('Đọc chữ',4,29),('Whisper',34,0),('Dịch',43,22),('Soát',43,22),('Rà cuối',66,4),('Dò logo',71,0),('Lồng tiếng',72,15),('Tách',88,0),('Xuất',91,7),('Ảnh bìa',99,0)]:
        if msg.startswith(text):return int(start+size*ratio)
    return 1

class Render:
    def __init__(self,r,log,done,data):
        self.r,self.log,self.done=r,log,done
        self.paused=self.cancelled=False
        self.events=queue.Queue()
        parent=Path(data[3])
        parent.mkdir(exist_ok=True,parents=True)
        self.workspace=tempfile.TemporaryDirectory(dir=parent,prefix='.vietclip-',ignore_cleanup_errors=True)
        self.p=subprocess.Popen([sys.executable,'-X','utf8','-u',str(Path(__file__).resolve())],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,creationflags=0x08000000)
        self.p.stdin.write(json.dumps([*data,self.workspace.name],default=str).encode()+b'\n')
        self.p.stdin.close()
        self.frozen=[]
        threading.Thread(target=self.reader,daemon=True).start()
        r.after(100,self.poll)
    def reader(self):
        last=''
        for line in self.p.stdout:
            line=line.decode('utf8','replace').strip()
            if line.startswith('@@VC '):
                try:self.events.put(json.loads(line[5:]))
                except ValueError:pass
            elif line:last=line
        self.p.wait()
        self.workspace.cleanup()
        self.events.put(['exit',last or 'Tiến trình đã ngừng'])
    def poll(self):
        while not self.events.empty():
            k,v=self.events.get()
            if k=='log':self.log(v)
            elif k=='ok':self.done(Path(v),None);return
            elif k in ('error','exit'):
                self.done(None,'Đã hủy' if self.cancelled else v);return
        self.r.after(180,self.poll)
    def pause(self):
        if self.p.poll() is not None:return
        if self.paused:
            for p in reversed(self.frozen):
                try:p.resume()
                except psutil.Error:pass
            self.frozen=[]
        else:
            try:
                root=psutil.Process(self.p.pid)
                root.suspend()
                self.frozen=[root]
                for p in root.children(recursive=True):
                    try:
                        if 'ollama' in p.name().lower():continue
                        p.suspend()
                        self.frozen.append(p)
                    except psutil.Error:pass
            except psutil.Error:
                if not self.frozen:return
        self.paused=not self.paused
    def cancel(self):
        if self.p.poll() is not None:return
        self.cancelled=True
        if not self.paused:self.pause()
        for p in reversed(self.frozen):
            try:p.kill()
            except psutil.Error:pass
        if self.p.poll() is None:self.p.kill()
        try:self.p.wait(timeout=2)
        except subprocess.TimeoutExpired:pass

if __name__=='__main__':
    def emit(k,v):print('@@VC '+json.dumps([k,str(v)]),flush=True)
    try:
        import app,export_queue,tempfile
        src,args,opts,parent,name,n,*workspace=json.loads(sys.stdin.readline())
        performance.configure(n)
        parent=Path(parent)
        parent.mkdir(exist_ok=True,parents=True)
        with tempfile.TemporaryDirectory(dir=workspace[0] if workspace else parent,prefix='.vietclip-') as tmp:
            tempfile.tempdir=tmp
            folder=app.process(src,*args,lambda t:emit('log',t),*opts,destination=Path(tmp),filename=name)
            target=export_queue.allocate(parent,folder.name)
            multi=(folder/'Viet_part02.mp4').exists()
            video=export_queue.rename(folder,target.name+(' - 01' if multi else ''))
            if multi:
                for part in folder.glob('Viet_part*'):
                    part.rename(folder/(target.name+' - '+part.stem[-2:]+part.suffix))
            if not video.is_file():raise RuntimeError('Thiếu video')
            for item in folder.iterdir():
                if item!=video:item.rename(target/item.name)
            video.rename(target/video.name)
            emit('ok',target/video.name)
    except Exception as e:emit('error',str(e)[:800] or type(e).__name__)
