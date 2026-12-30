import datetime as dt
import threading,os,uuid,json
import tkinter as tk
from tkinter import ttk,messagebox

def send(path,key,platforms,text,when):
    import requests
    api='https://api.ayrshare.com/api/'
    auth={'Authorization':'Bearer '+key}
    ticket=requests.get(api+'media/uploadUrl',params={'fileName':uuid.uuid4().hex+'.mp4','contentType':'mp4'},headers=auth,timeout=30)
    ticket.raise_for_status()
    data=ticket.json()
    if not data['uploadUrl'].startswith('https://'):raise ValueError('URL')
    with path.open('rb') as f:
        up=requests.put(data['uploadUrl'],headers={'Content-Type':data.get('contentType','video/mp4')},data=f,timeout=600)
        up.raise_for_status()
    body={'post':text,'platforms':platforms,'mediaUrls':[data['accessUrl']]}
    if 'facebook' in platforms:body['faceBookOptions']={'reels':True}
    if 'youtube' in platforms:body['youTubeOptions']={'title':path.stem[:96],'shorts':True}
    if when:body['scheduleDate']=when
    resp=requests.post(api+'post',headers=auth,json=body,timeout=180)
    resp.raise_for_status()
    result=resp.json()
    if result.get('status') not in ('success','scheduled','pending'):raise ValueError('status')
    return result

def dialog(parent,path):
    win=tk.Toplevel(parent)
    win.title('Đăng video • Ayrshare')
    win.transient(parent)
    win.grab_set()
    def label(t):ttk.Label(win,text=t,wraplength=480).pack(anchor='w',padx=16,pady=5)
    label(path.name)
    label('Dùng tài khoản đã liên kết trên Ayrshare (có thể tính phí). Video và nội dung sẽ được tải lên dịch vụ. Khóa API chỉ dùng cho lần này.')
    key=ttk.Entry(win,show='*',width=60)
    key.pack(padx=16)
    key.insert(0,os.getenv('AYRSHARE_API_KEY',''))
    opts={}
    for name,k in [('Facebook Reels','facebook'),('YouTube Shorts','youtube'),('TikTok','tiktok')]:
        opts[k]=tk.BooleanVar(win)
        ttk.Checkbutton(win,text=name,variable=opts[k]).pack(anchor='w',padx=16)
    label('Nội dung đăng')
    post=tk.Text(win,width=58,height=7)
    post.pack(padx=16)
    copy=path.parent/'Bai dang.txt'
    post.insert('1.0',copy.read_text(encoding='utf-8-sig').split('\nFacebook  #')[0] if copy.exists() else path.stem)
    label('Giờ trên máy • YYYY-MM-DD HH:MM • Bỏ trống để đăng ngay')
    schedule=ttk.Entry(win,width=60)
    schedule.pack(padx=16)
    def submit():
        token=key.get().strip()
        selected=[k for k,v in opts.items() if v.get()]
        text=post.get('1.0','end').strip()
        raw=schedule.get().strip()
        when=None
        if not (token and selected and text):
            return messagebox.showinfo('Thiếu thông tin','Nhập khóa API, chọn nền tảng và nhập nội dung.',parent=win)
        if raw:
            try:
                local=dt.datetime.strptime(raw,'%Y-%m-%d %H:%M').astimezone()
                if local.timestamp()<dt.datetime.now().timestamp()+120:raise ValueError()
                when=local.astimezone(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
            except ValueError:return messagebox.showerror('Thời gian','Chọn giờ đăng cách hiện tại ít nhất 2 phút.',parent=win)
        if not messagebox.askyesno('Xác nhận đăng',f'Gửi {path.name} đến Ayrshare để đăng lên {", ".join(selected)} • {raw or "ngay bây giờ"}? Bài có thể hiển thị công khai.',parent=win):return
        go.config(state='disabled',text='Đang gửi…')
        win.protocol('WM_DELETE_WINDOW',lambda:None)
        def finish(msg):
            win.protocol('WM_DELETE_WINDOW',win.destroy)
            messagebox.showinfo('Ayrshare',msg,parent=win)
            win.destroy()
        def worker():
            try:
                result=send(path,token,selected,text,when)
                receipt={'id':result.get('id'),'status':result.get('status'),'platforms':selected,'date':when,'video':path.name}
                with (path.parent/'Lich dang.jsonl').open('a',encoding='utf8') as f:f.write(json.dumps(receipt,ensure_ascii=False)+'\n')
                msg='Ayrshare đã nhận yêu cầu • '+str(receipt['status'])+' • Kiểm tra kết quả trên Ayrshare.'
            except Exception:msg='Chưa xác nhận được kết quả. Kiểm tra lịch trên Ayrshare trước khi gửi lại để tránh đăng trùng.'
            win.after(0,finish,msg)
        threading.Thread(target=worker,daemon=True).start()
    go=ttk.Button(win,text='Xác nhận đăng / lên lịch',command=submit)
    go.pack(pady=15)
