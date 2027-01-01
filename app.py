import sys, os, re, time, subprocess, asyncio, threading, tempfile, webbrowser, textwrap
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
ROOT=Path(__file__).resolve().parent
sys.path[:0]=[str(ROOT/'deps'),str(ROOT/'runtime')]
import bili_source
import names,imageio_ffmpeg,personal,speaker,omni_engine,douyin_profile
from mixing import MUSIC,mix,hide_subs
FF=imageio_ffmpeg.get_ffmpeg_exe()
OUT=ROOT/'Thanh pham'
voices={'Tự phân vai • Nam và nữ':'auto_cast',**omni_engine.VOICES,**speaker.PRESETS,'Nữ • Hoài My':'vi-VN-HoaiMyNeural','Nam • Nam Minh':'vi-VN-NamMinhNeural','Google • dự phòng':'google','VAIS1000 • ngoại tuyến':'piper',personal.LABEL:'personal','Giữ tiếng nhân vật':None}
sites={'TikTok':'https://www.tiktok.com/upload','Facebook Reels':'https://www.facebook.com/reels/create/','YouTube Shorts':'https://studio.youtube.com/'}

def ff(folder,*args):
    p=subprocess.run([FF,'-loglevel','error','-y',*args],cwd=folder,stdout=subprocess.PIPE,stderr=subprocess.PIPE,creationflags=0x08000000)
    if p.returncode: raise RuntimeError(p.stderr.decode(errors='replace')[-600:])
    return p.stdout

def shared_video(vid,d):
    import requests,json
    page=f'https://www.iesdouyin.com/share/video/{vid}/'
    headers={'User-Agent':'Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 Chrome/120.0 Mobile Safari/537.36'}
    r=requests.get(page,headers=headers,timeout=15)
    r.raise_for_status()
    data=json.JSONDecoder().raw_decode(r.content.decode().split('_ROUTER_DATA = ')[1])[0]
    item=data['loaderData']['video_(id)/page']['videoInfoRes']['item_list'][0]
    if str(item['aweme_id'])!=vid: raise ValueError('Sai mã video')
    covers=[url for key in ('origin_cover','cover') for url in (item['video'].get(key) or {}).get('url_list',[]) if url]
    douyin_profile.metadata(d,item.get('desc') or item.get('title') or '',covers)
    (d/'caption.txt').write_text(item.get('desc','').split('#')[0].strip(),encoding='utf8')
    (d/'video_id.txt').write_text(str(vid))
    for url in item['video']['play_addr']['url_list']:
        try:
            with requests.get(url,headers={**headers,'Referer':page},stream=True,timeout=30) as res:
                res.raise_for_status()
                path=d/'shared.mp4'
                with path.open('wb') as f:
                    for chunk in res.iter_content(262144): f.write(chunk)
                ff(d,'-i',str(path),'-frames:v','1','-f','null','-')
                return path
        except Exception as e: print(str(e)[:65])
    raise ValueError('Không tải được video chia sẻ')

def source(s,d):
    s=s.strip().strip('"')
    videos=bili_source.links(s)
    if videos:return bili_source.download(videos[0],d,FF)
    if len(s)<250 and Path(s).is_file(): return Path(s).resolve()
    m=re.search(r'https://(?:[a-zA-Z0-9-]+\.)*douyin\.com/[a-zA-Z0-9_./?=&%+-]+',s)
    if not m: raise ValueError('Hãy dán link Douyin, Bilibili hoặc chọn tệp video.')
    import yt_dlp
    opts=dict(outtmpl=str(d/'input.%(ext)s'),format='best',noplaylist=True,quiet=True,socket_timeout=20)
    if (ROOT/'cookies.txt').is_file(): opts['cookiefile']=str(ROOT/'cookies.txt')
    try:
        with yt_dlp.YoutubeDL(opts) as y:
            if m[0].startswith('https://v.douyin.com/'):
                import requests
                resolved=requests.get(m[0],stream=True,timeout=12)
                with resolved:
                    expanded=re.search(r'https://(?:[a-zA-Z0-9-]+\.)*(?:ies)?douyin\.com/(?:share/)?video/([0-9]+)',resolved.url)
                    if expanded:
                        try: return shared_video(expanded[1],d)
                        except Exception: pass
            modal=re.search(r'[?&]modal_id=([0-9]+)(?:&|$)',m[0])
            url=f'https://www.douyin.com/video/{modal[1]}' if modal else m[0]
            direct=re.search(r'/video/(\d+)',url)
            if direct:
                try: return shared_video(direct[1],d)
                except Exception as e: print(str(e)[:80])
            info=y.extract_info(url)
            if modal and str(info.get('id'))!=modal[1]:
                raise ValueError('Mã video tải về khác với mã trong liên kết.')
            (d/'video_id.txt').write_text(str(info.get('id','')))
            (d/'caption.txt').write_text(str(info.get('title') or ''),encoding='utf8')
            covers=[info.get('thumbnail')]+[x.get('url') for x in reversed(info.get('thumbnails') or [])]
            douyin_profile.metadata(d,info.get('description') or info.get('title') or '',covers)
            return Path(y.prepare_filename(info))
    except Exception as e: raise RuntimeError('Không tải được từ Douyin. Chọn video đã lưu trên máy.\n'+str(e)[:300])

