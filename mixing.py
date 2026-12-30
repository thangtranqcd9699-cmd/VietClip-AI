from pathlib import Path
MUSIC=Path(__file__).resolve().parent/'music-48s-d7351d8d2424.wav'

def mix(meta,duration,voice,gain,dub,music,level,cleaned=None,loop=True):
    args=[]
    parts=[]
    def track(n,vol):
        parts.append(f'[{n}:a:0]aresample=48000,volume={vol}[a{len(parts)}]')
    n=1
    if meta.get('audio_codec') and gain:
        if cleaned:
            args.extend(['-f','f32le','-ar','44100','-ac','2','-i',str(cleaned)])
            track(n,gain)
            n+=1
        else:
            track(0,gain)
    if voice and dub:
        args.extend(['-f','s16le','-ar','24000','-ac','1','-i','voice.raw'])
        track(n,dub)
        n+=1
    if music and level:
        args.extend((['-stream_loop','-1'] if loop else [])+['-i',str(music)])
        track(n,level)
    if not parts:return ['-an']
    graph=';'.join(parts)+';'+''.join(f'[a{i}]' for i in range(len(parts)))
    graph+=f'amix=inputs={len(parts)}:duration=longest:normalize=0,apad,atrim=duration={duration},alimiter=limit=0.94:level=false:latency=1,afade=t=out:st={max(0,duration-.65)}:d=.65[mixed]'
    return args+['-filter_complex',graph.replace('d=.65','d=0.65'),'-map','[mixed]']

def hide_subs(size,boxes):
    if not boxes:return ''
    w,h=size
    from statistics import median
    center=median((a+b)/2 for a,b in boxes)
    group=[(a,b) for a,b in boxes if abs((a+b)/2-center)<.075]
    top=max(.4,min(a for a,b in group)-.016)
    bottom=min(.997,max(b for a,b in group)+.016)
    if top>=.75:
        return f'crop=iw:{int(h*top)//2*2}:0:0'
    y=max(2,int(h*top))
    return f'delogo=x=4:y={y}:w={w-8}:h={min(int(h*bottom),h-3)-y}'
