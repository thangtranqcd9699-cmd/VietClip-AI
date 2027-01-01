from performance import threads
import re,sys,subprocess
from pathlib import Path
from difflib import SequenceMatcher
sys.path.insert(0,str(Path(__file__).parent/'vision'))

def scan(src,ffmpeg,duration,wide,log,boxes=None):
    from rapidocr_onnxruntime import RapidOCR
    import numpy as np
    engine=RapidOCR(use_cls=False,intra_op_num_threads=threads())
    w,h=(832,144) if wide else (512,400)
    crop='crop=iw:ih*0.30:0:ih*0.70' if wide else 'crop=iw:ih*0.44:0:ih*0.51'
    cmd=[ffmpeg,'-loglevel','error','-i',str(src),'-vf',f'fps=4,{crop},scale={w}:{h}','-pix_fmt','bgr24','-f','rawvideo','-']
    rows=[]
    with subprocess.Popen(cmd,stdout=subprocess.PIPE,creationflags=0x08000000) as proc:
        i=0
        try:
            while raw:=proc.stdout.read(w*h*3):
                start=i/4
                if i%16==0: log(f'Đọc chữ trên hình • {start:.0f}/{duration:.0f} giây')
                i+=1
                result,_=engine(np.frombuffer(raw,np.uint8).reshape(h,w,3).copy())
                texts=[]
                for box,t,score in result or []:
                    mid=sum(p[0] for p in box)/4/w
                    if abs(mid-.5)<.16 and score>.78 and len(re.findall('[一-鿿]',t))>=2 and not re.search('创作者|抖音|关注|点赞|搜索|下载',t):
                        if boxes is not None:
                            base,span=(.70,.30) if wide else (.51,.44)
                            ys=[base+span*pt[1]/h for pt in box]
                            boxes.append((min(ys),max(ys)))
                        texts.append(t)
                if not texts: continue
                text='，'.join(texts)
                if rows and start-rows[-1][1]<=.5 and SequenceMatcher(None,text,rows[-1][2]).ratio()>.65:
                    rows[-1][1]=start+.25
                    rows[-1][3].append(text)
                else: rows.append([start,start+.25,text,[text]])
        finally:
            proc.stdout.close()
        if proc.wait(): raise RuntimeError('Không đọc được khung hình')
    from collections import Counter
    return [(a,b,Counter(ts).most_common(1)[0][0]) for a,b,t,ts in rows if b-a<15 and (len(ts)>1 or len(t)>=4)]

def combine(visual,spoken,duration):
    rows=list(visual)
    for a,b,t in spoken:
        if b-a>max(5,len(t)*.65) and visual: continue
        if any(min(b,y)-max(a,x)>.12 for x,y,_ in visual): continue
        rows.append((a,b,t))
    rows.sort()
    result=[]
    for i,(a,b,t) in enumerate(rows):
        end=rows[i+1][0] if i+1<len(rows) else duration
        b=min(end,max(b+.35,a+min(4,max(1.5,len(t)*.28))))
        if b-a>.25: result.append((a,b,t))
    return result

def translate(t):
    import requests,time
    for old,new in [('鞋子开胶了','鞋底脱胶了'),('笑鼠咪了','笑死我了'),('生气气','我生气了'),('泥肘开呀','你走开呀'),('多比咪错了','我知道错了'),('帮咪','帮我'),('修鞋','修理鞋子'),('多比',' Dobby '),('爪爪','小爪子')]:
        t=t.replace(old,new)
    for attempt in range(3):
        try:
            res=requests.get('https://translate.googleapis.com/translate_a/single',params=dict(client='gtx',sl='zh-CN',tl='vi',dt='t',q=t),timeout=15)
            res.raise_for_status()
            vi=''.join(part[0] for part in res.json()[0] if part[0]).strip()
            if vi: return vi
        except Exception:
            if attempt==2: raise
        time.sleep(2**attempt)
    raise ValueError('Không dịch được văn bản.')

