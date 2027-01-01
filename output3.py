"""Output settings used by the desktop editor. Times are always in seconds."""
from pathlib import Path
import re, textwrap

def filters(graph, settings):
    width=int(settings.get('quality',1080))
    if width not in (720,1080,2160):raise ValueError('Độ phân giải không hợp lệ')
    def scale(match):
        a,b=map(int,match.groups())
        if a!=(1920 if settings.get('flat') else 1080):return match[0]
        return f'scale={round(a*width/1080/2)*2}:{round(b*width/1080/2)*2}'
    graph=re.sub(r'scale=(\d+):(\d+)',scale,graph)
    return graph.replace('(H-h)/2-36',f'(H-h)/2-{width//30}')

def subtitles(path):
    def stamp(s):
        h,m,sec=s.replace(',','.').split(':')
        return int(h)*3600+int(m)*60+float(sec)
    rows=[]
    for block in re.split(r'\n\s*\n',Path(path).read_text(encoding='utf-8-sig').strip()):
        lines=block.splitlines()
        if len(lines)<3 or '-->' not in lines[1]:continue
        a,b=(stamp(v.strip()) for v in lines[1].split('-->'))
        if 0<=a<b:rows.append([a,b,' '.join(lines[2:])])
    if not rows:raise ValueError('Không có câu hợp lệ trong tệp SRT')
    return sorted(rows)

def split(out,duration,count,rows,ff):
    from app import stamp
    if count==1:return
    times=','.join(f'{i*duration/count:.6f}' for i in range(1,count))
    ff(out,'-i','Viet.mp4','-map','0:v','-map','0:a?','-c','copy','-f','segment',
       '-segment_times',times,'-segment_time_delta','0.04','-reset_timestamps','1',
       '-segment_format_options','movflags=+faststart','part%02d.mp4')
    files=sorted(out.glob('part*.mp4'))
    if len(files)!=count or any(v.stat().st_size<500 for v in files):
        raise ValueError('Không chia được đủ số phần. Hãy giảm số phần hoặc chọn video dài hơn.')
    (out/'Viet.srt').rename(out/'Full.srt')
    for i,v in enumerate(files):
        begin=i*duration/count
        end=(i+1)*duration/count
        target=out/('Viet.mp4' if i==0 else f'Viet_part{i+1:02}.mp4')
        v.replace(target)
        cues=[(max(a,begin)-begin,min(b,end)-begin,t) for a,b,t in rows if b>begin and a<end]
        target.with_suffix('.srt').write_text(''.join(
            f'{n}\n{stamp(a)} --> {stamp(b)}\n{textwrap.fill(t,36)}\n\n'
            for n,(a,b,t) in enumerate(cues,1)),encoding='utf8')
