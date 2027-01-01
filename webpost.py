"""Post videos through a separate browser profile that the person signs in to by hand.

Signing in happens in an ordinary Chrome (or Edge) window, so VietClip never sees a password. Uploading opens a
visible window with the same profile. When a site asks for verification or looks different than
expected, the window stays open and the person finishes the post."""
import os,re,subprocess,sys,threading,time
from pathlib import Path
from urllib.parse import urlsplit
ROOT=Path(__file__).resolve().parent
SITES={
    'yt':dict(name='YouTube',login='https://studio.youtube.com/',upload='https://www.youtube.com/upload',
              home='https://www.youtube.com/',cookies=('LOGIN_INFO',),domains=r'(^|\.)(youtube|google)\.'),
    'tt':dict(name='TikTok',login='https://www.tiktok.com/login',upload='https://www.tiktok.com/tiktokstudio/upload',
              home='https://www.tiktok.com/',cookies=('sessionid',),domains=r'(^|\.)tiktok\.com$'),
    'fb':dict(name='Facebook Reels',login='https://www.facebook.com/',upload='https://www.facebook.com/reels/create/',
              home='https://www.facebook.com/',me='https://www.facebook.com/me',cookies=('c_user',),domains=r'(^|\.)facebook\.com$')}
REVIEW=30*60
UPLOAD=90*60
# Chrome writes new cookies to disk within about 30 seconds.
SAVED=35

def browser():
    """Chrome when it is installed, otherwise Edge."""
    for name in ('Google/Chrome/Application/chrome.exe','Microsoft/Edge/Application/msedge.exe'):
        for base in ('ProgramFiles','ProgramFiles(x86)','LOCALAPPDATA'):
            path=Path(os.environ.get(base) or '.')/name
            if path.is_file():return path
    raise ValueError('Cần Google Chrome hoặc Microsoft Edge.')

def browser_name():
    return 'Chrome' if browser().name=='chrome.exe' else 'Edge'

def windows(pid):
    """How many windows of this process the person can see."""
    import ctypes
    from ctypes import wintypes
    user=ctypes.WinDLL('user32')
    found=[]
    @ctypes.WINFUNCTYPE(wintypes.BOOL,wintypes.HWND,wintypes.LPARAM)
    def look(handle,_):
        owner=wintypes.DWORD()
        user.GetWindowThreadProcessId(wintypes.HWND(handle),ctypes.byref(owner))
        if owner.value==pid and user.IsWindowVisible(wintypes.HWND(handle)):found.append(handle)
        return True
    user.EnumWindows(look,0)
    return len(found)

def stop(pid):
    subprocess.run(['taskkill','/PID',str(pid),'/T','/F'],capture_output=True,creationflags=0x08000000)