def stamp(t):
    h,r=divmod(round(t*1000),3600000)
    m,r=divmod(r,60000)
    return f'{h:02}:{m:02}:{r//1000:02},{r%1000:03}'

# Same gender, on this computer: used when the online voice service cannot be reached.
SPARE={'vi-VN-NamMinhNeural':'Minh Quân','vi-VN-HoaiMyNeural':'Mai Anh'}

def online(t,d,voice):
    if voice=='google':
        import requests
        with (d/'line.mp3').open('wb') as audiofile:
            for piece in textwrap.wrap(t,180):
                reply=requests.get('https://translate.google.com/translate_tts',params=dict(ie='UTF-8',client='tw-ob',tl='vi',q=piece),timeout=15)
                reply.raise_for_status()
                audiofile.write(reply.content)
    else:
        import edge_tts
        async def save(family):
            import aiohttp
            async with aiohttp.TCPConnector(family=family) as link:
                await asyncio.wait_for(edge_tts.Communicate(t,voice,connector=link).save(str(d/'line.mp3')),12)
        # Some providers reset most IPv6 connections to this service, so IPv4 goes first.
        import socket
        try:asyncio.run(save(socket.AF_INET))
        except TimeoutError:raise
        except Exception:asyncio.run(save(socket.AF_UNSPEC))

def speak(t,d,voice,profile=None,waits=(1,2,4),local=False):
    """Write one spoken line. Returns the file and whether an offline voice had to step in."""
    if voice in speaker.PROFILES:speaker.narrate(t,d/'line.wav',voice)
    elif voice=='personal':personal.render(t,d/'line.wav',profile)
    elif voice=='piper':speaker.offline(t,d/'line.wav')
    else:
        for wait in () if local else (*waits,0):
            try:
                online(t,d,voice)
                return 'line.mp3',False
            except TimeoutError:break
            except Exception:time.sleep(wait)
        try:
            if voice in SPARE:speaker.narrate(t,d/'line.wav',SPARE[voice])
            else:speaker.offline(t,d/'line.wav')
        except Exception:raise RuntimeError('Không kết nối được dịch vụ giọng đọc và giọng trên máy cũng lỗi. Kiểm tra mạng rồi xuất lại.')
        return 'line.wav',True
    return 'line.wav',False

def flat_output(settings,wide):
    return settings.get('orient')=='ngang' or (settings.get('orient')=='goc' and wide)

