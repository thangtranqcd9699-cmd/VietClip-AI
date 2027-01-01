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
                # One version number, shown in the title, the header and the footer
                wait_until("el('foot').textContent.includes(root.dataset.released)")
                assert page.title()=='VietClip '+desktop3.VERSION and page.locator('.head .tag').inner_text()==desktop3.VERSION and '{{' not in page.content()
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
                    page.click('[data-go=output]')
                    pick_music()
                    print('Long video + music',page.evaluate('player.duration'),flush=True)
                    page.click('[data-go=edit]')
                # Everything the old window offers is reachable from Studio
                for tab,ids in dict(edit='hide deep clean notes nolines',style='dub listen size text',output='quality strip',system='perf usage legacy',voices='myvoice mine',schedule='ytsettings gap').items():
                    page.evaluate('go',tab)
                    for name in ids.split():assert page.locator('#v'+name).count()==1 and page.locator('#v'+name).is_visible(),name
                # Four menu entries, three steps, and the menu returns to the step in use
                assert page.locator('nav button').count()==4 and page.locator('[data-group=make] [data-go]').count()==3
                page.evaluate("go('edit')")
                page.click('#vnextstep');assert page.locator('#vstep2').is_visible() and not page.locator('#vstep1').is_visible()
                page.click('#vnextstep');assert page.locator('#voutput').is_visible() and not page.locator('#vnextstep').is_visible()
                page.click('[data-nav=queue]');assert page.locator('#vqueue').is_visible()
                page.click('[data-nav=make]');assert page.locator('#voutput').is_visible()
                page.click('[data-nav=settings]');page.click('[data-go=system]')
                chosen=[]
                with patch.dict(root.performance,choose=chosen.append):
                    page.select_option('#vperf','Pro');page.wait_for_timeout(400)
                assert chosen==['Pro']
                page.evaluate("go('style')")
                base=dict(quality=1080,parts=1,mode='translate',loop=True,subs=True,pos=15,size=13,voice='Giữ tiếng nhân vật',title='',show=True,gain=100,clean=False,volume=15,strip=False)
                assert ui.options(base)[1][1:3]==[True,1] and ui.options(base)[1][6] is False
                off=ui.options(dict(base,hide=False,deep=False,dub=150))[1]
                assert off[1:3]==[False,1.5] and off[6] is True
                with patch.object(desktop3.personal,'PROFILE',d/'none.npz'):
                    try:ui.options(dict(base,voice=desktop3.personal.LABEL));raise AssertionError('voice')
                    except ValueError:pass
                page.click('#vbrowsevoices')
                for name in app.omni_engine.VOICES:
                    button=page.locator(f'#vchoices [data-sample="{name}"]')
                    button.click()
                    wait_until("!demo.paused && demo.currentTime>0.05")
                    assert page.evaluate('playingName')==name
                    button.click()
                    assert page.evaluate("demo.paused && !playingName")
                page.click('#vvoices [data-open=style]')
                page.select_option('#vvoice',list(app.omni_engine.VOICES)[0])
                page.click('#vlisten')
                wait_until("!demo.paused && demo.currentTime>0.05")
                page.click('#vlisten')
                page.select_option('#vvoice','Giữ tiếng nhân vật')
                print('OmniVoice previews OK',flush=True)
                if '--preview' in sys.argv: page.screenshot(path='gui3-check.png')
                page.click('[data-go=edit]')
                page.click('#vpick')
                wait_until("player.readyState>1 && player.duration<7")
                print('video',page.locator('#vtime').inner_text(),flush=True)
                page.select_option('#vmode','translate')
                assert page.locator('#vsub').is_visible() and 'mẫu' in page.inner_text('#vsub')
                with patch('contextual.checked',return_value=('Test',[(0,2,'Một'),(3,5,'Hai')],[(0,2,'一','','Một',''),(3,5,'二','','Hai','')],None)):
                    page.click('#vanalyze')
                    wait_until("document.querySelectorAll('#vlines textarea').length===2")
                assert page.locator('#vlines small').all_inner_texts()==['一','二']
                assert page.inner_text('#vanalyze')=='Dịch lại theo ghi chú'
                assert page.evaluate("settings().notes")==''
                page.fill('#vnotes','陈诺 = Trần Nặc. Hai bạn xưng tớ, gọi cậu.')
                assert 'Trần Nặc' in page.evaluate("settings().notes")
                page.locator('#vlines textarea').last.fill('từ '*40)
                assert '1 câu quá dài' in page.inner_text('#vprogress') and page.locator('#vlines .warn:visible').count()==1
                # Translating again reuses the recognised lines and sends the notes
                real,got=app.process,{}
                def fake(*a,settings=None,**k):
                    got.update(settings);settings['scene'].update(people={'陈诺':'Trần Nặc'},zh=[])
                    return 'Test',[(0,2,'Một'),(3,5,'Hai')],None
                page.once('dialog',lambda x:x.accept())
                app.process=fake
                try:
                    page.click('#vanalyze')
                    wait_until("!analyzing && cues[1][2]==='Hai'")
                finally:app.process=real
                assert 'xưng tớ' in got['notes'] and got['scene'] is ui.scene
                page.locator('#vlines textarea').first.focus();page.keyboard.press('Enter')
                assert page.evaluate("document.activeElement===el('lines').children[1].querySelector('textarea')")
                page.locator('#vlines textarea').last.fill('Câu đã\nchỉnh')
                assert page.inner_text('#vsub')=='Câu đã chỉnh'
                page.click('#vsrt')
                wait_until("cues.length===1 && cues[0][2]==='Chào bạn'")
                page.fill('#vlines textarea','Chào VietClip')
                page.click('[data-go=style]')
                page.fill('#vtext','VietClip 3')
                page.evaluate("go('cover')")
                page.click('#vgenerate')
                page.click('#vsnap')
                wait_until("document.querySelector('#vframeinfo').textContent.length>0")
                page.click('[data-go=output]')
                pick_music()
                page.click('[data-o=ngang]')
                assert '16:9' in page.inner_text('#vres') and page.evaluate("player.parentElement.classList.contains('flat')")
                page.click('[data-q="720"]')
                page.click('[data-p="3"]')
                page.click('#vstart')
                wait_until("document.querySelector('#vjobs').innerText.includes('Đã xuất') || document.querySelector('#vjobs').innerText.includes('Lỗi')",timeout=40000)
                print(page.locator('#vjobs').inner_text()[:300])
                made=next((d/'out').rglob('* - 01.mp4'))
                assert next(app.imageio_ffmpeg.read_frames(str(made)))['size']==(1280,720)
                opened=[]
                real_edit=ui.edit
                ui.edit=lambda a,v=None:opened.append(a) if a in ('open','show','openfolder') else real_edit(a,v)
                assert 'Đã xuất xong' in page.inner_text('#vfinished') and str(d/'out') in page.inner_text('#vfinished')
                for b in ('openvideo','openplace','openfolder'):page.click('#v'+b)
                page.wait_for_timeout(300);assert opened==['open','show','openfolder'],opened
                page.click('#vdismiss');page.evaluate('poll()');page.wait_for_timeout(300)
                assert not page.locator('#vfinished').is_visible()
                page.evaluate("jobs=>{ended=null;seen.set('e','Đang xuất');const s=state;state={...s,jobs:[{uid:'e',name:'Hỏng',state:'Lỗi',error:'Mất mạng'},...s.jobs]};drawEnd();state=s}")
                assert 'Mất mạng' in page.inner_text('#vfinished') and page.locator('#vtryagain').is_visible() and not page.locator('#vopenvideo').is_visible()
                page.evaluate('ended=null;drawEnd()')
                ui.edit=real_edit
                page.locator('#vjobs button').last.click()
                wait_until("document.querySelectorAll('#vplan .item').length===3")
                subs=next((d/'out').rglob('Full.srt')).read_text(encoding='utf8')
                assert 'Chào VietClip' in subs and 'phụ đề mẫu' not in subs
                print('Edited SRT OK',flush=True)
                assert page.locator('#vbook').is_disabled()
                for width in [1250,840,550]:
                    page.set_viewport_size(dict(width=width,height=850))
                    for tab in ['edit','style','voices','queue','cover','accounts','schedule','ai','history','system','output']:
                        page.evaluate('go',tab)
                        assert page.locator('#v'+('edit' if tab=='style' else tab)).is_visible()
                        assert not page.locator('#vcstudio').evaluate('x=>x.scrollWidth>x.clientWidth'),(width,tab)
                # Library: rename, keep split parts and scheduled files safe, remove from the list only
                page.set_viewport_size(dict(width=1250,height=900))
                def ask(cmd,**args):return page.evaluate("async([c,a])=>{try{await call(c,a);return ''}catch(e){return e.message}}",[cmd,args])
                uid=page.evaluate('state.jobs[0].uid')
                assert 'chia phần' in ask('rename',uid=uid,name='Khac')
                page.evaluate("u=>call('create',{...settings(),source:u,mode:'raw',now:false})",page.evaluate('source.id'))
                page.evaluate('poll()');page.wait_for_timeout(500)
                waiting=page.evaluate('state.jobs[0].uid')
                assert waiting!=uid and not ask('rename',uid=waiting,name='Tên mới')
                page.click('[data-nav=queue]');wait_until("el('jobs').innerText.includes('Tên mới')")
                page.once('dialog',lambda x:x.accept())
                page.locator('#vjobs .item').first.get_by_text('Bỏ khỏi danh sách').click()
                wait_until("!el('jobs').innerText.includes('Tên mới')")
                assert len(list((d/'out').rglob('*.mp4')))>=3
                # Choices come back after a restart, and a new link keeps them
                page.evaluate("go('style')")
                name=list(app.omni_engine.VOICES)[1]
                page.evaluate("el('mode').value='translate';el('mode').oninput()")
                page.select_option('#vvoice',name)
                page.evaluate("el('clean').checked=true;el('size').value=17;el('pos').value=22;el('volume').value=31;update()")
                page.wait_for_timeout(900)
                saved=ui.saved()
                assert saved[0][0]==name and saved[1][0] is True and saved[1][3].endswith('.m4a') and saved[1][4]==.31,saved
                assert {k:saved[1][8][k] for k in ('quality','parts','orient','pos','raw')}==dict(quality=720,parts=3,orient='ngang',pos=22,raw=False)
                page.reload()
                wait_until("prefs && el('voice').value===%r"%name)
                got=page.evaluate("({...settings(),song:song?.name})")
                assert (got['quality'],got['parts'],got['orient'],got['size'],got['pos'],got['volume'],got['clean'],got['mode'],got['song'])==(720,3,'ngang',17,22,31,True,'translate','song.wav'),got
                folder=d/'sources'/'x';folder.mkdir(parents=True)
                (folder/'shared.mp4').write_bytes((d/'input.mp4').read_bytes());(folder/'caption.txt').write_text('Link',encoding='utf8')
                app.ff(folder,'-f','lavfi','-i','color=red:s=90x160','-frames:v','1','cover_goc.jpg')
                ui.download=dict(asset=ui.register(folder/'shared.mp4','video','https://www.douyin.com/video/7706480529931905508'))
                wait_until("source?.cover && el('coverimg').naturalWidth===90")
                got=page.evaluate('settings()')
                assert (got['voice'],got['orient'],got['mode'],got['clean'],got['size'])==(name,'ngang','translate',True,17),got
                with patch.object(desktop3.filedialog,'asksaveasfilename',return_value=str(d/'bia.jpg')):
                    page.evaluate("go('output')");page.click('#vsavecover2');page.wait_for_timeout(500)
                assert (d/'bia.jpg').read_bytes()==(folder/'cover_goc.jpg').read_bytes()
                page.evaluate("go('queue')")
                page.fill('#vurl','https://www.douyin.com/video/7706480529931905511');page.click('#vadd')
                wait_until("state.jobs[0].state==='Chờ'")
                job=desktop3.export_queue.studio.read(app.OUT.parent/'library.json')[-1]
                assert job['config'][0][0]==name and job['config'][1][8]['orient']=='ngang' and job['config'][1][3],job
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