class Web:
    headless=False
    def __init__(self,folder):
        self.folder=Path(folder)
        # One browser at a time can use the profile.
        self.lock=threading.Lock()
        self.window=None

    @property
    def profile(self):
        # Chrome and Edge cannot share a profile.
        return self.folder/('web-profile-'+browser_name().lower())

    def context(self,pw,headless):
        return pw.chromium.launch_persistent_context(str(self.profile),executable_path=str(browser()),
            headless=headless,chromium_sandbox=True,no_viewport=True,args=['--window-size=1120,860'])

    def playwright(self):
        sys.path.insert(0,str(ROOT/'profile_engine'))
        from playwright.sync_api import sync_playwright
        return sync_playwright()

    def sign_in(self,site,extra=()):
        """Open a normal browser window and wait until the person closes it.
        Returns who is signed in (empty when the site has no Pages), or None."""
        if not self.lock.acquire(blocking=False):raise ValueError('Trình duyệt đăng bài đang được dùng. Đợi xong rồi thử lại.')
        try:
            self.profile.mkdir(parents=True,exist_ok=True)
            self.clear_leftover()
            self.window=subprocess.Popen([str(browser()),'--user-data-dir='+str(self.profile),'--no-first-run','--no-default-browser-check',
                '--disable-background-mode','--window-size=1000,820',*extra,SITES[site]['login']])
            self.wait_closed(self.window)
            self.window=None
            with self.playwright() as pw:
                ctx=self.context(pw,True)
                try:return self.identity(ctx,site,True) if self.signed(ctx,site) else None
                finally:ctx.close()
        finally:
            self.window=None
            self.lock.release()

    def wait_closed(self,process):
        """Wait until the window is gone. The browser may stay in the background after that, so it is ended."""
        seen,gone=False,None
        while process.poll() is None:
            if windows(process.pid):seen,gone=True,None
            elif seen:
                gone=gone or time.monotonic()
                if time.monotonic()-gone>SAVED:
                    stop(process.pid)
                    process.wait(15)
                    return
            time.sleep(.4)

    def clear_leftover(self):
        """End a windowless browser that still holds this profile, for example after VietClip was closed."""
        from performance import psutil
        mine='--user-data-dir='+str(self.profile)
        for p in psutil.process_iter(['name','cmdline']):
            line=p.info['cmdline'] or []
            if p.info['name'] not in ('chrome.exe','msedge.exe') or mine not in line or any(x.startswith('--type=') for x in line):continue
            if windows(p.pid):raise ValueError('Cửa sổ đăng nhập cũ vẫn đang mở. Đóng cửa sổ đó rồi thử lại.')
            stop(p.pid)
            try:p.wait(15)
            except psutil.Error:pass

    def finish_sign_in(self):
        """Close the sign-in window the way its X button does, so the browser saves the session."""
        window=self.window
        if window:subprocess.run(['taskkill','/PID',str(window.pid)],capture_output=True,creationflags=0x08000000)

    def signed(self,ctx,site):
        names={c['name'] for c in ctx.cookies(SITES[site]['home'])}
        return all(name in names for name in SITES[site]['cookies'])

    def identity(self,ctx,site,named=False):
        """Facebook posts as the personal profile or as one of its Pages. Tell which one is active."""
        if site!='fb':return {}
        found={c['name']:c['value'] for c in ctx.cookies(SITES[site]['home'])}
        page=found.get('i_user') or ''
        who=dict(id=page or found.get('c_user') or '',page=bool(page),name='')
        if named:
            # The name only helps the person recognise the Page. The id is what is compared.
            from playwright.sync_api import Error
            try:
                tab=ctx.new_page()
                tab.goto(SITES[site]['me'],wait_until='domcontentloaded',timeout=30000)
                tab.wait_for_timeout(2500)
                name=re.sub(r'^\(\d+\+?\)\s*|\s*[|•-]\s*Facebook\s*$','',tab.title()).strip()
                if name in ('','Facebook'):
                    # Facebook often leaves the title plain, but /me leads to the address of the Page.
                    name=urlsplit(tab.url).path.strip('/')
                    if '/' in name or name in ('me','profile.php'):name=''
                who['name']=name[:80]
            except Error:pass
        return who

    def check_identity(self,ctx,job):
        who=job.get('who') or {}
        if job['account']!='fb':return
        if not who.get('id'):raise ValueError('Chưa biết sẽ đăng với tên nào. Đăng nhập lại Facebook, chọn Trang rồi đặt lịch mới.')
        if self.identity(ctx,'fb')['id']!=who['id']:
            raise ValueError(f'Facebook đang ở tài khoản khác, không phải {label(who)}. Chưa đăng. Đăng nhập lại và chọn đúng Trang.')

    def sign_out(self,site):
        if not self.lock.acquire(blocking=False):raise ValueError('Trình duyệt đăng bài đang được dùng. Đợi xong rồi thử lại.')
        try:
            if not self.profile.exists():return
            with self.playwright() as pw:
                ctx=self.context(pw,True)
                try:ctx.clear_cookies(domain=re.compile(SITES[site]['domains']))
                finally:ctx.close()
        finally:self.lock.release()

    def publish(self,job,tell,auto):
        """Upload one video. With auto off, the person presses the final button."""
        site=job['account']
        info=SITES[site]
        tell('Đang mở trình duyệt')
        if not self.lock.acquire(timeout=15*60):raise ValueError('Cửa sổ đăng nhập vẫn đang mở. Đóng lại rồi đặt lịch mới.')
        try:
            self.clear_leftover()
            with self.playwright() as pw:
                from playwright.sync_api import Error
                ctx=self.context(pw,self.headless)
                clicked=reached=False
                # YouTube shows a clear result. The others only leave the posting page.
                sent=('Đã đăng qua trình duyệt • ' if site=='yt' else 'Đã gửi qua trình duyệt, nên xem lại trên kênh • ')+info['name']
                try:
                    if not self.signed(ctx,site):raise ValueError(f'Chưa đăng nhập {info["name"]} hoặc phiên đã hết hạn. Đăng nhập lại trong Cài đặt.')
                    self.check_identity(ctx,job)
                    page=ctx.pages[0] if ctx.pages else ctx.new_page()
                    page.set_default_timeout(40000)
                    try:
                        page.goto(info['upload'],wait_until='domcontentloaded',timeout=90000)
                        button=STEPS[site](page,job,tell)
                        # The active Page can change while a long video uploads.
                        self.check_identity(ctx,job)
                        reached=True
                        if auto:
                            tell('Đang bấm Đăng')
                            clicked=True
                            button.click()
                            if self.confirmed(page,site,120):return sent
                            tell('Đã bấm Đăng nhưng trang chưa báo xong. Xem cửa sổ trình duyệt')
                        else:tell('Chờ bạn kiểm tra và bấm Đăng trong cửa sổ trình duyệt')
                    except Error:
                        if page.is_closed():raise ValueError('Cửa sổ trình duyệt đã đóng trước khi đăng xong. Kiểm tra trên kênh trước khi gửi lại.')
                        tell('Trang cần xác minh hoặc đã thay đổi. Làm nốt trong cửa sổ trình duyệt rồi bấm Đăng')
                    if self.confirmed(page,site,REVIEW,reached):return sent
                    raise ValueError(('Đã bấm Đăng nhưng chưa xác nhận được.' if clicked else 'Chưa xác nhận được bài đăng.')+' Kiểm tra trên kênh trước khi gửi lại.')
                finally:
                    try:ctx.close()
                    except Error:pass
        finally:self.lock.release()

    def confirmed(self,page,site,seconds,reached=True):
        """A page change only counts as a post when the final button had been reached."""
        from playwright.sync_api import Error
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            try:
                if page.is_closed():return False
                if (reached or site=='yt') and DONE[site](page):
                    page.wait_for_timeout(2500)
                    return True
                page.wait_for_timeout(700)
            except Error:
                # Moving to another page interrupts a check. A closed window ends the wait.
                if page.is_closed():return False
                time.sleep(.5)
        return False