def export(src,d,out,rows,voice,gain,log,clean=True,boxes=None,dub=1,music=None,level=0,strip_music=True,overlay_title=None,settings=None):
    settings=settings or {}
    meta=next(imageio_ffmpeg.read_frames(str(src)))
    duration=meta['duration']
    mask=''
    if clean:
        log('Dò logo và thẻ cuối Douyin…')
        from marks import detect
        mask,duration=detect(src,FF,meta['size'],duration)
        rows=[(a,min(b,duration),t) for a,b,t in rows if a+.05<duration]
    sub=''.join(f'{i}\n{stamp(a)} --> {stamp(b)}\n{textwrap.fill(t,36)}\n\n' for i,(a,b,t) in enumerate(rows,1))
    (d/'vi.srt').write_text(sub,encoding='utf-8')
    (out/'Viet.srt').write_text(sub,encoding='utf-8')
    full=' '.join(t for a,b,t in rows)
    from captions import layout
    wide=meta['size'][0]>meta['size'][1]
    caption=d/'headline.txt'
    title=textwrap.shorten(caption.read_text(encoding='utf8') if caption.exists() else full,width=56,placeholder='…')
    from captions import post
    post(out,title,rows)
    # 'ngang' and 'doc' are the person's choice, 'goc' follows the original video.
    flat=flat_output(settings,wide)
    settings={**settings,'flat':flat}
    mask=','.join(filter(None,[mask,hide_subs(meta['size'],boxes)]))
    if voice and dub:
        omni=voice in omni_engine.VOICES.values()
        # The voice may run into the pause after a line. Subtitles keep their own timing.
        spoken=[(a,min(a+names.window(rows,i,duration),max(b,a+names.need(t))),t) for i,(a,b,t) in enumerate(rows)]
        if omni:omni_engine.render(spoken,d,voice,log)
        profile=personal.load() if voice=="personal" else None
        from editorial import casting
        cast=casting(d,rows,out,log) if voice=='auto_cast' else None
        rushed,spare,slow=[],[],0
        with (d/'voice.raw').open('wb') as f:
            for i,(a,b,t) in enumerate(spoken):
                if cast:voice=cast[i]
                log(f'Lồng tiếng {i+1}/{len(rows)}')
                if not re.search(r'\w',t):continue
                if omni:made=f'omni{i}.wav'
                else:
                    # A service that keeps failing or crawling must not hold up the whole video.
                    local=len(spare)>=3 or slow>=4
                    began=time.monotonic()
                    made,swapped=speak(t,d,voice,profile,local=local)
                    if made.endswith('.mp3') and time.monotonic()-began>6:slow+=1
                    if swapped:spare.append(f'{stamp(a)[:8]}  {t}')
                trim='silenceremove=start_periods=1:start_threshold=-48dB:start_silence=0.03'
                def pcm(speed,cut=f'{trim},areverse,{trim},areverse,'):
                    return ff(d,'-i',made,'-af',f'{cut}atempo={speed}','-ac','1','-ar','24000','-f','s16le','-')
                data=pcm(1)
                if not data:data=pcm(1,'')
                limit=2*round((b-a)*24000)
                if len(data)>limit:
                    speed=len(data)/limit*1.03
                    if speed>1.35:rushed.append(f'{stamp(a)[:8]}  nhanh {speed:.1f} lần  {t}')
                    data=pcm(speed) or data
                f.seek(2*round(a*24000))
                f.write(data[:limit])
            if not f.tell():f.write(bytes(4800))
    if voice and dub and rushed:
        log(f'Lồng tiếng xong • {len(rushed)} câu phải đọc nhanh, xem Cau doc nhanh.txt')
        (out/'Cau doc nhanh.txt').write_text('Nên rút gọn các câu này để giọng đọc tự nhiên hơn.\n\n'+'\n'.join(rushed),encoding='utf-8-sig')
    if voice and dub and spare:
        (out/'Cau doi giong.txt').write_text('Dịch vụ giọng đọc trực tuyến mất kết nối hoặc quá chậm nên các câu này dùng giọng có sẵn trên máy.\n\n'+'\n'.join(spare),encoding='utf-8-sig')
    cleaned=None
    if strip_music and music and level and gain and meta.get('audio_codec'):
        from separation import separate
        cleaned=separate(src,d,FF,duration,log)
    audio=mix(meta,duration,voice,gain,dub,music,level,cleaned,settings.get('loop',True))
    from accelerate_video import encode
    vf=(mask+',' if mask else '')+layout(d,title if overlay_title is None else overlay_title,duration,wide,settings)
    import output3
    count=int(settings.get('parts',1))
    if count not in (1,2,3) or (count>1 and duration<count*.5):raise ValueError('Video quá ngắn để chia')
    encode(ff,d,src,audio,duration,output3.filters(vf,settings),out,log,count)
    if count>1:
        log(f'Chia thành {count} phần')
        output3.split(out,duration,count,rows,ff)

