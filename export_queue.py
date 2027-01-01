import douyin_profile,bili_source
import studio,time,os
import re, subprocess, threading, tkinter as tk
from tkinter import ttk, filedialog, simpledialog, messagebox
from pathlib import Path

def douyin_links(raw):
    links=[]
    for line in raw.splitlines():
        line=line.strip().strip('"')
        if re.match(r'^(?:[A-Za-z]:[\\/]|\\\\)',line):continue
        links.extend(bili_source.links(line))
        if re.fullmatch(r'[0-9]{19}',line):
            links.append('https://www.douyin.com/video/'+line)
            continue
        pattern=r'(?i)(?<![a-z0-9.])(?:https?[:/／：]*)?(?:[a-z0-9-]+\.)*douyin\.com(?:[a-z0-9_./?=&%+\-]+)'
        for m in re.finditer(pattern,line):
            token=m[0]
            code=re.search(r'(?i)(?:modal_id|aweme_id|video)[=/]*([0-9]{19})(?![0-9])',token)
            if code:
                links.append('https://www.douyin.com/video/'+code[1])
            elif re.search(r'(?i)douyin\.com/',token) and not re.search(r'(?i)(modal_id|aweme_id)=',token):
                links.append('https://'+re.sub(r'(?i)^https?[:/／：]*','',token))
    return list(dict.fromkeys(links))

def check_add(args):
    """Validate a request to add videos from an AI client. Returns the cleaned links."""
    from app import voices
    from urllib.parse import urlsplit
    urls=args.get('urls')
    if not isinstance(urls,list) or not 1<=len(urls)<=50:raise ValueError('Cần 1–50 link video.')
    normalized=[]
    for raw in urls:
        if not isinstance(raw,str) or len(raw)>2048:raise ValueError('Link không hợp lệ.')
        parsed=urlsplit(raw)
        if parsed.scheme!='https' or parsed.netloc not in ('www.douyin.com','douyin.com','v.douyin.com','m.douyin.com','bilibili.com','www.bilibili.com','m.bilibili.com','b23.tv','www.bilibili.tv','bilibili.tv'):
            raise ValueError('Chỉ nhận link HTTPS của Douyin hoặc Bilibili.')
        links=douyin_links(raw)
        if len(links)!=1 or not (bili_source.links(links[0]) or re.fullmatch(r'https://(?:www\.douyin\.com/video/\d{19}|v\.douyin\.com/[\w-]+/?)',links[0])):
            raise ValueError('Hãy gửi từng link video riêng biệt.')
        normalized.append(links[0])
    voice,title,notes=args.get('voice'),args.get('title'),args.get('notes')
    if voice is not None and voice not in voices:raise ValueError('Chọn giọng từ status.')
    if title is not None and (not isinstance(title,str) or len(title)>120 or any(ord(c)<32 for c in title)):
        raise ValueError('Tiêu đề tối đa 120 ký tự trên một dòng.')
    if notes is not None and (not isinstance(notes,str) or len(notes)>1500):raise ValueError('Ghi chú tối đa 1.500 ký tự.')
    return normalized

def safe(name):
    name=re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', name.strip())
    name=re.sub(r'(?i)\.mp4$', '', name).strip(' .')[:90].rstrip(' .')
    if re.match(r'(?i)^(con|prn|aux|nul|com\d|lpt\d)(\.|$)',name):
        name='_'+name
    return name or 'VietClip'

def allocate(parent,name):
    base=safe(name)
    for i in range(1,10000):
        folder=parent/(base if i==1 else f'{base} ({i})')
        try:
            folder.mkdir(parents=True)
            return folder
        except FileExistsError:
            continue
    raise FileExistsError('Quá nhiều tên trùng')

def rename(folder,name):
    for ext in ('.srt','.mp4'):
        src=folder/('Viet'+ext)
        if src.name!=name+ext and src.exists():
            src.rename(folder/(name+ext))
    return folder/(name+'.mp4')

