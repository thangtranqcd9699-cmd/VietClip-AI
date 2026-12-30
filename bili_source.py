"""Bilibili links, public uploads and single-video download."""
import re
from pathlib import Path
from urllib.parse import urlsplit,parse_qs

BASE='https://www.bilibili.com/video/'
PATTERN=re.compile(r'(?i)(?<![\w.])(?:https?://)?(?:(?:www\.|m\.)?bilibili\.com/video/(?:BV[a-z0-9]{10}|av\d+)|(?:www\.)?bilibili\.tv/(?:[a-z]{2}/)?(?:video/\d+|play/\d+/\d+)|b23\.tv/[\w-]+)/?(?:\?[\w&%+=.-]*)?')

def profile(raw):
    match=re.search(r'(?i)(?<![\w.])(?:https?://)?space\.bilibili\.com/(\d+)(?!\w)',raw)
    return f'https://space.bilibili.com/{match[1]}/upload/video' if match else ''

def links(raw):
    result=[]
    for match in PATTERN.finditer(raw):
        url=urlsplit('https://'+re.sub(r'(?i)^https?://','',match[0]))
        path=url.path.rstrip('/')
        if url.hostname.endswith('bilibili.com'):
            code=path.split('/')[-1]
            part=parse_qs(url.query).get('p',['1'])[0]
            suffix='?p='+part if re.fullmatch('[1-9][0-9]{0,5}',part) and part!='1' else ''
            result.append(BASE+('BV' if code[:2].lower()=='bv' else 'av')+code[2:]+suffix)
        elif url.hostname=='b23.tv':result.append('https://b23.tv'+path)
        else:result.append('https://www.bilibili.tv'+path)
    return list(dict.fromkeys(result))

def resolve(url):
    if not url.startswith('https://b23.tv/'):return url
    import requests
    with requests.get(url,stream=True,timeout=15) as resp:
        resp.raise_for_status()
        expanded=links(resp.url)
        if expanded and not expanded[0].startswith('https://b23.tv/'):return expanded[0]
        if profile(resp.url):return profile(resp.url)
    raise ValueError('Hãy dán link đầy đủ của video hoặc trang cá nhân Bilibili.')

def scan(url,stop,notify):
    import yt_dlp
    seen={}
    complete=True
    notify('Bilibili • Đang đọc danh sách video công khai…')
    try:
        with yt_dlp.YoutubeDL(dict(quiet=True,socket_timeout=15,retries=2,extract_flat=True)) as y:
            items=y.extract_info(url,download=False,process=False)['entries']
            for item in items:
                if stop.is_set():return list(seen),False
                videos=links(item.get('url',''))
                if not videos:
                    complete=False
                    continue
                seen.setdefault(videos[0],None)
                if len(seen)==1 or len(seen)%10==0:notify(f'Bilibili • Đã tìm thấy {len(seen)} video')
    except Exception as exc:
        if seen:return list(seen),False
        raise RuntimeError('Không đọc được trang Bilibili. '+str(exc)[:180]) from exc
    return list(seen),complete

def download(url,d,ffmpeg):
    import yt_dlp,douyin_profile
    url=resolve(url)
    if profile(url):raise ValueError('Hãy dùng Quét trang cá nhân cho link kênh Bilibili.')
    opts=dict(quiet=True,noplaylist=True,socket_timeout=20,ffmpeg_location=str(ffmpeg),
              format='bestvideo[height<=1080]+bestaudio/best/bestvideo+bestaudio',
              merge_output_format='mp4',outtmpl=str(d/'input.%(ext)s'))
    try:
        with yt_dlp.YoutubeDL(opts) as y:
            info=y.extract_info(url)
            path=Path(y.prepare_filename(info))
            if not path.is_file():path=d/'input.mp4'
            if not path.is_file():raise ValueError('Không tìm thấy video sau khi ghép âm thanh.')
            title=info.get('title') or ''
            (d/'caption.txt').write_text(title,encoding='utf8')
            (d/'video_id.txt').write_text('bili-'+str(info.get('id','')),encoding='utf8')
            covers=[info.get('thumbnail')]+[x.get('url') for x in reversed(info.get('thumbnails') or [])]
            ref='https://www.bilibili.tv/' if 'bilibili.tv/' in url else 'https://www.bilibili.com/'
            douyin_profile.metadata(d,title,covers,ref)
            return path
    except Exception as exc:
        raise RuntimeError('Không tải được video Bilibili. '+str(exc)[:300]) from exc