def process(s,v,g,log,clean=True,hide=True,dub=1,music=MUSIC,level=.12,strip_music=True,fast=False,overlay_title=None,settings=None,*,destination=OUT,filename=None,preview=False):
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)
        log('Đọc video…')
        settings=settings or {}
        if settings.get('cached'):
            import shutil
            src=Path(settings['cached'])
            for key in ['original.json','video_id.txt','caption.txt']:
                if (src.parent/key).is_file():shutil.copyfile(src.parent/key,d/key)
            kept=douyin_profile.kept_cover(src.parent)
            if kept:shutil.copyfile(kept,d/kept.name)
        else:src=source(s,d)
        from captions import scan,pacing
        from accelerate_video import transcribe
        from contextual import checked,reconcile,translate_scene,save_report,release
        meta=next(imageio_ffmpeg.read_frames(str(src)))
        duration=meta['duration']
        review=checked(d,duration)
        if settings.get('raw') or settings.get('cues'):
            caption=d/'caption.txt'
            headline=settings.get('name') or (caption.read_text(encoding='utf8').strip() if caption.exists() else '') or src.stem
            rows=[(a,min(b,duration),t) for a,b,t in settings.get('cues',[]) if a<duration and b>a and t.strip()]
            audit,boxes=[],settings.get('preview_boxes')
            if not rows and not settings.get('raw'):raise ValueError('Phụ đề nằm ngoài video')
        elif review:
            log('Dùng phụ đề đã hiệu đính cho video này')
            headline,rows,audit,boxes=review
            if not hide:boxes=None
        else:
            # Studio passes a scene so a second translation can skip OCR and speech recognition.
            scene=settings.get('scene')
            if scene and scene.get('lines'):lines,boxes=scene['lines'],scene['boxes']
            else:
                boxes=[] if hide else None
                visual=scan(src,FF,duration,meta['size'][0]>meta['size'][1],log,boxes)
                spoken=transcribe(src,d,ff,log) if meta.get('audio_codec') else []
                lines=reconcile(visual,spoken,duration)
                if scene is not None:scene.update(lines=lines,boxes=boxes)
            notes=settings.get('notes') or ''
            people={}
            caption=d/'caption.txt'
            title=caption.read_text(encoding='utf8') if caption.exists() else ''
            headline,rows,audit=translate_scene(lines,title,log,fast,notes,people,duration)
            rows=pacing(rows,duration)
            audit=[(a,b,zh,alt,t,m) for (a,b,t),(_,_,zh,alt,_,m) in zip(rows,audit)]
            from editorial import polish
            headline,rows,audit=polish(rows,audit,headline,log,fast,notes)
            release()
            if scene is not None:scene['people']=people
        if not headline and rows:headline=textwrap.shorten(' '.join(t for a,b,t in rows),width=52,placeholder='…')
        if headline:(d/'headline.txt').write_text(headline.strip('~～ '),encoding='utf8')
        if not rows and not settings.get('raw'): raise ValueError('Không có đoạn thoại hợp lệ. Chọn Giữ nguyên nội dung để xuất không dịch.')
        if preview:
            # Studio shows the original line next to its translation.
            if settings.get('scene') is not None:settings['scene']['zh']=[x[2] for x in audit] if len(audit)==len(rows) else []
            return headline,rows,boxes
        from export_queue import allocate
        out=allocate(destination,filename or headline or time.strftime('%Y%m%d-%H%M%S'))
        save_report(out,audit)
        douyin_profile.originals(d,out,log)
        if 'douyin.com/' in s or bili_source.links(s):
            (out/'Nguon.txt').write_text(s,encoding='utf8')
        if settings.get('raw'):v='Giữ tiếng nhân vật'
        export(src,d,out,rows,voices[v],g,log,clean,boxes,dub,music,level,strip_music,overlay_title,settings)
        from editorial import cover
        log('Ảnh bìa • chọn khung hình')
        wide=meta['size'][0]>meta['size'][1]
        cover(out/'Viet.mp4',headline if overlay_title is None else overlay_title,wide,d,ff,flat_output(settings,wide))
        return out