def layout(d,title,duration,wide,settings=None):
    settings=settings or {}
    flat=settings.get('flat')
    import textwrap
    from app import stamp
    title=textwrap.fill(title,42 if flat else 21)
    if (wide or settings.get('studio')) and title:
        (d/'title.srt').write_text(f'1\n00:00:00,000 --> {stamp(max(.5,duration-3))}\n{title}\n',encoding='utf8')
    head="subtitles=title.srt:force_style='FontName=Arial,FontSize=15,Bold=1,PrimaryColour=&H0086DDFF,Outline=0,Shadow=1,Alignment=6,MarginV=23'"
    if flat:head=head.replace('MarginV=23','MarginV=12')
    margin=223 if wide else 229
    size=int(settings.get('size',10))
    # Text is sized by frame height, and a landscape frame is much lower.
    if flat:size=round(size*1.45)
    if 'pos' in settings:margin=round(288*float(settings['pos'])/100)
    sub=f"subtitles=vi.srt:force_style='FontName=Arial,FontSize={size},Bold=1,Outline=0.7,Shadow=0,Alignment={2 if 'pos' in settings else 6},WrapStyle=0,MarginV={margin},MarginL=8,MarginR=8'"
    if not settings.get('subs',True) or not (d/'vi.srt').stat().st_size:sub=''
    layers=','.join(filter(None,[head if title and (wide or settings.get('studio')) else '',sub])) or 'null'
    if flat:
        return "split=2[b][f];[b]scale=384:216:force_original_aspect_ratio=increase,crop=384:216,boxblur=16:2,eq=brightness=-0.22:saturation=0.8,scale=1920:1080,setsar=1[bg];[f]scale=1920:1080:force_original_aspect_ratio=decrease:force_divisible_by=2,setsar=1[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2,"+layers
    if wide:
        return "split=2[b][f];[b]scale=216:384:force_original_aspect_ratio=increase,crop=216:384,boxblur=16:2,eq=brightness=-0.22:saturation=0.8,scale=1080:1920,setsar=1[bg];[f]scale=1080:900:force_original_aspect_ratio=decrease:force_divisible_by=2,setsar=1[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2-36,"+layers
    return "split=2[b][f];[b]scale=216:384,boxblur=16:2,scale=1080:1920,setsar=1[bg];[f]scale=1080:1920:force_original_aspect_ratio=decrease:force_divisible_by=2,setsar=1[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2,"+layers


def pacing(rows,duration):
    result=[]
    for i,(a,b,text) in enumerate(rows):
        text=text.strip(' ~～')
        text=text[:1].upper()+text[1:]
        if text.startswith('(') and ')' not in text: text+=')'
        if not text: continue
        # Never advance speech to fill a pause.
        target=max(1.1,len(text.split())*.265)
        end=rows[i+1][0] if i+1<len(rows) else duration
        b=min(end,max(b,a+target))

        result.append((a,b,text))
    return result


def post(out,title,rows):
    from collections import Counter
    import unicodedata
    words=re.findall(r'\w+', ' '.join(t for a,b,t in rows).lower())
    ignored=set('được không những người mình chuyện chúng nhiều nhưng cùng rồi hôm một các đây cũng phải thôi biết chút ông bà này kia lại nữa thôi vàng tôi bạn cảm sao thấy gì hãy đến còn cho với làm của như thật'.split())
    keywords=[w for w,n in Counter(words).most_common() if n>=2 and len(w)>=3 and w not in ignored]
    tags=['#'+unicodedata.normalize('NFD',w.title()).replace('Đ','D').encode('ascii','ignore').decode() for w in keywords[:3]]
    question=next((t for a,b,t in rows if t.endswith('?') and len(t.split())>=7),'')
    body=f'{title}\n\n{question}\n\n#VietHoa #TiengViet '+ ' '.join(tags)
    (out/'Bai dang.txt').write_text(body+'\nFacebook  #Reels\nYouTube  #Shorts',encoding='utf-8-sig')
