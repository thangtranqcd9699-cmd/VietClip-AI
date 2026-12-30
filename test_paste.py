import app,export_queue as q,tempfile,time
from pathlib import Path
from unittest.mock import patch
from tkinter import ttk
link='https://www.douyin.com/video/'
calls=[]
used=[]
def mock(src,*args,destination,filename):
    calls.append(src)
    if len(calls) in (2,4): raise ValueError('test error')
    d=q.allocate(destination,'Ví dụ')
    for e in ['.mp4','.srt']: (d/('Viet'+e)).write_bytes(b'test')
    return d
def render(r,log,done,data):
    src,args,opts,parent,name,n=data
    used.append(opts)
    try:
        folder=mock(src,destination=parent,filename=name)
        path=q.rename(folder,folder.name)
        r.after(10,done,path,None)
    except ValueError as e:r.after(10,done,None,str(e))
def children(r):
    for w in r.winfo_children():
        yield w
        yield from children(w)
def test(r):
    r.attributes("-alpha",0); r.update()
    widgets=list(children(r))
    def click(s):
        next(w for w in widgets if isinstance(w,(app.tk.Button,ttk.Button)) and w.cget('text')==s).invoke()
    e=next(w for w in widgets if isinstance(w,app.tk.Entry))
    tree=next(w for w in widgets if isinstance(w,ttk.Treeview))
    code='7710114176810866422'
    broken='httpswww.douyin.comjingxuanfilmmodal_id='+code
    assert q.douyin_links(broken[:-1])==[]
    assert q.douyin_links('https://v.douyin.com/abc-1/')==['https://v.douyin.com/abc-1/']
    assert q.douyin_links(code)==[link+code]
    r.clipboard_get=lambda:broken
    click('Dán nhanh')
    assert e.get()==link+code
    e.focus_force();r.update()
    e.event_generate('<Control-v>')
    assert e.get()==link+code and len(tree.get_children())==1
    click('Bỏ khỏi danh sách')
    r.clipboard_get=lambda:'\n'.join(link+x for x in '1123')
    click('Dán nhanh')
    assert e.get()==link+'3' and len(tree.get_children())==3
    e.delete(0,'end')
    e.focus_force()
    r.update()
    e.event_generate('<Control-v>')
    assert e.get()==link+'3' and len(tree.get_children())==3
    e.event_generate('<<Paste>>')
    click('Xuất / Bắt đầu')
    assert not calls and len(tree.get_children())==3
    click('Bắt đầu xuất')
    def poll():
        if tree.item(tree.get_children()[-1],'values')[1]=='Đã xuất': r.quit()
        else:r.after(50,poll)
    r.after(100,poll)
    r.after(5000,r.quit)
    app.tk.Misc.mainloop(r)
    print([tree.item(k,'values') for k in tree.get_children()])
    assert len(calls)==3 and (app.OUT/'Ví dụ (2)'/'Ví dụ (2).mp4').exists()
    with patch.object(q.simpledialog,'askstring',return_value='Tên mới.mp4'):click('Đổi tên')
    with patch.object(q.subprocess,'Popen') as pop:
        click('Mở thành phẩm')
        assert 'Tên mới.mp4' in pop.call_args.args[0]
    assert (app.OUT/'Ví dụ (2)'/'Tên mới.srt').exists()
    # A failed Studio job keeps its own settings when retried from the library window.
    def until(state):
        end=time.monotonic()+5
        while tree.item(tree.get_children()[-1],'values')[1]!=state:
            assert time.monotonic()<end,state
            r.update();time.sleep(.02)
    config=[['Giữ tiếng nhân vật',1],[False,False,1,None,0,False,False,'T',dict(studio=True,parts=3)]]
    r.editor3('add',dict(items=[[link+'9',config,'Studio']],now=True))
    until('Lỗi')
    key=tree.get_children()[-1]
    tree.selection_set(key);tree.focus(key)
    click('Chờ lại')
    click('Bắt đầu xuất')
    until('Đã xuất')
    assert len(used)==5 and used[-1][-1]==dict(studio=True,parts=3),used[-1]
    r.destroy()
with tempfile.TemporaryDirectory() as d,patch.object(app,'OUT',Path(d)/'output'),patch.object(app.tk.Tk,'mainloop',test),patch.object(q.studio,'Render',render):
    app.main()
print('Queue OK')