def main(desktop=False):
    r=tk.Tk()
    r.studio3=desktop
    if (ROOT/'VietClip.ico').is_file():
        r.iconbitmap(str(ROOT/'VietClip.ico'))
    r.title('VietClip 2.0  •  Trung → Việt  |  Dịch ngữ cảnh + GPU')
    r.configure(bg='#f3f6fc')
    r.geometry('980x694')
    r.minsize(980,694)
    def label(t,y,size=11,color='#172842',bold=False):
        w=tk.Label(r,text=t,bg='#f3f6fc',fg=color,font=('Segoe UI',size,'bold' if bold else 'normal'))
        w.place(x=30,y=y)
        return w
    def button(t,x,y,w,fn,bg='#dce6f6',fg='#15335e'):
        b=tk.Button(r,text=t,command=fn,bg=bg,fg=fg,font=('Segoe UI',10,'bold'),relief='flat',cursor='hand2')
        b.place(x=x,y=y,width=w,height=38)
        return b
    import performance
    begin,finish=performance.panel(r)
    label('VietClip 2.0',20,23,'#164fc7',True)
    quality=tk.BooleanVar(value=True)
    tk.Checkbutton(r,text='Dịch theo ngữ cảnh và soát lại • Qwen 3.5  /  Bỏ chọn để dịch nhanh',variable=quality,bg='#f3f6fc',font=('Segoe UI',10,'bold')).place(x=29,y=72)
    label('Douyin, Bilibili hoặc video trên máy',114,11,bold=True)
    val=tk.StringVar()
    entry=tk.Entry(r,textvariable=val,font=('Segoe UI',11),relief='solid',bd=1)
    entry.place(x=32,y=146,width=373,height=38)
    def browse():
        p=filedialog.askopenfilename()
        if p: val.set(p)
    button('Chọn video',536,146,126,browse)
    label('Giọng đọc',205,bold=True)
    voice=ttk.Combobox(r,values=list(voices),state='readonly',font=('Segoe UI',11))
    voice.place(x=32,y=236,width=258,height=34)
    voice.current(len(voices)-1)
    import winsound
    audition=tempfile.TemporaryDirectory()
    def listen():
        preview.config(state='disabled')
        start.config(state='disabled')
        if voices[voice.get()]=='auto_cast':
            preview.config(state='normal');start.config(state='normal')
            return messagebox.showinfo('Phân vai','Giọng Nam Minh và Hoài My được chọn theo từng câu. Chọn từng giọng trong danh sách để nghe thử.')
        params=val.get(),voices[voice.get()],gain.get(),dub.get(),song.get(),level.get(),strip_music.get()
        threading.Thread(target=play_sample,args=params,daemon=True).start()
    def play_sample(source_path,choice,original_volume,voice_volume,song_path,music_volume,strip):
        from speaker import sample_path
        def log(msg):r.after(0,lambda:status.config(text=msg))

        winsound.PlaySound(None,0)
        folder=Path(audition.name)
        try:
            original=Path(source_path.strip().strip('"'))
            if not original.is_file() or not original_volume: original=None
            elif not next(imageio_ffmpeg.read_frames(str(original))).get('audio_codec'): original=None
            parts=[]
            args=[]
            if original and strip and music_volume:
                from separation import separate
                raw=separate(original,folder,FF,8,log)
                original=folder/'original.wav'
                ff(folder,'-f','f32le','-ar','44100','-ac','2','-i',str(raw),str(original))
            if choice in omni_engine.VOICES.values():
                omni_engine.render([(0,6,omni_engine.SAMPLE)],folder,choice,log)
                sample=folder/'omni0.wav'
            elif choice=='personal':
                sample=folder/'mine.wav'
                personal.render(personal.SAMPLE,sample)
            else:sample=sample_path(choice) if choice else None
            tracks=[(original,original_volume),(sample,voice_volume),(song_path,music_volume)]
            for path,vol in tracks:
                if path and vol:
                    args.extend(['-i',str(path)])
                    n=len(parts)
                    parts.append(f'[{n}:a]volume={vol/100}[v{n}]')
            if not parts:
                return messagebox.showinfo('VietClip','Chọn tệp video, giọng Việt hoặc bật nhạc để nghe thử.')
            graph=';'.join(parts)+';'+''.join(f'[v{i}]' for i in range(len(parts)))+f'amix=inputs={len(parts)}:normalize=0,alimiter=limit=0.94:level=false,afade=t=out:st=7.5:d=0.5'
            ff(folder,*args,'-filter_complex',graph,'-t','8','-ar','44100','-ac','2','preview.wav')
            log('Nghe thử • 8 giây')
            winsound.PlaySound(str(folder/'preview.wav'),winsound.SND_FILENAME|winsound.SND_ASYNC|winsound.SND_NODEFAULT)
        except Exception as exc:
            messagebox.showerror('VietClip','Không phát được mẫu. '+str(exc)[:160])
        finally:
            r.after(0,lambda:(preview.config(state='normal'),start.config(state='normal')))
    preview=button('▶ Nghe thử',300,234,115,listen)
    def select_voice(e):
        winsound.PlaySound(None,0)
        dub.config(state='normal' if voices[voice.get()] else 'disabled')
        preview.config(text='▶ Nghe thử')
    def use_profile(saved):
        voice.set(personal.LABEL if saved else 'Giữ tiếng nhân vật')
        select_voice(None)
    def manage():
        if str(start['state'])=='disabled': return
        winsound.PlaySound(None,0)
        personal.dialog(r,ff,use_profile)
    button('Giọng của tôi',485,26,178,manage)
    def open_gallery():
        if str(start['state'])=='disabled': return
        from gallery import show
        def choose_preset(label):
            voice.set(label)
            select_voice(None)
            status.config(text='Đã chọn '+label+' • Dán link rồi bấm Xuất')
        show(r,choose_preset)
    button('Top giọng Việt',289,26,182,open_gallery)
    def changed(e):
        if voice.get()==personal.LABEL and not personal.PROFILE.exists():
            voice.set('Giữ tiếng nhân vật')
            manage()
        select_voice(None)
    voice.bind('<<ComboboxSelected>>',changed)
    clean=tk.BooleanVar(value=True)
    hide=tk.BooleanVar(value=True)
    tk.Checkbutton(r,text='Xóa logo Douyin',variable=clean,bg='#f3f6fc',font=('Segoe UI',10)).place(x=32,y=410)
    tk.Checkbutton(r,text='Ẩn phụ đề Trung khi phát hiện',variable=hide,bg='#f3f6fc',font=('Segoe UI',10)).place(x=245,y=410)
    strip_music=tk.BooleanVar(value=True)
    tk.Checkbutton(r,text='Tự tách nhạc gốc khi thêm nhạc mới • Giữ tiếng nhân vật và hiệu ứng',
                   variable=strip_music,bg='#f3f6fc',font=('Segoe UI',10,'bold')).place(x=32,y=432)
    def volume(title,x,y,value):
        label(title,y,10,bold=True).place(x=x,y=y)
        bar=tk.Scale(r,from_=0,to=150,orient='horizontal',bg='#f3f6fc',highlightthickness=0)
        bar.place(x=x,y=y+22,width=215)
        bar.set(value)
        return bar
    gain=volume('Âm gốc (%)',440,205,100)
    dub=volume('Giọng Việt (%)',440,275,100)
    level=volume('Nhạc nền (%) • 0 để tắt',440,345,12)
    song=tk.StringVar(value=str(MUSIC))
    label('Nhạc nền',281,10,bold=True)
    track=label('Piano • Mèo tinh nghịch',306,10)
    def choose():
        path=filedialog.askopenfilename(filetypes=[('Âm thanh','*.mp3 *.wav *.aac *.flac *.m4a *.ogg')])
        if path:
            song.set(path)
            track.config(text=Path(path).name[:44])
    def reset():
        song.set(str(MUSIC))
        track.config(text='Piano • Mèo tinh nghịch')
    button('Chọn nhạc',32,345,160,choose)
    button('Nhạc mặc định',204,345,160,reset)
    select_voice(None)
    show_title=tk.BooleanVar(value=True)
    title_entry=ttk.Entry(r,font=('Segoe UI',10))
    title_entry.place(x=184,y=640,width=319,height=29)
    tk.Checkbutton(r,text='Hiện tiêu đề',variable=show_title,bg='#f3f6fc',
                   font=('Segoe UI',10,'bold'),command=lambda: title_entry.configure(
                       state='normal' if show_title.get() else 'disabled')).place(x=32,y=640)
    label('Để trống = tự động',650,9,'#536781').place(x=510,y=643)
    label('Dịch nhanh hoặc dự phòng qua Google • Giọng trực tuyến gửi lời tới Google hoặc Microsoft.',670,8,'#536781')
    def snapshot():
        winsound.PlaySound(None,0)
        options=(clean.get(),hide.get(),dub.get()/100,song.get(),level.get()/100,strip_music.get(),not quality.get(),
                 (title_entry.get().strip() or None) if show_title.get() else '')
        return (voice.get(),gain.get()/100),options
    from export_queue import attach
    start,status=attach(r,entry,val,button,label,OUT,snapshot,process,begin,finish,preview,performance)
    for i,(name,url) in enumerate(sites.items()):
        button(name,32+i*214,598,202,lambda u=url:webbrowser.open(u))
    if desktop:
        import desktop3
        desktop3.launch(r)
    r.mainloop()
    winsound.PlaySound(None,0)
    audition.cleanup()

if __name__=='__main__': main()








