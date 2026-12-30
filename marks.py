from pathlib import Path
import subprocess,sys
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'vision'))

def detect(src,ffmpeg,size,duration):
    import cv2 as cv,numpy as np
    w,h=size
    ratio=640/max(size)
    W,H=round(w*ratio),round(h*ratio)
    def read(name):
        return cv.imdecode(np.fromfile(root/name,dtype=np.uint8),0)
    mark=read('corner.png')[11:74,114:256]
    end=read('tail.png')[146:171,133:185]
    def edge(a):
        return cv.subtract(a,cv.GaussianBlur(a,(11,11),2))
    marks=[(s,edge(cv.resize(mark,None,fx=s,fy=s))) for s in (.5,.42,.56,.34,.63,.28,.72)]
    endings=[edge(cv.resize(end,None,fx=s,fy=s)) for s in (2,1.5,1.1)]
    intervals={}
    cutoff=duration
    cmd=[ffmpeg,'-loglevel','error','-i',str(src),'-vf',f'fps=3,scale={W}:{H}','-pix_fmt','gray','-f','rawvideo','-']
    cv.setNumThreads(1)
    with subprocess.Popen(cmd,stdout=subprocess.PIPE,creationflags=0x08000000) as p:
        i=0
        while raw:=p.stdout.read(W*H):
            frame=edge(np.frombuffer(raw,np.uint8).reshape(H,W))
            t=i/3
            i+=1
            if t>duration-5 and t>duration*.6:
                zone=frame[-min(H,130):,W//2-90:W//2+90]
                if any(cv.matchTemplate(zone,e,cv.TM_CCOEFF_NORMED).max()>.54 for e in endings):
                    cutoff=min(cutoff,max(.1,t-.1))
            best=(.39,None)
            for left in (True,False):
                x,y=(0,0) if left else (W-150,H-128)
                zone=frame[y:y+128,x:x+150]
                for s,m in marks:
                    _,score,_,(a,b)=cv.minMaxLoc(cv.matchTemplate(zone,m,cv.TM_CCOEFF_NORMED))
                    if score>best[0]:
                        best=(score,(left,s,x+a,y+b))
            if best[1]:
                left,s,x,y=best[1]
                ranges=intervals.setdefault(left,[])
                if not ranges or t-ranges[-1][1]>1:
                    ranges.append([t,t,[]])
                ranges[-1][1]=t
                ranges[-1][2].append((s,x,y))
    filters=[]
    for left,ranges in intervals.items():
        for a,b,points in ranges:
            if len(points)<2: continue
            s,x,y=np.median(points,axis=0)
            x1=max(2,int((x-(10 if left else 116)*s)/ratio))
            y1=max(2,int((y-9*s)/ratio))
            x2=min(w-2,int((x+(256 if left else 160)*s)/ratio))
            y2=min(h-2,int((y+157*s)/ratio))
            filters.append(f"delogo=x={x1}:y={y1}:w={x2-x1}:h={y2-y1}:enable='between(t,{max(0,a-.4):.2f},{b+.65:.2f})'")
    return ','.join(filters),cutoff