def label(who):
    return ('Trang ' if who.get('page') else 'trang cá nhân ')+(who.get('name') or '…'+who.get('id','')[-4:])

def until(page,check,seconds):
    """Wait for a page condition. Raises the same error as any other missing element."""
    from playwright.sync_api import TimeoutError
    end=time.monotonic()+seconds
    while not check():
        if time.monotonic()>end:raise TimeoutError('Hết thời gian chờ trang.')
        page.wait_for_timeout(500)

def write(page,box,text):
    """Replace the text of an editable box, including one that the site filled with the file name."""
    box.click()
    page.keyboard.press('Control+A')
    page.keyboard.press('Delete')
    lines=text.split('\n')
    for i,line in enumerate(lines):
        if i:page.keyboard.press('Enter')
        if line:page.keyboard.insert_text(line)
    from playwright.sync_api import Error
    if ''.join(box.inner_text().split())!=''.join(text.split()):raise Error('Trang không nhận nội dung.')

def ready(button):
    return button.is_visible() and button.is_enabled() and 'true' not in (button.get_attribute('aria-disabled'),button.get_attribute('data-disabled'))

def caption(job):
    return '\n'.join(filter(None,[job['title'].strip(),job['desc'].strip()]))

def youtube(page,job,tell):
    page.locator('input[type=file]').first.set_input_files(job['path'],timeout=60000)
    tell('Đang điền thông tin và tải video lên')
    title=page.locator('#title-textarea #textbox')
    title.wait_for(timeout=120000)
    page.wait_for_timeout(1500)
    write(page,title,job['title'])
    write(page,page.locator('#description-textarea #textbox'),job['desc'])
    page.locator(f'[name=VIDEO_MADE_FOR_KIDS_{"MFK" if job["kids"] else "NOT_MFK"}]').click()
    if job['synthetic']:
        label=page.locator('[name=VIDEO_HAS_ALTERED_CONTENT_YES]')
        if not label.is_visible():page.locator('#toggle-button').first.click()
        label.click(timeout=15000)
    privacy=page.locator(f'[name={job["privacy"].upper()}]')
    for _ in range(6):
        if privacy.is_visible():break
        page.locator('#next-button').click()
        page.wait_for_timeout(1200)
    privacy.click()
    # Leaving while the file is still going up would lose the video.
    page.locator('ytcp-video-upload-progress').first.wait_for(state='attached')
    until(page,lambda:not page.locator('ytcp-video-upload-progress[uploading]').count(),UPLOAD)
    button=page.locator('#done-button')
    until(page,lambda:ready(button),60)
    return button

