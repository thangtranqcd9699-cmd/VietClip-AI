import tkinter as tk
from tkinter import messagebox
import winsound
from speaker import PROFILES,PRESETS,preview_path

def show(root,select):
    win=tk.Toplevel(root)
    win.title('VietClip • Top giọng Việt')
    win.transient(root)
    win.grab_set()
    win.configure(bg='#f3f6fc')
    def stop():
        winsound.PlaySound(None,0)
    stop()
    def close():
        stop()
        win.destroy()
    win.protocol('WM_DELETE_WINDOW',close)
    win.bind('<Escape>',lambda e:close())
    def choose(label):
        close()
        select(label)
    def listen(name):
        stop()
        try:
            winsound.PlaySound(str(preview_path(name)),winsound.SND_FILENAME|winsound.SND_ASYNC|winsound.SND_NODEFAULT)
            current.config(text='Mẫu • '+name)
        except RuntimeError:
            messagebox.showerror('VietClip','Không phát được mẫu giọng '+name,parent=win)
    def text(label,row,col,bg,bold=False):
        item=tk.Label(win,text=label,font=('Segoe UI',10,'bold' if bold else 'normal'),bg=bg,fg='#18345d',anchor='w',padx=10,pady=6)
        item.grid(row=row,column=col,sticky='nsew')
        return item
    tk.Label(win,text='Top giọng Việt',font=('Segoe UI',17,'bold'),bg='#f3f6fc',fg='#164fc7').grid(row=0,column=0,columnspan=3,sticky='w',padx=10,pady=8)
    tk.Label(win,text='11 giọng ngoại tuyến  •  Gợi ý cho video ngắn, kể chuyện và giới thiệu sản phẩm',bg='#f3f6fc',fg='#536781',font=('Segoe UI',10)).grid(row=1,column=0,columnspan=5,padx=10,pady=(0,10),sticky='w')
    for i,(label,name) in enumerate(PRESETS.items(),2):
        region,style,_=PROFILES[name]
        bg='#e4efff' if i<4 else ('white' if i%2==0 else '#f3f6fc')
        text(name,i,0,bg,True)
        text(region,i,1,bg)
        text(style,i,2,bg)
        for col,title,command in [(3,'▶ Nghe',lambda n=name:listen(n)),(4,'Chọn',lambda l=label:choose(l))]:
            tk.Button(win,text=title,command=command,bg=bg,fg='#164fc7',font=('Segoe UI',10,'bold'),relief='flat',cursor='hand2').grid(row=i,column=col,sticky='nsew')
    current=text('Mẫu không kèm nhạc',13,0,'#f3f6fc')
    current.grid(columnspan=3)
    tk.Button(win,text='Dừng',command=stop).grid(row=13,column=3,pady=9)
    tk.Button(win,text='Đóng',command=close).grid(row=13,column=4)
