"""Local connection approval and minimal activity records for VietClip."""
from pathlib import Path
import json, sqlite3, time, tkinter as tk
from tkinter import ttk, messagebox

ACTIONS={'status':'Xem hàng chờ','add':'Thêm video','export':'Bắt đầu xuất',
         'pause':'Tạm dừng','resume':'Tiếp tục','profile':'Mở trang cá nhân',
         'schedule':'Hẹn giờ xuất','schedules':'Xem lịch','cancel':'Hủy hẹn giờ xuất',
         'post':'Đặt lịch đăng','unpost':'Hủy lịch đăng'}
# These reach the user's channels, so they need a separate permission.
PUBLISH=('post','unpost')
BLUE='#2255c9'
INK='#142c4a'
MUTED='#516780'
PAPER='#f1f5fb'
GREEN='#087458'
RED='#ac3044'

def label(parent,text,size=10,color=INK,bold=False,**kw):
    return tk.Label(parent,text=text,fg=color,bg=parent['bg'],font=('Segoe UI',size,'bold' if bold else 'normal'),**kw)

def button(parent,text,fn,bg=BLUE,fg='white'):
    return tk.Button(parent,text=text,command=fn,bg=bg,fg=fg,activebackground=bg,
                     activeforeground=fg,relief='flat',bd=0,padx=14,pady=7,
                     cursor='hand2',font=('Segoe UI',10,'bold'))

class Access:
    def __init__(self,root,path):
        self.root=root
        self.path=Path(path)
        self.clients={}
        self.pending=None
        self.changed=lambda:None
        self.db=None

    def connect(self):
        if self.db is None:
            self.path.parent.mkdir(parents=True,exist_ok=True)
            db=sqlite3.connect(self.path,timeout=1)
            with db:
                db.execute('CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY AUTOINCREMENT, stamp TEXT, client TEXT, action TEXT, result TEXT)')
            self.db=db
        return self.db

    def record(self,name,action,result):
        db=self.connect()
        with db:
            key=db.execute('INSERT INTO events(stamp,client,action,result) VALUES(?,?,?,?)',
                (time.strftime('%Y-%m-%d %H:%M:%S'),name,action,result)).lastrowid
            db.execute('DELETE FROM events WHERE id<=?',(key-1000,))
        self.changed()
        return key

    def finish(self,key,result):
        db=self.connect()
        with db:db.execute('UPDATE events SET result=? WHERE id=?',(result,key))
        self.changed()

    def trusted(self):
        try:data=json.loads(self.path.with_name('ai-trusted.json').read_text('utf8'))
        except (OSError,ValueError):return {}
        return data if isinstance(data,dict) else {}

    def remember(self,key,entry):
        data=self.trusted()
        data.pop(key,None)
        if entry:data[key]=entry
        file=self.path.with_name('ai-trusted.json')
        tmp=file.with_suffix('.tmp')
        tmp.write_text(json.dumps(data,ensure_ascii=False),'utf8')
        tmp.replace(file)

    def restore(self):
        """Bring back clients the user chose to remember."""
        for key,i in self.trusted().items():
            self.clients[key]=dict(name=i['name'],state='Đã cấp quyền',saved=True,publish=bool(i.get('publish')))
        self.changed()

    def revoke(self,key):
        if key not in self.clients:return
        info=self.clients[key]
        info['state']='Đã thu hồi'
        if info.pop('saved',False):self.remember(key,None)
        self.changed()
        self.record(info['name'],'Thu hồi quyền','Đã chặn')

    def reset(self):
        if self.pending is not None:self.pending.destroy()
        self.clients.clear()
        self.changed()

    def approve(self,name,action,seconds):
        w=self.pending=tk.Toplevel(self.root,bg='white')
        w.title('VietClip  •  Yêu cầu kết nối')
        w.resizable(False,False)
        if self.root.state()=='normal':w.transient(self.root)
        else:w.attributes('-topmost',True)
        w.protocol('WM_DELETE_WINDOW',w.destroy)
        answer=[None]
        save=tk.BooleanVar(w)
        publish=tk.BooleanVar(w)
        def allow():
            answer[0]=dict(save=save.get(),publish=publish.get())
            w.destroy()
        top=tk.Frame(w,bg=INK)
        top.pack(fill='x')
        label(top,'Cho phép kết nối với VietClip?',15,'white',True).pack(anchor='w',padx=22,pady=15)
        body=tk.Frame(w,bg='white',padx=22,pady=16)
        body.pack(fill='x')
        label(body,name,13,BLUE,True).pack(anchor='w')
        label(body,'Lệnh đầu tiên  •  '+action,11,INK,True).pack(anchor='w',pady=(6,12))
        label(body,'Nếu đồng ý, kết nối này được xem hàng chờ, thêm video, hẹn giờ xuất, mở cửa sổ quét và điều khiển xuất cho đến khi bạn thu hồi hoặc tắt API.',wraplength=430,justify='left').pack(anchor='w')
        label(body,'Tên do ứng dụng tự khai báo. Chỉ cho phép nếu bạn vừa yêu cầu kết nối.',10,RED,True,wraplength=430,justify='left').pack(anchor='w',pady=12)
        for text,var in [('Ghi nhớ kết nối này để dùng từ xa, không hỏi lại',save),
                         ('Cho phép đặt và hủy lịch đăng lên kênh đã liên kết',publish)]:
            tk.Checkbutton(body,text=text,variable=var,bg='white',fg=INK,activebackground='white',
                           font=('Segoe UI',10),anchor='w').pack(fill='x')
        bar=tk.Frame(body,bg='white')
        bar.pack(fill='x',pady=(12,0))
        button(bar,'Cho phép phiên này',allow).pack(side='right')
        deny=button(bar,'Từ chối',w.destroy,PAPER,INK)
        deny.pack(side='right',padx=8)
        w.bind('<Escape>',lambda e:w.destroy())
        remaining=label(bar,'',9,MUTED)
        remaining.pack(side='left')
        end=time.monotonic()+seconds
        def tick():
            remaining.configure(text=f'Tự từ chối sau {max(0,int(end-time.monotonic()+.99))}s')
            w.after(1000,tick)
        tick()
        w.update_idletasks()
        w.lift()
        deny.focus_set()
        timer=self.root.after(max(1,int(seconds*1000)),w.destroy)
        try:self.root.wait_window(w)
        finally:
            self.pending=None
            try:self.root.after_cancel(timer)
            except tk.TclError:pass
        return answer[0]

    def execute(self,key,client,action,args,deadline,active,dispatch):
        if action not in ACTIONS:return 404,dict(error='Lệnh không hỗ trợ.')
        title=ACTIONS[action]
        info=self.clients.get(key)
        if info is None:
            name=client+' · '+key[:8].upper()
            if len(self.clients)>=100:return 429,dict(error='Đã đạt giới hạn kết nối trong phiên.')
            self.record(name,'Yêu cầu kết nối',title)
            ok=self.approve(name,title,min(40,deadline-time.monotonic()))
            if not active() or time.monotonic()>=deadline:
                self.record(name,title,'Đã hủy')
                return 403,dict(error='Phiên đã kết thúc.')
            info=self.clients[key]=dict(name=name,state='Đã cấp quyền' if ok else 'Đã từ chối',
                saved=bool(ok and ok['save']),publish=bool(ok and ok['publish']))
            if info['saved']:self.remember(key,dict(name=name,publish=info['publish']))
            self.record(name,'Cấp quyền',info['state'])
        name=info['name']
        if info['state']!='Đã cấp quyền':
            self.record(name,title,'Bị chặn')
            return 403,dict(error='Kết nối bị từ chối hoặc đã bị thu hồi. Hãy kết nối lại để xin quyền mới.')
        if action in PUBLISH and not info.get('publish'):
            self.record(name,title,'Bị chặn')
            return 403,dict(error='Kết nối chưa có quyền đăng. Thu hồi trong VietClip, kết nối lại và đánh dấu quyền đặt lịch đăng.')
        row=self.record(name,title,'Đang xử lý')
        try:
            result=dispatch(action,args)
        except Exception:
            self.finish(row,'Lỗi')
            raise
        detail='Thành công'
        if action=='add':detail=f"Thêm {len(result['ids'])} • Trùng {result['skipped']}"
        if action=='export':detail=f"Đã gửi lệnh • {result['started']} video"
        self.finish(row,detail)
        return 200,result

