import app, douyin_profile as dp, export_queue as q, tempfile, io
from unittest.mock import patch,MagicMock
from pathlib import Path
import captions
from PIL import Image
url='https://www.douyin.com/user/MS4wLjAB-abc'
assert dp.profile(url+'?modal_id=123')==url
seen={}
a,b,c=[dp.VIDEO+str(7710114176810866422+i) for i in range(3)]
dp.collect([a,b,b+'?id=3','/note/7710114176810866422',c.replace('www.douyin.com','example.com')],seen)
assert list(seen)==[a,b]
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    raw=io.BytesIO()
    Image.new('RGB',(30,50)).save(raw,format='WEBP')
    dp.metadata(d,'第一次见面 #青春',['https://example.com/a','https://example.com/b'])
    response=MagicMock()
    response.__enter__.return_value.iter_content.side_effect=[[b'bad'],[raw.getvalue()]]
    with patch('requests.get',return_value=response):dp.originals(d,d,print)
    # Posting sites refuse WebP, so the cover is kept as JPG
    with Image.open(d/'Thumbnail goc.jpg') as im:assert im.format=='JPEG' and im.size==(30,50)
    # A cover saved with the download is used even after its link has expired
    response.__enter__.return_value.iter_content.side_effect=[[b'bad'],[raw.getvalue()]]
    with patch('requests.get',return_value=response):dp.keep_cover(d)
    (d/'Thumbnail goc.jpg').unlink()
    with patch('requests.get',side_effect=AssertionError('network')):dp.originals(d,d,print)
    assert (d/'Thumbnail goc.jpg').read_bytes()==dp.kept_cover(d).read_bytes()
    dp.kept_cover(d).unlink()
    assert (d/'Ten goc.txt').read_text(encoding='utf8')=='第一次见面 #青春'
    dp.metadata(d,'T',[])
    dp.originals(d,d,print)
    assert (d/'Thieu du lieu goc.txt').exists()
print('Metadata OK')
calls=[]
def test(root):
    root.withdraw()
    def children(w):
        for child in w.winfo_children():
            yield child
            yield from children(child)
    def click(label):
        next(w for w in children(root) if isinstance(w,(app.tk.Button,q.ttk.Button)) and w.cget('text')==label).invoke()
    root.clipboard_get=lambda:a
    click('Dán nhanh')
    root.clipboard_get=lambda:url
    click('Dán nhanh')
    def dialog(r,raw,accept):
        assert raw==url
        accept([a,b,b,c],True)
    with patch.object(dp,'dialog',dialog):click('Quét trang cá nhân')
    assert calls==[b,c], calls
    data=q.studio.read(app.OUT.parent/'library.json')
    assert len(data)==3 and data[0]['state']=='Chờ'
    root.destroy()
def fake(r,log,done,data):
    calls.append(data[0])
    done(None,'test')
with tempfile.TemporaryDirectory() as tmp,patch.object(app,'OUT',Path(tmp)/'out'),patch.object(app.tk.Tk,'mainloop',test),patch.object(q.studio,'Render',fake):
    app.main()
print('Profile queue OK')
# Check the scrolling loop against a local two-page fixture without contacting Douyin.
import sys,threading
sys.path.insert(0,str(dp.ROOT/'profile_engine'))
from playwright.sync_api import sync_playwright, BrowserType, Page
launch=BrowserType.launch
def local_launch(self,**kwargs):
    return launch(self,channel=kwargs['channel'],headless=True)
def fixture(page,target,**kw):
    html=f"""<main data-e2e="user-post-list"><a href="{a}">Video 1</a>
    <script>window.onwheel=()=>{{document.querySelector('main').insertAdjacentHTML('beforeend','<a href="{b}">Video 2</a><span>暂时没有更多了</span>');window.onwheel=null}}</script></main>"""
    page.route('**/*',lambda route:route.fulfill(content_type='text/html; charset=utf-8',body=html))
    return goto(page,target,**kw)
goto=Page.goto
with patch.object(BrowserType,'launch',local_launch),patch.object(Page,'goto',fixture):
    assert dp.scan(url,threading.Event(),print)==([a,b],True)
print('Scroll OK')

