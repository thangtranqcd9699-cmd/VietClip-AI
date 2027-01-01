"""Public Douyin profile links and original post assets."""
import json, re, sys, bili_source
from pathlib import Path
from urllib.parse import urlsplit, urljoin

ROOT=Path(__file__).resolve().parent
VIDEO='https://www.douyin.com/video/'
def profile(raw):
    if bili_source.profile(raw):return bili_source.profile(raw)
    m=re.search(r'(?i)(?<![\w.])(?:https?://)?(?:www\.|m\.|www\.ies)?douyin\.com/(?:share/)?user/([\w-]+)',raw)
    return 'https://www.douyin.com/user/'+m[1] if m else ''

def short_link(raw):
    for url in bili_source.links(raw):
        if url.startswith('https://b23.tv/'):return url
    m=re.search(r'https://v\.douyin\.com/[\w-]+/?',raw)
    return m[0] if m else ''

def collect(hrefs, seen):
    for href in hrefs:
        url=urlsplit(urljoin(VIDEO,href))
        if url.hostname not in ('www.douyin.com','douyin.com'):continue
        m=re.fullmatch(r'/video/(\d{15,20})/?',url.path)
        if m:seen.setdefault(VIDEO+m[1],None)

def scan(raw,stop,notify):
    url=profile(raw)
    if not url and short_link(raw).startswith('https://b23.tv/'):
        url=bili_source.profile(bili_source.resolve(short_link(raw)))
        if not url:raise ValueError('Đây là link video. Hãy dùng link space.bilibili.com/UID.')
    if url and bili_source.profile(url):return bili_source.scan(url,stop,notify)
    if not url and short_link(raw):
        import requests
        with requests.get(short_link(raw),stream=True,timeout=15) as resp:url=profile(resp.url)
    if not url:raise ValueError('Cần liên kết trang cá nhân Douyin dạng douyin.com/user/…')
    sys.path.insert(0,str(ROOT/'profile_engine'))
    from playwright.sync_api import sync_playwright
    found={}
    with sync_playwright() as pw:
        for channel in ('chrome','msedge'):
            try:
                browser=pw.chromium.launch(channel=channel,headless=False)
                break
            except Exception:
                if channel=='msedge':raise RuntimeError('Không mở được Chrome hoặc Edge.')
        try:
            page=browser.new_page(locale='zh-CN')
            page.goto(url,wait_until='domcontentloaded',timeout=60000)
            idle=0
            while not stop.is_set():
                if page.is_closed():break
                if profile(page.url)!=url:
                    if found:break
                    notify('Mở lại đúng trang cá nhân trong cửa sổ vừa mở.')
                    page.wait_for_timeout(1200)
                    continue
                cards=page.locator('[data-e2e="user-post-list"]')
                if not cards.count():cards=page.locator('main, #douyin-right-container')
                if not cards.count():cards=page.locator('body')
                anchors=cards.locator('a[href*="/video/"]:visible')
                before=len(found)
                collect(anchors.evaluate_all('(nodes) => nodes.map(a => a.href)'),found)
                idle=idle+1 if before==len(found) else 0
                notify(f'Đã thấy {len(found)} video • Nếu Douyin yêu cầu, hãy đăng nhập trong cửa sổ mới.')
                if found and cards.get_by_text(re.compile('暂时没有更多|没有更多了|已经到底了')).count():
                    return list(found),True
                if idle>=(14 if found else 90):break
                if anchors.count():
                    try:anchors.last.scroll_into_view_if_needed(timeout=1800)
                    except Exception:pass
                page.mouse.move(680,520)
                page.mouse.wheel(0,650)
                page.wait_for_timeout(1100)
        except Exception:
            if not found and not stop.is_set():raise
        finally:
            if browser.is_connected():browser.close()
    return list(found),False

def metadata(d,title,urls,referer='https://www.douyin.com/'):
    (d/'original.json').write_text(json.dumps([title,urls,referer],ensure_ascii=False),encoding='utf8')

def fetch_cover(urls,referer):
    """Original cover as (bytes, 'jpg' or 'png'), or None. Posting sites refuse WebP and AVIF."""
    import requests,io
    from PIL import Image
    for url in dict.fromkeys(urls):
        if not url or not url.startswith(('https://','http://')):continue
        try:
            with requests.get(url,headers={'Referer':referer},timeout=10,stream=True) as res:
                res.raise_for_status()
                data=bytearray()
                for block in res.iter_content(65536):
                    data.extend(block)
                    if len(data)>25000000:raise ValueError('Ảnh quá lớn')
            with Image.open(io.BytesIO(data)) as im:
                ext={'JPEG':'jpg','PNG':'png'}.get(im.format)
                if ext:im.verify()
                else:
                    made=io.BytesIO()
                    im.convert('RGB').save(made,'JPEG',quality=95)
                    data,ext=made.getvalue(),'jpg'
            return bytes(data),ext
        except (OSError,ValueError,KeyError,SyntaxError,requests.RequestException):continue