class Panel:
    def __init__(self,root,api,status):
        self.root,self.api,self.status=root,api,status
        self.access=api.access
        self.win=None
        self.launch=button(root,'Quản lý AI',self.open,INK)
        self.launch.place(x=357,y=107,width=122,height=32)
        self.access.changed=self.refresh

    def toggle(self):
        try:
            if self.api.server:
                self.api.stop()
                self.status.config(text='AI đã tắt • Các lượt xuất đã bắt đầu vẫn tiếp tục')
            else:
                self.api.start()
                self.status.config(text='AI đang bật • Mỗi kết nối mới cần được bạn duyệt')
        except (OSError,sqlite3.Error) as exc:
            messagebox.showerror('Quản lý AI',str(exc),parent=self.win)
        self.refresh()

    def open(self):
        if self.win and self.win.winfo_exists():
            self.win.deiconify()
            self.win.lift()
            return
        w=self.win=tk.Toplevel(self.root,bg=PAPER)
        w.title('VietClip  •  Quản lý AI')
        w.geometry('920x575')
        w.minsize(805,480)
        w.transient(self.root)
        top=tk.Frame(w,bg=INK,padx=24,pady=18)
        top.pack(fill='x')
        self.toggle_btn=button(top,'Bật API',self.toggle)
        self.toggle_btn.pack(side='right',padx=(16,0))
        self.badge=label(top,'',11,'white',True)
        self.badge.pack(side='right')
        label(top,'Quản lý AI',18,'white',True).pack(anchor='w')
        label(top,'VietClip   /   Điều khiển trên máy này',10,'#bcd5f7').pack(anchor='w')
        content=tk.Frame(w,bg=PAPER,padx=20,pady=14)
        content.pack(fill='both',expand=True)
        self.summary=label(content,'',10,MUTED)
        self.summary.pack(anchor='w',pady=(0,10))
        style=ttk.Style(w)
        style.configure('AI.Treeview',font=('Segoe UI',10),rowheight=34,background='white',foreground=INK)
        style.configure('AI.Treeview.Heading',font=('Segoe UI',10,'bold'))
        tabs=ttk.Notebook(content)
        tabs.pack(fill='both',expand=True)
        def page(text,cols):
            box=tk.Frame(tabs,bg='white',padx=14,pady=12)
            tabs.add(box,text='    '+text+'    ')
            bottom=tk.Frame(box,bg='white')
            bottom.pack(side='bottom',fill='x',pady=(10,0))
            scroll=ttk.Scrollbar(box)
            scroll.pack(side='right',fill='y')
            tree=ttk.Treeview(box,style='AI.Treeview',columns=list(range(len(cols))),show='headings',
                              selectmode='browse',yscrollcommand=scroll.set)
            for i,(name,width) in enumerate(cols):
                tree.heading(i,text=name,anchor='w')
                tree.column(i,width=width,minwidth=80,anchor='w')
            scroll.configure(command=tree.yview)
            tree.pack(fill='both',expand=True)
            tree.tag_configure('ok',foreground=GREEN)
            tree.tag_configure('bad',foreground=RED)
            tree.tag_configure('muted',foreground=MUTED)
            return tree,bottom
        self.people,bar=page('Kết nối',[('Ứng dụng và mã kết nối',300),('Quyền truy cập',200)])
        self.revoke_btn=button(bar,'Thu hồi quyền',self.revoke,RED)
        self.revoke_btn.pack(side='right')
        label(bar,'Thu hồi chặn lệnh mới. Video đã bắt đầu xuất vẫn tiếp tục.',10,MUTED).pack(side='left')
        self.people.bind('<<TreeviewSelect>>',lambda e:self.select())
        self.history,bar=page('Lịch sử lệnh',[('Thời gian',166),('Kết nối',205),('Thao tác',155),('Kết quả',176)])
        label(bar,'Lưu 1.000 sự kiện gần nhất trên máy. Không ghi khóa hoặc nội dung video.',10,MUTED).pack(side='left')
        button(bar,'Làm mới',self.refresh,PAPER,BLUE).pack(side='right')
        self.refresh()

    def select(self):
        sel=self.people.selection()
        valid=sel and self.access.clients.get(sel[0],{}).get('state')=='Đã cấp quyền'
        self.revoke_btn.config(state='normal' if valid else 'disabled')

    def revoke(self):
        sel=self.people.selection()
        if sel:
            try:self.access.revoke(sel[0])
            except sqlite3.Error:messagebox.showwarning('VietClip','Đã chặn kết nối nhưng không ghi được nhật ký.',parent=self.win)

    def refresh(self):
        on=bool(self.api.server)
        self.launch.config(text='AI • Đang bật' if on else 'Quản lý AI',bg=GREEN if on else INK)
        if not self.win or not self.win.winfo_exists():return
        self.toggle_btn.config(text='Tắt API' if on else 'Bật API',bg=RED if on else BLUE)
        self.badge.config(text='●  Đang bật' if on else '○  Đang tắt',fg='#83edce' if on else '#d6e2f3')
        clients=self.access.clients
        count=sum(i['state']=='Đã cấp quyền' for i in clients.values())
        self.summary.config(text=f'{count} kết nối được phép   •   Mỗi kết nối mới cần bạn duyệt. Tắt API để chặn mọi lệnh. Kết nối đã ghi nhớ dùng lại được khi bật API.')
        for key in self.people.get_children():
            if key not in clients:self.people.delete(key)
        for key,i in clients.items():
            if not self.people.exists(key):self.people.insert('','end',iid=key)
            self.people.item(key,values=(i['name'],i['state']),tags=('ok' if i['state']=='Đã cấp quyền' else 'bad',))
        if not clients:self.people.insert('','end',iid='empty',values=('Chưa có kết nối','Đợi lệnh từ AI' if on else 'Bật API để bắt đầu'),tags=('muted',))
        self.select()
        try:
            rows=self.access.connect().execute('SELECT * FROM events ORDER BY id DESC LIMIT 1000').fetchall()
        except (sqlite3.Error,OSError):
            self.summary.configure(text='Không mở được nhật ký trên máy. Hãy kiểm tra quyền ghi.')
            return
        old=self.history.get_children()
        if old and self.history.item(old[0],'values') and self.history.yview()[0]>0:
            keep=self.history.yview()[0]
        else:keep=None
        self.history.delete(*old)
        for event_id,stamp,name,action,result in rows:
            tag='bad' if result in ('Lỗi','Đã từ chối','Bị chặn','Đã chặn') else 'ok' if result in ('Đã cấp quyền','Thành công') else ''
            self.history.insert('','end',iid=str(event_id),values=(stamp,name,action,result),tags=(tag,))
        if keep:self.history.yview_moveto(keep)
        if not rows:self.history.insert('','end',values=('Chưa có lịch sử','','',''),tags=('muted',))
