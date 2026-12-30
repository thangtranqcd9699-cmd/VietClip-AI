"""Headless integration test. Uses temporary media and no external channels."""
import app,desktop3,sys,tempfile,threading,time
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(app.ROOT/'profile_engine'))
from playwright.sync_api import sync_playwright

def test(root):
    root.withdraw()
    ui=desktop3.Desktop(root,d)
    ui.select=lambda kind:str(d/{'video':'input.mp4','music':'song.wav','srt':'test.srt'}[kind])
    ui.start()
    failures=[]
    def run():
        try:
            with sync_playwright() as pw:
                browser=pw.chromium.launch(channel='msedge',headless=True)
                page=browser.new_page(viewport=dict(width=1250,height=900))
                page.set_default_timeout(5000)
                errors=[]
                page.on('pageerror',lambda e:errors.append(str(e)))
                page.on('console',lambda e:print('console',e.text[:130]) if e.type=='error' else None)
                def wait_until(code,timeout=5000):
                    end=time.monotonic()+timeout/1000
                    while time.monotonic()<end:
                        if page.evaluate(code):return
                        time.sleep(.08)
                    raise AssertionError((code,errors,page.locator('#vnotice').text_content(),page.inner_text('#vprogress')))
                page.goto(ui.url)
                wait_until("document.querySelector('#vvoice').options.length>4")
                def pick_music():
                    with page.expect_file_chooser() as fc:page.click('#vmusic')
                    fc.value.set_files(str(d/'song.wav'))
                    wait_until("music.readyState>1 && song?.name==='song.wav'")
                    page.evaluate("music.play()")
                    wait_until("music.currentTime>0.05")
                    page.evaluate("music.pause()")
                if '--long' in sys.argv:
                    long=next((desktop3.DATA/'sources').rglob('shared.mp4'))
                    pick=ui.select
                    ui.select=lambda kind:str(long)
                    page.click('#vpick')
                    wait_until('player.readyState>1')
                    ui.select=pick
                    page.click('#vout')
                    pick_music()
                    print('Long video + music',page.evaluate('player.duration'),flush=True)
                    page.click('[data-go=edit]')
                page.click('#vbrowsevoices')
                for name in app.omni_engine.VOICES:
                    button=page.locator(f'#vchoices [data-sample="{name}"]')
                    button.click()
                    wait_until("!demo.paused && demo.currentTime>0.05")
                    assert page.evaluate('playingName')==name
                    button.click()
                    assert page.evaluate("demo.paused && !playingName")
                page.click('[data-go=edit]')
                page.select_option('#vvoice',list(app.omni_engine.VOICES)[0])
                page.click('#vlisten')
                wait_until("!demo.paused && demo.currentTime>0.05")
                page.click('#vlisten')
                page.select_option('#vvoice','Giữ tiếng nhân vật')
                print('OmniVoice previews OK',flush=True)
                if '--preview' in sys.argv: page.screenshot(path='gui3-check.png')
                page.click('#vpick')
                wait_until("player.readyState>1 && player.duration<7")
                print('video',page.locator('#vtime').inner_text(),flush=True)
                page.select_option('#vmode','translate')
                assert page.locator('#vsub').is_visible() and 'mẫu' in page.inner_text('#vsub')
                with patch('contextual.checked',return_value=('Test',[(0,2,'Một'),(3,5,'Hai')],[],None)):
                    page.click('#vanalyze')
                    wait_until("document.querySelectorAll('#vlines button').length===2")
                page.locator('#vlines button').last.click()
                page.fill('#vline','Câu đã chỉnh')
                assert page.inner_text('#vsub')=='Câu đã chỉnh'
                page.click('#vsrt')
                wait_until("cues.length===1 && cues[0][2]==='Chào bạn'")
                page.fill('#vline','Chào VietClip')
                page.fill('#vtext','VietClip 3')
                page.click('[data-go=cover]')
                page.click('#vgenerate')
                page.click('#vsnap')
                wait_until("document.querySelector('#vframeinfo').textContent.length>0")
                page.click('#vout')
                pick_music()
                page.click('[data-q="720"]')
                page.click('[data-p="3"]')
                page.click('#vstart')
                wait_until("document.querySelector('#vjobs').innerText.includes('Đã xuất') || document.querySelector('#vjobs').innerText.includes('Lỗi')",timeout=40000)
                print(page.locator('#vjobs').inner_text()[:300])
                page.locator('#vjobs button').last.click()
                wait_until("document.querySelectorAll('#vplan .item').length===3")
                subs=next((d/'out').rglob('Full.srt')).read_text(encoding='utf8')
                assert 'Chào VietClip' in subs and 'phụ đề mẫu' not in subs
                print('Edited SRT OK',flush=True)
                assert page.locator('#vbook').is_disabled()
                for width in [1250,840,550]:
                    page.set_viewport_size(dict(width=width,height=850))
                    for tab in ['edit','voices','queue','cover','accounts','schedule','ai','history','output']:
                        page.locator('[data-go='+tab+']').click()
                        assert page.locator('#v'+tab).is_visible()
                        assert not page.locator('#vcstudio').evaluate('x=>x.scrollWidth>x.clientWidth'),(width,tab)
                assert not errors,errors
                browser.close()
                print('GUI + 3 outputs + schedule selection OK')
        except BaseException as exc:
            failures.append(exc)
        finally:root.after(0,root.quit)
    threading.Thread(target=run,daemon=True).start()
    app.tk.Misc.mainloop(root)
    ui.server.shutdown()
    ui.server.server_close()
    root.destroy()
    if failures:raise failures[0]
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    app.ff(d,'-f','lavfi','-i','testsrc2=s=320x180:r=25:d=6','-c:v','libx264','input.mp4')
    app.ff(d,'-f','lavfi','-i','sine=frequency=340:duration=1','song.wav')
    (d/'test.srt').write_text('1\n00:00:00,000 --> 00:00:03,000\nChào bạn\n',encoding='utf8')
    with patch.object(app,'OUT',d/'out'), patch.object(app.tk.Tk,'mainloop',test),patch.object(app.filedialog,'asksaveasfilename',return_value=str(d/'snap.png')):
        app.main()
    assert (d/'snap.png').stat().st_size>500