def keep_cover(d):
    """Save the cover next to a downloaded video: its link stops working after a while."""
    path=d/'original.json'
    if not path.exists():return
    _,urls,referer=json.loads(path.read_text(encoding='utf8'))
    found=fetch_cover(urls,referer)
    if found:(d/('cover_goc.'+found[1])).write_bytes(found[0])

def kept_cover(d):
    return next((p for p in sorted(Path(d).glob('cover_goc.*')) if p.suffix in ('.jpg','.png')),None)

def originals(d,out,log):
    path=d/'original.json'
    if not path.exists():return
    title,urls,referer=json.loads(path.read_text(encoding='utf8'))
    (out/'Ten goc.txt').write_text(title or '',encoding='utf8')
    errors=[]
    if not title:errors.append('Bài đăng không có tiêu đề gốc.')
    kept=kept_cover(d)
    found=(kept.read_bytes(),kept.suffix[1:]) if kept else fetch_cover(urls,referer)
    if found:(out/('Thumbnail goc.'+found[1])).write_bytes(found[0])
    else:errors.append('Không tải được ảnh bìa gốc từ nguồn.')
    if errors:
        log(' • '.join(errors))
        (out/'Thieu du lieu goc.txt').write_text('\n'.join(errors),encoding='utf8')

def dialog(root,raw,accept):
    import tkinter as tk
    from tkinter import ttk,messagebox
    import threading,queue
    win=tk.Toplevel(root)
    win.title('Quét trang cá nhân • Douyin và Bilibili')
    win.transient(root)
    win.resizable(False,False)
    frame=ttk.Frame(win,padding=18)
    frame.pack()
    ttk.Label(frame,text='Link trang cá nhân Douyin hoặc Bilibili',font=('Segoe UI',12,'bold')).pack(anchor='w')
    entry=ttk.Entry(frame,width=78)
    entry.pack(fill='x',pady=8)
    entry.insert(0,profile(raw) or short_link(raw))
    msg=tk.StringVar(value='Douyin • douyin.com/user/…     Bilibili • space.bilibili.com/UID')
    ttk.Label(frame,textvariable=msg,wraplength=480).pack(anchor='w',pady=6)
    ttk.Label(frame,text='Mỗi thư mục sẽ có Tên gốc và Thumbnail gốc nếu nguồn cung cấp.').pack(anchor='w')
    actions=ttk.Frame(frame)
    actions.pack(fill='x',pady=10)
    stop=threading.Event()
    events=queue.Queue()
    def close():
        stop.set()
        win.destroy()
    win.protocol('WM_DELETE_WINDOW',close)
    def poll():
        if not win.winfo_exists():return
        while not events.empty():
            kind,value=events.get()
            if kind=='progress':msg.set(value);continue
            start.configure(state='normal')
            halt.configure(state='disabled')
            entry.configure(state='normal')
            if kind=='error':msg.set(value[:220]);return
            links,complete=value
            if not links:
                msg.set('Chưa tìm thấy video. Kiểm tra liên kết, đăng nhập hoặc quyền xem rồi thử lại.')
                return
            note='Đã thấy điểm cuối danh sách.' if complete else 'Chưa xác nhận đã đến cuối trang. Có thể còn thiếu video.'
            answer=messagebox.askyesnocancel('Quét trang cá nhân',f'{note}\nTìm thấy {len(links)} video. Bỏ qua video đã có.\n\nCó — Xuất ngay các video mới\nKhông — Chỉ thêm vào hàng chờ\nHủy — Không thêm',parent=win)
            if answer is not None:
                close()
                accept(links,answer)
            else:msg.set('Đã hủy thêm video.')
            return
        win.after(150,poll)
    def begin():
        raw=entry.get().strip()
        if not profile(raw) and not short_link(raw):
            msg.set('Dán link douyin.com/user/… hoặc space.bilibili.com/UID.')
            return
        stop.clear()
        entry.configure(state='disabled')
        start.configure(state='disabled')
        halt.configure(state='normal')
        msg.set('Đang mở trình duyệt…')
        def worker():
            try:events.put(('done',scan(raw,stop,lambda x:events.put(('progress',x)))))
            except Exception as exc:events.put(('error',str(exc)))
        threading.Thread(target=worker,daemon=True).start()
        poll()
    start=ttk.Button(actions,text='Quét toàn trang',command=begin)
    start.pack(side='left')
    halt=ttk.Button(actions,text='Dừng và lấy danh sách',command=stop.set,state='disabled')
    halt.pack(side='left',padx=8)
    ttk.Button(actions,text='Đóng',command=close).pack(side='right')
    entry.focus_set()