def attach(r,entry,val,button,label,default,snapshot,process,begin,finish,preview,performance):
    settings=default.parent/'save-folder.txt'
    history=default.parent/'last-video.txt'
    def read(p,fallback):
        try: return Path(p.read_text(encoding='utf8'))
        except OSError: return fallback
    def save(p,value):
        try: p.write_text(str(value),encoding='utf8')
        except OSError: status.config(text='Không lưu được thiết lập cho lần sau')
    dest=read(settings,default)
    last=read(history,None)
    status=label('Sẵn sàng • Dán link rồi bấm Xuất để đặt tên',512,10)
    location=label('',545,9)
    def showpath():
        t=str(dest)
        location.config(text='Nơi lưu   '+(t if len(t)<78 else '…'+t[-75:]))
    showpath()
    def choose(parent=None):
        nonlocal dest
        path=filedialog.askdirectory(initialdir=str(dest if dest.exists() else default.parent),parent=parent or r)
        if path:
            dest=Path(path)
            save(settings,dest)
            showpath()
    win=tk.Toplevel(r)
    win.withdraw()
    win.title('VietClip 2.0    /    Quản lý video')
    win.geometry(f'{min(1210,r.winfo_screenwidth()-50)}x590')
    win.minsize(900,430)
    win.configure(bg='#f3f6fc')
    tk.Label(win,text='  Thư viện video     /     Hàng chờ & lịch sử',anchor='w',bg='#15335e',fg='white',font=('Segoe UI',15,'bold'),pady=12).pack(fill='x')
    style=ttk.Style(win)
    style.configure('Library.Treeview',rowheight=31,font=('Segoe UI',10))
    style.configure('Library.Treeview.Heading',font=('Segoe UI',10,'bold'))
    win.transient(r)
    win.protocol('WM_DELETE_WINDOW',win.withdraw)
    ttk.Label(win,text='Nhấp đúp để đổi tên hoặc xem lỗi. * Thời gian ước tính theo lần sửa cuối của MP4 cũ.',padding=12).pack(anchor='w')
    frame=ttk.Frame(win)
    frame.pack(fill='both',expand=True,padx=12)
    tree=ttk.Treeview(frame,style='Library.Treeview',columns=('name','state','when','folder','src'),show='headings',height=9,selectmode='browse')
    for col,title,width in [('name','Tên file MP4',185),('state','Trạng thái',105),('when','Thời gian xuất',185),('folder','Nơi lưu video',290),('src','Nguồn',190)]:
        tree.heading(col,text=title)
        tree.column(col,width=width,minwidth=width)
    scroll=ttk.Scrollbar(frame,command=tree.yview)
    tree.configure(yscrollcommand=scroll.set)
    scroll.pack(side='right',fill='y')
    horizontal=ttk.Scrollbar(frame,orient='horizontal',command=tree.xview)
    horizontal.pack(side='bottom',fill='x')
    tree.configure(xscrollcommand=horizontal.set)
    tree.pack(fill='both',expand=True)
    jobs={}
    db=default.parent/'library.json'
    if getattr(r,'studio3',False):
        prior=db
        db=default.parent/'library3.json'
        if prior.exists() and not db.exists():
            studio.write(db,studio.read(prior))
    render=None
    def persist():
        try:studio.write(db,list(jobs.values()))
        except OSError as e:status.config(text='Lỗi lưu hàng chờ • '+str(e)[:60])
    def row(j):
        path=j.get('path')
        stamp=j.get('exported_at')
        when=time.strftime('%d/%m/%Y %H:%M:%S',time.localtime(stamp)) if stamp else '—'
        if j.get('estimated'):when+=' *'
        folder=str(path.parent) if path else '—'
        if len(folder)>36:folder='…'+folder[-35:]
        return (j['name']+'.mp4',j['state'],when,folder,j['src'])
    def insert(j):
        import uuid
        j.setdefault('uid',uuid.uuid4().hex)
        if j.get('path') and not j.get('exported_at'):
            try:j.update(exported_at=j['path'].stat().st_mtime,estimated=True)
            except OSError:pass
        key=tree.insert('','end')
        j['id']=key
        jobs[key]=j
        return key
    running=False
    def selected():
        return jobs.get(tree.focus())
    full=tk.StringVar()
    def update_path(event=None):
        path=(selected() or {}).get('path')
        full.set(str(path) if path else '')
        copy_path.config(state='normal' if path else 'disabled')
        address.xview_moveto(1)
    def copy():
        if full.get():
            r.clipboard_clear()
            r.clipboard_append(full.get())
    detail=ttk.Frame(win)
    detail.pack(fill='x',padx=12,pady=4) 
    ttk.Label(detail,text='Đường dẫn MP4').pack(side='left',padx=5)
    address=ttk.Entry(detail,textvariable=full,state='readonly')
    address.pack(side='left',fill='x',expand=True,padx=5)
    copy_path=ttk.Button(detail,text='Sao chép đường dẫn',command=copy,state='disabled')
    copy_path.pack(side='right')
    tree.bind('<<TreeviewSelect>>',update_path)
    def draw(j):
        update_path()
        persist()
        tree.tag_configure('Đã xuất',foreground='#087455')
        tree.tag_configure('Lỗi',foreground='#af2632')
        tree.tag_configure('Đang xuất',background='#d8eaff')
        tree.item(j['id'],tags=(j['state'],),values=row(j))
        queue.config(text=f"Hàng chờ ({sum(x['state']=='Chờ' for x in jobs.values())})")
    def edit(event=None):
        j=selected()
        if not j or j['state'] in ('Đang xuất','Tạm dừng'): return
        if j['state']=='Lỗi':
            messagebox.showinfo('Chi tiết lỗi',j['error'],parent=win)
            return
        name=simpledialog.askstring('Đổi tên file','Tên video',initialvalue=j['name'],parent=win)
        if not name or j['state'] in ('Đang xuất','Tạm dừng'): return
        try:rename_job(j,name)
        except (OSError,ValueError) as e:return messagebox.showerror('Đổi tên',str(e),parent=win)
    def rename_job(j,name):
        nonlocal last
        name=safe(name)
        if j['state']=='Đã xuất':
            old=j['path']
            if not old.is_file():raise ValueError('File đã được di chuyển hoặc xóa.')
            if len(editor('files',j['uid']))>1:raise ValueError('Video đã chia phần cần giữ tên để lịch đăng nhận đủ các phần.')
            if hasattr(r,'ui') and r.ui.channels.waiting(old):raise ValueError('Video đang có lịch đăng. Hủy lịch trước khi đổi tên.')
            target=old.with_name(name+'.mp4')
            if target!=old and target.exists(): raise FileExistsError('Tên đã tồn tại')
            sub=old.with_suffix('.srt')
            newsub=target.with_suffix('.srt')
            if sub!=newsub and newsub.exists(): raise FileExistsError('Trùng tên phụ đề')
            old.rename(target)
            try:
                if sub.exists(): sub.rename(newsub)
            except OSError:
                target.rename(old)
                raise
            j['path']=target
            if last==old:
                last=target
                save(history,last)
        j['auto']=False
        j['name']=name
        draw(j)
    tree.bind('<Double-1>',edit)
    def remove(j=None):
        j=j or selected()
        if j and j['state'] not in ('Đang xuất','Tạm dừng'):
            tree.delete(j['id'])
            del jobs[j['id']]
            update_path()
            persist()
            if jobs: draw(next(iter(jobs.values())))
            else: queue.config(text='Hàng chờ (0)')
    displayed=['']
    val.trace_add('write',lambda *_:displayed.__setitem__(0,''))
    def add(raw):
        if raw and raw==displayed[0]:
            val.set('')
            return True
        raw=raw.strip().strip('"')
        if douyin_profile.profile(raw) and 'modal_id=' not in raw and len(raw.splitlines())==1:
            open_profile()
            return False
        links=douyin_links(raw)
        if not links and raw:
            if len(raw)>250 or not Path(raw).is_file():
                status.config(text='Dán link video Douyin, Bilibili hoặc chọn video trên máy.')
                return False
            links=[raw]
        for src in links:
            match=next((x for x in jobs.values() if studio.identity(x['src'])==studio.identity(src) and x['state'] in ('Chờ','Đang xuất','Tạm dừng','Đã xuất')),None)
            if match:
                tree.selection_set(match['id'])
                tree.focus(match['id'])
                tree.see(match['id'])
                if match['state']!='Đã xuất' or not messagebox.askyesno('Trùng video','Đã xuất video này. Tạo thêm một bản?',parent=r):continue
            key=insert(dict(src=src,name='Tự đặt theo nội dung',auto=True,state='Chờ'))
            draw(jobs[key])
            tree.selection_set(key)
            tree.focus(key)
            tree.see(key)
        val.set('')
        return True
    def show():
        if not add(val.get()): return
        win.deiconify()
        win.lift()
    def paste(event=None):
        try:
            raw=r.clipboard_get().strip()
        except tk.TclError:
            raw=''
        if not raw:
            status.config(text='Chưa đọc được nội dung sao chép. Hãy sao chép link rồi thử lại.')
            return 'break'
        if douyin_profile.profile(raw) and 'modal_id=' not in raw and len(raw.splitlines())==1:
            val.set(raw)
            status.config(text='Trang cá nhân • Bấm Quét trang cá nhân')
            return 'break'
        links=douyin_links(raw)
        if links:
            before=len(jobs)
            add(raw)
            count=len(jobs)-before
            val.set(links[-1])
            displayed[0]=links[-1]
            if not running:
                status.config(text=(f'Đã thêm {count} video vào hàng chờ • Bấm Xuất để bắt đầu' if count else 'Link đã có trong thư viện • Không thêm bản trùng'))
        else:
            val.set(raw)
            if not running:status.config(text='Đã dán nội dung • Kiểm tra link Douyin, Bilibili hoặc đường dẫn video')
        entry.focus_set()
        entry.selection_range(0,'end')
        entry.icursor('end')
        entry.xview(0)
        return 'break'
    button('Dán nhanh',414,146,113,paste,'#164fc7','white')
    for sequence in ('<<Paste>>','<Control-v>','<Control-V>'):
        entry.bind(sequence,paste)
    def shortcut(event):
        if event.widget is not entry and not isinstance(event.widget,(tk.Entry,ttk.Entry,tk.Text)):
            return paste(event)
    r.bind('<Control-v>',shortcut,add='+')
    r.bind('<Control-V>',shortcut,add='+')
    entry.focus_set()
    def reveal(path):
        if path and path.is_file():
            subprocess.Popen(f'explorer.exe /select,"{path}"')
        else: messagebox.showinfo('Thành phẩm','Chưa có file MP4 hoặc file đã được di chuyển.',parent=r)
    progress=ttk.Progressbar(r)
    progress.place(x=32,y=583,width=205,height=8)
    eta=label('0%',565,9)
    meter=ttk.Progressbar(win)
    meter.pack(fill='x',padx=12,pady=6)
    info=ttk.Label(win,text='Chọn một video để xem, đổi tên hoặc lên lịch đăng.')
    info.pack(anchor='w',padx=12)
    pct=0
    def log(msg):
        nonlocal pct
        pct=max(pct,studio.percent(msg))
        progress['value']=meter['value']=pct
        secs=int((time.monotonic()-since)*(100-pct)/max(1,pct))
        t=f'{pct}%   •   còn khoảng {secs//60}:{secs%60:02}' if pct>=5 else f'{pct}%   •   đang ước tính'
        eta.config(text=t)
        status.config(text=msg[:76])
        info.config(text=t+'     '+msg[:75])
    def pause():
        nonlocal since,paused_at
        if not running or not render:return
        render.pause()
        if render.paused:
            paused_at=time.monotonic()
            current['state']='Tạm dừng'
            eta.config(text=f'{pct}%   •   Tạm dừng')
        else:
            since+=time.monotonic()-paused_at
            current['state']='Đang xuất'
        for w in pauses:w.config(text='Tiếp tục' if render.paused else 'Tạm dừng')
        draw(current)
    def cancel():
        if running and render and messagebox.askyesno('Hủy video','Hủy video này và chuyển sang video kế tiếp?',parent=r):
            render.cancel()
    def close():
        if hasattr(r,'ui') and r.ui.channels.busy:
            messagebox.showwarning('VietClip','Đang gửi video lên kênh. Đợi tải xong trước khi thoát.',parent=r)
            return
        if running and render:
            if not messagebox.askyesno('Đóng VietClip','Dừng xuất? Video dang dở sẽ trở về hàng chờ và chạy lại từ đầu.',parent=r):return
            render.cancel()
        api.stop()
        persist()
        r.destroy()
    r.vcclose=close
    r.protocol('WM_DELETE_WINDOW',close)
    since=paused_at=0
    current=None
    batch=None
    def advance():
        nonlocal batch
        nonlocal running,render,since,current,pct
        j=next((x for x in jobs.values() if x['state']=='Chờ' and (batch is None or x['id'] in batch)),None)
        if not j:
            batch=None
            running=False
            start.config(state='normal')
            preview.config(state='normal')
            finish()
            errors=sum(x['state']=='Lỗi' for x in jobs.values())
            status.config(text=f'Hết hàng chờ • {errors} lỗi • Nhấp đúp dòng lỗi để xem chi tiết' if errors else 'Đã xuất xong • Mở thành phẩm để xem file MP4')
            return
        since=time.monotonic()
        current=j
        pct=0
        log('Chuẩn bị video…')
        running=True
        start.config(state='disabled')
        preview.config(state='disabled')
        j['state']='Đang xuất'
        draw(j)
        n=begin()
        args,opts=j.get('config') or snapshot()
        parent=dest
        def done(path,error):
            nonlocal last,render
            render=None
            for w in pauses:w.config(text='Tạm dừng')
            if error:
                j.update(state='Đã hủy' if error=='Đã hủy' else 'Lỗi',error=error)
                info.config(text=error[:95]);eta.config(text=j['state'])
            else:
                j.update(state='Đã xuất',path=path,name=path.stem,exported_at=time.time(),estimated=False)
                progress['value']=meter['value']=100
                eta.config(text='100%   •   Hoàn tất')
                info.config(text='Đã lưu   '+str(path)[-95:])
                last=path
                save(history,last)
            draw(j)
            if selected() is j:show_cover(None)
            advance()
        try:
            render=studio.Render(r,log,done,[j['src'],args,opts,parent,None if j.get('auto') else j['name'],n])
        except OSError as exc:r.after(0,done,None,str(exc))
    def run():
        if running or not add(val.get()): return
        if not any(j['state']=='Chờ' for j in jobs.values()):
            return messagebox.showinfo('Hàng chờ','Hãy thêm video trước khi bắt đầu.',parent=win)
        for item in jobs.values():
            if item['state']=='Chờ':item.setdefault('config',snapshot())
        persist()
        advance()
    def studio_config():
        """What was last chosen in Studio, or None when it was never used."""
        ui=getattr(r,'ui',None)
        return ui.saved() if ui else None
    def import_profile(links,immediate,studio_first=False):
        nonlocal batch
        if running:
            return messagebox.showinfo('VietClip','Hãy đợi lượt xuất hiện tại kết thúc rồi quét lại.',parent=r)
        known={studio.identity(j['src']) for j in jobs.values() if j['state'] not in ('Lỗi','Đã hủy')}
        added=[]
        config=(studio_config() if studio_first else None) or (snapshot() if immediate else None)
        for src in links:
            uid=studio.identity(src)
            if uid in known:continue
            known.add(uid)
            j=dict(src=src,name=('Bili ' if bili_source.links(src) else 'Douyin ')+src.rsplit('/',1)[-1],auto=True,state='Chờ')
            if config:j['config']=config
            key=insert(j)
            added.append(key)
            tree.item(key,values=row(j),tags=('Chờ',))
        val.set('')
        status.config(text=f'Thêm {len(added)} video • Bỏ qua {len(links)-len(added)} video trùng')
        if not added:
            return messagebox.showinfo('VietClip','Các video tìm thấy đều có trong thư viện.',parent=r)
        draw(jobs[added[-1]])
        win.deiconify()
        win.lift()
        tree.selection_set(added[0])
        tree.focus(added[0])
        tree.see(added[0])
        if immediate:
            batch=set(added)
            advance()
    def open_profile():
        if running:return messagebox.showinfo('VietClip','Đang xuất video. Hãy quét sau khi xuất xong.',parent=r)
        douyin_profile.dialog(r,val.get(),import_profile)
    ttk.Button(r,text='Quét trang cá nhân',command=open_profile).place(x=488,y=107,width=174,height=32)
    def retry():
        j=selected()
        if j and j['state'] in ('Lỗi','Đã hủy'):
            # Studio jobs carry their own settings. Others pick up the current window options.
            last=(j.get('config') or [None,[None]])[1][-1]
            if not (isinstance(last,dict) and (last.get('studio') or last.get('notes'))):j.pop('config',None)
            j['state']='Chờ'
            draw(j)
    side=tk.Frame(frame,bg='#e6edf8',width=165)
    side.pack(side='right',fill='y',before=scroll)
    side.pack_propagate(False)
    art=tk.Label(side,text='Chọn video',bg='#e6edf8',fg='#365277')
    art.pack(pady=8)
    def show_cover(event):
        path=(selected() or {}).get('path')
        art.configure(image='',text='Chưa có ảnh bìa')
        if not path:return
        try:
            from PIL import Image,ImageTk
            cover=next(x for x in [path.parent/'Thumbnail.jpg',path.parent/'Thumbnail.png'] if x.exists())
            with Image.open(cover) as im:
                im.thumbnail((148,262))
                art.photo=ImageTk.PhotoImage(im,master=win)
            art.config(image=art.photo,text='')
        except (OSError,StopIteration,ImportError):pass
    tree.bind('<<TreeviewSelect>>',show_cover,add='+')
    def preview_video():
        path=(selected() or {}).get('path')
        if path and path.is_file():os.startfile(path)
        else:messagebox.showinfo('Xem trước','Chọn một video đã xuất.',parent=win)
    art.bind('<Button-1>',lambda event:preview_video())
    def publish():
        path=(selected() or {}).get('path')
        if path and path.is_file():
            import publishing
            publishing.dialog(win,path)
        else:messagebox.showinfo('Lịch đăng','Chọn một video đã xuất.',parent=win)
    tools=ttk.Frame(win,padding=8)
    tools.pack(fill='x')
    pauses=[ttk.Button(tools,text='Tạm dừng',command=pause)]
    pauses[0].pack(side='left')
    for name,fn in [('Hủy video',cancel),('Xem trước',preview_video),('Đăng / Lên lịch',publish),('Ẩn cửa sổ',win.withdraw)]:
        ttk.Button(tools,text=name,command=fn).pack(side='left',padx=4)
    pauses.append(ttk.Button(r,text='Tạm dừng',command=pause))
    pauses[-1].place(x=260,y=566,width=110,height=27)
    ttk.Button(r,text='Hủy video',command=cancel).place(x=380,y=566,width=100,height=27)
    ttk.Button(r,text='Thư viện / Lịch sử',command=show).place(x=490,y=566,width=172,height=27)
    bottom=ttk.Frame(win,padding=10)
    bottom.pack(fill='x')
    for text,fn in [('Đổi tên',edit),('Bỏ khỏi danh sách',remove),('Chờ lại',retry),('Mở file',lambda:reveal((selected() or {}).get('path'))),('Nơi lưu',choose)]:
        ttk.Button(bottom,text=text,command=fn).pack(side='left',padx=2)
    start=ttk.Button(bottom,text='Bắt đầu xuất',command=run)
    start.pack(side='right')
    button('Xuất / Bắt đầu',32,465,166,show,'#164fc7','white')
    queue=button('Hàng chờ (0)',206,465,143,show)
    button('Chọn nơi lưu',357,465,138,choose)
    button('Mở thành phẩm',503,465,159,lambda:reveal(last))
    if not db.exists():
        for path in sorted(default.glob('*/*.mp4'),key=lambda p:p.stat().st_mtime):
            origin=path.parent/'Nguon.txt'
            src=origin.read_text(encoding='utf-8-sig',errors='replace').strip() if origin.exists() else str(path)
            insert(dict(src=src,name=path.stem,state='Đã xuất',path=path))
    for item in studio.read(db):insert(item)
    if jobs:
        for item in jobs.values():
            tree.item(item['id'],values=row(item),tags=(item['state'],))
        draw(item)
        tree.focus(item['id']);tree.selection_set(item['id']);tree.see(item['id'])
        status.config(text='Đã khôi phục thư viện • Bấm Xuất để chạy hàng chờ')
    import ai_local
    def dispatch(action,args):
        nonlocal batch
        from app import voices
        if action=='status':
            offset=args.get('offset',0)
            if type(offset)!=int or offset<0:raise ValueError('offset không hợp lệ')
            items=list(reversed(jobs.values()))
            return dict(running=running,progress=pct if running else None,
                        current=current['uid'] if running else None,total=len(items),
                        voices=list(voices),jobs=[dict(id=j['uid'],name=j['name'],state=j['state'])
                        for j in items[offset:offset+50]])
        if action in ('pause','resume'):
            if not running or not render:raise ValueError('Không có video đang xuất.')
            if render.paused!=(action=='pause'):pause()
            return dict(paused=render.paused)
        if running:raise ValueError('Đang xuất video. Chờ lượt xuất kết thúc.')
        if action=='profile':
            url=douyin_profile.profile(args.get('url',''))
            if not url:raise ValueError('Cần link trang cá nhân đầy đủ.')
            douyin_profile.dialog(r,url,lambda links,now:import_profile(links,now,True))
            return dict(message='Đã mở cửa sổ. Người dùng bấm Quét toàn trang trong VietClip.')
        if action=='add':
            normalized=check_add(args)
            urls,voice,title=args['urls'],args.get('voice'),args.get('title')
            (default_voice,gain),options=studio_config() or snapshot()
            extra=dict(options[8]) if len(options)>8 else {}
            options=list(options[:8])
            if title is not None:options[7]=title.strip()
            if args.get('notes'):extra['notes']=args['notes'].strip()
            # Asking for a voice means the video should be translated.
            if voice and extra.get('raw'):
                extra.update(raw=False,subs=True)
                options[1]=True
            if extra:options.append(extra)
            config=((voice or default_voice,gain),options)
            known={studio.identity(x['src']) for x in jobs.values() if x['state'] not in ('Lỗi','Đã hủy')}
            ids=[]
            for src in normalized:
                ident=studio.identity(src)
                if ident in known:continue
                known.add(ident)
                item=dict(src=src,name='AI • '+src.rsplit('/',1)[-1][:45],auto=True,state='Chờ',config=config)
                key=insert(item)
                tree.item(key,values=row(item),tags=('Chờ',))
                ids.append(item['uid'])
            if ids:draw(item)
            status.config(text=f'AI • Đã thêm {len(ids)} video vào hàng chờ')
            return dict(ids=ids,skipped=len(urls)-len(ids))
        if action=='export':
            ids=args.get('ids')
            if not isinstance(ids,list) or not 1<=len(ids)<=50 or not all(isinstance(x,str) for x in ids):
                raise ValueError('Cần danh sách mã video.')
            selected_ids={k for k,j in jobs.items() if j['uid'] in ids and j['state']=='Chờ'}
            if len(selected_ids)!=len(set(ids)):raise ValueError('Chỉ xuất video có trạng thái Chờ.')
            batch=selected_ids
            advance()
            return dict(started=len(selected_ids))
        raise ValueError('Lệnh không được hỗ trợ.')

    api=ai_local.LocalAPI(r,dispatch)
    r.vietclip_api=api
    from ai_access import Panel
    r.vietclip_panel=Panel(r,api,status)
    def editor(action, data=None):
        nonlocal batch
        if action=='state':
            return dict(folder=str(dest),running=running,progress=pct if running else 0,
                message=status.cget('text'),jobs=[dict(uid=j['uid'],name=j['name'],state=j['state'],
                error=j.get('error','') if j['state']=='Lỗi' else '',ready=bool(j.get('path')),
                folder=str(j['path'].parent) if j.get('path') else '',
                spare=bool(j.get('path')) and (j['path'].parent/'Cau doi giong.txt').is_file())
                for j in reversed(list(jobs.values()))])
        if action=='files':
            j=next((j for j in jobs.values() if j['uid']==data),None)
            if not j or not j.get('path') or not j['path'].is_file():raise ValueError('Không tìm thấy video đã xuất')
            p=j['path']
            return [p]+[v for v in sorted(p.parent.glob('*.mp4')) if v!=p and v.stem in (p.stem[:-2]+'02',p.stem[:-2]+'03') and p.stem.endswith(' - 01')]
        if action=='folder':choose(data);return str(dest)
        if action=='legacy':
            r.deiconify();r.lift();return
        if action=='profile':return dispatch('profile',dict(url=data))
        if action=='show':reveal(editor('files',data)[0]);return
        if action=='openfolder':
            dest.mkdir(parents=True,exist_ok=True)
            os.startfile(dest);return
        if action=='open':os.startfile(editor('files',data)[0]);return
        if action in ('rename','remove'):
            j=next((j for j in jobs.values() if j['uid']==data['uid']),None)
            if not j:raise ValueError('Video không còn trong thư viện.')
            if j['state'] in ('Đang xuất','Tạm dừng'):raise ValueError('Đợi video xuất xong.')
            if action=='remove':remove(j);return
            if not str(data.get('name') or '').strip():raise ValueError('Nhập tên video.')
            rename_job(j,data['name']);return
        if action=='pause':pause();return
        if action=='cancel':cancel();return
        if action=='start':
            if running:raise ValueError('Đang xuất video')
            selected=[j for j in jobs.values() if j['uid'] in data and j['state'] in ('Chờ','Lỗi','Đã hủy')]
            if not selected:raise ValueError('Không có video chờ')
            for j in selected:
                j['state']='Chờ'
                if not j.get('config'):j['config']=studio_config() or snapshot()
            batch={j['id'] for j in selected}
            persist()
            advance()
            return
        if action=='add':
            if running:raise ValueError('Đang xuất. Đợi lượt này hoàn tất trước khi thêm video.')
            new=[]
            for src,config,name in data['items']:
                j=dict(src=src,name=name,auto=True,state='Chờ',config=config)
                key=insert(j)
                tree.item(key,values=row(j),tags=('Chờ',))
                new.append(j['uid'])
            if new:
                draw(j)
                if data['now']:editor('start',new)
            return new
        raise ValueError('Không hỗ trợ thao tác này')
    r.editor3=editor
    return start,status