def tiktok_notices(page):
    """Close notices that cover the form. Offers to change an account setting are declined."""
    offer=page.get_by_role('dialog').filter(has_text=re.compile('kiểm tra nội dung tự động|automatic content check',re.I))
    for button in (offer.get_by_role('button',name=re.compile('^(Hủy|Cancel)$')),page.get_by_role('button',name=re.compile('^(Đã hiểu|Got it)$'))):
        if button.count() and button.first.is_visible():
            button.first.click(timeout=5000)
            page.wait_for_timeout(600)

def tiktok(page,job,tell):
    page.locator('input[type=file]').first.set_input_files(job['path'],timeout=60000)
    tell('Đang điền thông tin và tải video lên')
    box=page.locator('[contenteditable=true]').first
    box.wait_for(timeout=120000)
    # The notices appear a few seconds after the form.
    for _ in range(6):
        page.wait_for_timeout(1000)
        tiktok_notices(page)
    write(page,box,caption(job))
    button=page.locator('[data-e2e=post_video_button]')
    until(page,lambda:ready(button),UPLOAD)
    tiktok_notices(page)
    return button

def facebook(page,job,tell):
    page.locator('input[type=file]').first.set_input_files(job['path'],timeout=60000)
    tell('Đang điền thông tin và tải video lên')
    box=page.locator('[contenteditable=true][role=textbox]').first
    step=page.get_by_role('button',name=re.compile('^(Tiếp|Next)$'))
    for _ in range(5):
        page.wait_for_timeout(1500)
        if box.is_visible():break
        until(page,lambda:box.is_visible() or step.count() and ready(step.last),UPLOAD)
        if not box.is_visible():step.last.click()
    write(page,box,caption(job))
    # The text comes first on the real page, and the final button one or more steps later.
    button=page.get_by_role('button',name=re.compile('^(Đăng|Publish|Post)$'))
    for _ in range(5):
        until(page,lambda:button.count() and ready(button.last) or step.count() and ready(step.last),UPLOAD)
        if button.count() and button.last.is_visible():break
        step.last.click()
        page.wait_for_timeout(2000)
    until(page,lambda:button.count() and ready(button.last),UPLOAD)
    return button.last

def visible(page,selector):
    return any(x.is_visible() for x in page.locator(selector).all())

STEPS=dict(yt=youtube,tt=tiktok,fb=facebook)
DONE=dict(
    yt=lambda page:visible(page,'ytcp-video-share-dialog, ytcp-uploads-still-processing-dialog'),
    tt=lambda page:'/tiktokstudio/content' in page.url,
    fb=lambda page:'/reels/create' not in page.url and 'facebook.com' in page.url and not re.search('login|checkpoint',page.url))
