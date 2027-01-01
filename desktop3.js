'use strict'
const el=id=>document.getElementById('v'+id),all=q=>Array.from(document.querySelectorAll(q))
const token=location.hash.slice(1)||sessionStorage.vc
sessionStorage.vc=token
history.replaceState(null,'','/')
const player=el('player'),music=el('audio'),movie=el('movie'),root=document.getElementById('vcstudio')
let state,source,song,cues=[],quality=1080,parts=1,tab='edit',idx=-1,busy=false,timer,outputNames=[],platformKey='',jobsKey='',accountsKey='',scheduleKey='',historyKey='',clientKey='',voiceNames=[],orient='doc',prefs=null,prefsKey='',prefsTimer
const pad=n=>String(n).padStart(2,'0')
function clock(x){x=Math.floor(x||0);return (x>=3600?pad(Math.floor(x/3600))+':':'')+pad(Math.floor(x/60)%60)+':'+pad(x%60)}
function node(parent,tag,text,cls=''){const n=document.createElement(tag);n.className=cls;n.textContent=text;parent.append(n);return n}
function act(p,label,handler,cls='mini'){const b=node(p,'button',label,cls);b.onclick=handler;return b}
function clear(id){const p=el(id);p.replaceChildren();return p}
function say(text){el('notice').textContent=text;el('notice').hidden=false;clearTimeout(timer);timer=setTimeout(()=>el('notice').hidden=true,8500)}
const connection=node(root,'div','Đã mất kết nối. Mở lại VietClip từ Desktop để kết nối lại.')
connection.id='vconnection';connection.hidden=true;root.prepend(connection)
async function call(action,params={}){
 const audio=action==='music'
 let response
 try{
  response=await fetch('/'+action,{method:'POST',headers:{'Content-Type':audio?'application/octet-stream':'application/json','X-VietClip':token},body:audio?params:JSON.stringify(params)})
  connection.hidden=true
 }catch{connection.hidden=false;throw Error(connection.textContent)}
 if(response.status===403)throw Error('Phiên đã đóng. Mở lại từ VietClip.')
 const result=await response.json()
 if(result.error)throw Error(result.error)
 return result.value
}
window.onunhandledrejection=e=>say(e.reason?.message||'Không kết nối được VietClip.')
const demo=new Audio()
let playingName='',generated=false,analyzing=false
function demoLabels(){
 for(const b of all('[data-sample]'))b.textContent=playingName&&b.dataset.sample===playingName?'■ Dừng':'▶ Nghe thử'
}
function stopDemo(){
 demo.pause()
 playingName=''
 demoLabels()
}
demo.onended=stopDemo
const demos=new Map()
async function listen(name){
 const same=playingName===name
 stopDemo()
 if(same)return
 player.pause();music.pause()
 playingName=name
 demoLabels()
 try{
  if(!demos.has(name)){
   const r=await fetch('/asset/'+state.samples[name])
   if(!r.ok)throw Error('Mẫu giọng không còn trong phiên này.')
   demos.set(name,URL.createObjectURL(new Blob([await r.arrayBuffer()],{type:'audio/wav'})))
  }
  if(playingName!==name)return
  demo.src=demos.get(name)
  await demo.play()
 }catch(err){
  if(err.name!=='AbortError'&&playingName===name){stopDemo();say(err instanceof TypeError?connection.textContent:'Không phát được mẫu '+name+' · '+err.message)}
 }
}
el('browsevoices').onclick=()=>go('voices')
el('listen').onclick=()=>listen(el('voice').value)
player.addEventListener('play',stopDemo)
// Menu groups, and which tab stays lit for pages opened from inside a step.
const groups={make:['edit','style','output','voices','cover'],queue:['queue'],schedule:['schedule'],settings:['accounts','ai','history','system']}
const parent={voices:'style',cover:'output'},last={make:'edit',settings:'accounts'}
const nextStep={edit:['style','Tiếp: giọng và chữ'],style:['output','Tiếp: xuất video']}
function go(page){
 stopDemo()
 tab=page
 const group=Object.keys(groups).find(k=>groups[k].includes(page)),lit=parent[page]||page
 last[group]=lit
 if(page!=='edit'&&page!=='style')player.pause()
 if(page!=='output')music.pause()
 all('section').forEach(x=>x.hidden=x.id!=='v'+(page==='style'?'edit':page))
 el('step1').hidden=page!=='edit';el('step2').hidden=page!=='style';el('sourcebar').hidden=page!=='edit'
 all('[data-group]').forEach(x=>x.hidden=x.dataset.group!==group)
 all('[data-nav]').forEach(x=>x.setAttribute('aria-pressed',x.dataset.nav===group))
 all('[data-go]').forEach(x=>x.setAttribute('aria-pressed',x.dataset.go===lit))
 el('nextstep').hidden=!nextStep[page]
 if(nextStep[page])el('nextstep').textContent=nextStep[page][1]+' →'
 window.scrollTo(0,0)
 update()
 if(page==='schedule')plan()
 poll()
}
all('[data-go],[data-open]').forEach(x=>x.onclick=()=>go(x.dataset.go||x.dataset.open))
all('[data-nav]').forEach(x=>x.onclick=()=>go(last[x.dataset.nav]||x.dataset.nav))
el('nextstep').onclick=()=>go(nextStep[tab][0])
root.classList.toggle('light',localStorage.vietclipTheme==='light')
el('theme').onclick=()=>{root.classList.toggle('light');localStorage.vietclipTheme=root.classList.contains('light')?'light':'dark';keep()}
function sourceChange(a){
 source=a;cues=[];idx=-1
 el('notes').value='';el('analyze').textContent='Tạo lời thoại Việt'
 generated=false;clear('lines');el('nolines').hidden=false;el('progress').textContent=''
 for(const v of [player,movie,el('poster')]){v.preload='metadata';v.src='/asset/'+a.id}
 document.querySelector('.project').textContent=a.name.slice(0,55)
 el('empty').hidden=true
 el('project').textContent=a.name
 el('text').value=''
 el('syn').value=el('posttitle').value=a.name.replace(/\.[^.]{2,4}$/,'').slice(0,80)
 el('prompt').value=el('desc').value=el('postdesc').value=''
 el('framehint').textContent=a.width+' × '+a.height+' · '+clock(a.seconds)
 // A new video keeps the chosen settings. Only lines that belonged to the last one are gone.
 if(el('mode').value==='srt'){el('mode').value=choice.mode;el('subs').checked=choice.subs}
 for(const id of ['orig','coverrow'])el(id).hidden=!a.cover
 for(const id of ['origimg','coverimg'])if(a.cover)el(id).src='/asset/'+a.cover
 el('moment').max=el('seek').max=Math.max(0,a.seconds-.05)
 el('moment').value=el('seek').value=0
 el('moment').disabled=el('snap').disabled=movie.hidden=false
 el('frameinfo').textContent=''
 el('stamp').textContent='00:00'
 clear('wave')
 update();frame()
}
// Choices other than the lines themselves are saved in VietClip, so they survive a restart.
let choice={mode:'translate',subs:true}
const kept={checks:['show','clean','hide','deep','strip','loop'],numbers:['size','pos','volume','gain','dub']}
function keep(){
 if(!prefs)return
 const mode=el('mode').value
 if(mode!=='srt')choice={mode,subs:el('subs').checked}
 else if(choice.mode!=='raw')choice.subs=el('subs').checked
 const now={...choice,voice:el('voice').value,quality,parts,orient,music:song?.id||'',songname:song?.name||'',theme:root.classList.contains('light')?'light':'dark'}
 for(const id of kept.checks)now[id]=el(id).checked
 for(const id of kept.numbers)now[id]=+el(id).value
 const key=JSON.stringify(now)
 if(key===prefsKey)return
 const first=!prefsKey
 prefsKey=key
 if(first)return
 clearTimeout(prefsTimer)
 prefsTimer=setTimeout(()=>{prefsTimer=0;call('prefs',now)},400)
}
function flushPrefs(){
 if(!prefsTimer)return
 clearTimeout(prefsTimer);prefsTimer=0
 return fetch('/prefs',{method:'POST',keepalive:true,headers:{'Content-Type':'application/json','X-VietClip':token},body:prefsKey}).catch(()=>{})
}
window.addEventListener('pagehide',flushPrefs)
function restore(p,music){
 if(p.mode){el('mode').value=p.mode;choice={mode:p.mode,subs:p.subs!==false};el('subs').checked=choice.subs}
 if(voiceNames.includes(p.voice))el('voice').value=p.voice
 if([720,1080,2160].includes(p.quality))quality=p.quality
 if([1,2,3].includes(p.parts))parts=p.parts
 if(['doc','ngang','goc'].includes(p.orient))orient=p.orient
 for(const id of kept.checks)if(typeof p[id]==='boolean')el(id).checked=p[id]
 for(const id of kept.numbers)if(typeof p[id]==='number')el(id).value=p[id]
 if(p.theme)root.classList.toggle('light',p.theme==='light')
 if(music)useSong(music)
 prefs=p
}
async function saveCover(){const dest=await call('savecover',{cover:source.cover});if(dest)say('Đã lưu '+dest)}
el('savecover').onclick=el('savecover2').onclick=saveCover
el('source').onclick=el('pick').onclick=el('empty').onclick=async()=>{const a=await call('pick',{kind:'video'});if(a)sourceChange(a)}
el('load').onclick=async()=>{await call('load',{url:el('link').value});say('Đang tải video gốc…')}
el('profile').onclick=()=>call('profile',{url:el('link').value})
el('legacy').onclick=()=>call('legacy')
el('folder').onclick=async()=>{await call('folder');poll()}
el('srt').onclick=async()=>{
 if(!source)return say('Chọn video trước khi nhập phụ đề.')
 const lines=await call('pick',{kind:'srt'})
 if(!lines)return
 applyLines(lines,false)
}
el('analyze').onclick=async()=>{
 if(!source)return say('Chọn video trước.')
 if(cues.length&&!confirm('Thay lời thoại đang chỉnh sửa bằng bản dịch mới?'))return
 const current=source
 analyzing=true;el('analyze').disabled=el('srt').disabled=el('start').disabled=true
 el('progress').textContent='Đang chuẩn bị…'
 try{
  await call('analyze',{source:current.id,notes:el('notes').value,deep:el('deep').checked})
  while(source===current){
   const job=await call('analysis',{source:current.id})
   if(source!==current)return
   if(job.error)throw Error(job.error)
   if(!job.busy){
    if(job.title&&!el('text').value)el('text').value=job.title
    if(!el('notes').value.trim())el('notes').value=Object.entries(job.people||{}).map(([zh,vi])=>zh+' = '+vi).join('\n')
    applyLines(job.cues,true,job.zh)
    el('analyze').textContent='Dịch lại theo ghi chú'
    return
   }
   el('progress').textContent=job.message
   await new Promise(resolve=>setTimeout(resolve,1200))
  }
 }catch(e){if(source===current)el('progress').textContent=e.message}
 finally{analyzing=false;el('analyze').disabled=el('srt').disabled=false;el('start').disabled=el('music').disabled}
}
function applyLines(lines,auto,zh=[]){
 if(!lines?.length)throw Error('Không tìm thấy lời thoại.')
 player.pause()
 generated=auto;cues=lines;el('mode').value='srt';el('subs').checked=true;idx=-1;player.currentTime=cues[0][0]
 const list=clear('lines')
 el('nolines').hidden=true
 cues.forEach((c,i)=>{
  const row=node(list,'div','','cue')
  act(row,clock(c[0]),()=>pick(i),'time').title='Xem câu này trong video'
  const body=node(row,'div','','colfill')
  if(zh[i])node(body,'small',zh[i]).lang='zh'
  const text=node(body,'textarea',c[2])
  text.rows=1;text.maxLength=512;text.setAttribute('aria-label','Câu '+(i+1)+', '+clock(c[0]))
  text.onfocus=()=>pick(i)
  text.onkeydown=e=>{
   if(e.key!=='Enter'||e.isComposing)return
   e.preventDefault();list.children[i+1]?.querySelector('textarea').focus()
  }
  text.oninput=()=>{c[2]=text.value.replace(/\s*\n\s*/g,' ');countLong();frame()}
  node(body,'span','Quá dài so với thời gian nói','warn')
 })
 countLong()
 let p=clear('wave')
 for(let [a,b] of cues.slice(0,5000)){
  let i=node(p,'i','');i.style.left=a/source.seconds*100+'%';i.style.width=(b-a)/source.seconds*100+'%'
 }
 update();frame()
}
// Same estimate as names.py: natural reading time against the time before the next line.
function tooLong(i){
 const [a,b,t]=cues[i],stop=cues[i+1]?.[0]??source.seconds
 const room=Math.max(b-a,Math.min(stop,b+1.2)-a,.6)
 return .25+.265*t.trim().split(/\s+/).length>room*1.35
}
function pick(i){
 player.pause();el('mode').value='srt'
 if(idx!==i)player.currentTime=cues[i][0]+.01
 update()
}
function countLong(){
 let n=0
 cues.forEach((_,i)=>{const long=tooLong(i);n+=long;el('lines').children[i].querySelector('.warn').hidden=!long})
 el('progress').textContent=cues.length+' câu · '+(n?n+' câu quá dài so với thời gian nói, nên rút gọn.':'Bấm vào câu để sửa, Enter để sang câu kế.')
}
function frame(){
 let t=player.currentTime||0
 el('time').textContent=clock(t)+' / '+clock(source?.seconds)
 el('seek').value=t
 el('needle').style.left=(source?t/source.seconds*100:0)+'%'
 const next=el('mode').value==='srt'?cues.findIndex(c=>c[0]<=t&&c[1]>t):-1
 if(next!==idx){
  const list=el('lines')
  list.children[idx]?.classList.remove('active')
  idx=next
  const row=list.children[idx]
  if(row){
   row.classList.add('active')
   if(!player.paused)list.scrollTop+=row.getBoundingClientRect().top-list.getBoundingClientRect().top-45
  }
 }
 const sample=source&&player.paused&&idx<0&&el('subs').checked&&el('mode').value!=='raw'
 el('sub').textContent=idx>=0?cues[idx][2]:sample?'Đây là phụ đề mẫu':''
 el('hint').textContent=!el('subs').checked?'Đã tắt phụ đề':sample?'Chữ mẫu chỉ để căn vị trí':el('mode').value==='raw'?'Chưa tạo lời thoại':''
}
player.addEventListener('pause',frame)
player.addEventListener('play',frame)
player.addEventListener('seeked',frame)
player.ontimeupdate=frame
player.onplay=()=>el('play').textContent='Ⅱ'
player.onpause=()=>el('play').textContent='▶'
player.onerror=()=>say('Không xem trước được định dạng này. Bạn vẫn có thể thử xuất bằng FFmpeg.')
el('play').onclick=()=>source?(player.paused?player.play():player.pause()):el('pick').click()
el('seek').step=.05
el('seek').oninput=()=>{if(source)player.currentTime=+el('seek').value}
for(let step of [-1,1])el(step===1?'next':'prev').onclick=()=>{
 let t=player.currentTime
 let line=step===1?cues.find(c=>c[0]>t+.08):cues.slice().reverse().find(c=>c[0]<t-.08)
 if(source)player.currentTime=Math.max(0,line?line[0]:t+step*5)
}
function settings(){
 return {generated,notes:el('notes').value,source:source?.id,name:source?.name,quality,parts,orient,mode:el('mode').value,cues:el('mode').value==='srt'?cues:[],music:song?.id,
 voice:el('voice').value,title:el('text').value,show:el('show').checked,subs:el('subs').checked,
 clean:el('clean').checked,hide:el('hide').checked,deep:el('deep').checked,strip:el('strip').checked,loop:el('loop').checked,
 ...Object.fromEntries(['size','pos','volume','gain','dub'].map(id=>[id,+el(id).value]))}
}
const isFlat=()=>orient==='ngang'||(orient==='goc'&&!!source&&source.width>source.height)
function update(){
 const o=settings(),duration=source?.seconds||0,flat=isFlat(),shape=flat?'16:9':'9:16'
 player.parentElement.classList.toggle('flat',flat)
 // One highlighted button at a time: choose a video first, then move on.
 el('pick').className=source?'soft':'primary'
 el('nextstep').className='push '+(source?'primary':'soft')
 el('title').textContent=o.show?o.title:''
 el('text').disabled=!o.show
 el('subs').disabled=false
 el('listen').disabled=!state?.samples?.[o.voice]||o.mode==='raw'
 el('listen').title=el('listen').disabled?'Chọn một giọng có mẫu để nghe thử.':''
 el('hide').disabled=o.mode==='raw'||(o.mode==='srt'&&!generated)
 el('deep').disabled=o.mode==='raw'
 el('dub').disabled=o.mode==='raw'||o.voice==='Giữ tiếng nhân vật'
 el('listen').dataset.sample=o.voice
 el('sub').hidden=!o.subs||o.mode==='raw'
 el('sub').style.bottom=o.pos+'%';scaleSub()
 for(let id of ['size','pos','volume','gain','dub'])el(id+'val').textContent=o[id]+(id==='size'?' px':'%')
 player.volume=o.gain/100;music.volume=o.volume/100;music.loop=o.loop
 el('previewres').textContent=shape+' · '+quality+'p'
 el('res').textContent=(flat?quality*16/9+' × '+quality:quality+' × '+quality*16/9)+' px · '+shape+' · MP4'+(flat?' · Facebook Reels cần video dọc':'')
 el('orienthint').textContent=source?'Video này: '+(source.width>source.height?'ngang':'dọc'):'Tự chọn từng video'
 all('[data-o]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.o===orient))
 el('summary').textContent=clock(duration)+' · '+quality+'p · '+(song?'Có nhạc':'Không nhạc')
 el('length').textContent=clock(duration)
 all('[data-q]').forEach(b=>b.setAttribute('aria-pressed',+b.dataset.q===quality))
 all('[data-p]').forEach(b=>{b.setAttribute('aria-pressed',+b.dataset.p===parts);b.querySelector('small').textContent=clock(duration/+b.dataset.p)+' / tệp'})
 let bar=clear('bar'),files=clear('files')
 el('count').textContent=parts+' MP4'
 for(let i=0;i<parts;i++){
  node(bar,'span',clock(duration/parts))
  let row=node(files,'div','','item')
  node(row,'span',pad(i+1),'initial')
  let d=node(row,'div','','colfill')
  node(d,'b',parts===1?'Toàn bộ video':'Phần '+(i+1))
  node(d,'div',clock(duration*i/parts)+' – '+clock(duration*(i+1)/parts),'time')
 }
 el('start').textContent=source?'Xuất '+parts+' video':'Chọn video để xuất'
 if(tab==='voices'){
  let list=clear('choices')
  voiceNames.forEach((name,i)=>{let row=node(list,'div','','item');node(row,'b',name)
   if(state.samples?.[name])act(row,'▶ Nghe thử',()=>listen(name)).dataset.sample=name
   act(row,name===o.voice?'✓ Đang chọn':'Chọn',()=>{
   el('voice').value=name
   if(o.mode==='raw'&&name!=='Giữ tiếng nhân vật'){el('mode').value='translate';el('subs').checked=true}
   update()
  },'pick push').setAttribute('aria-pressed',name===o.voice)})
 }
 demoLabels()
 frame()
 keep()
}
for(const k of ['text','show','subs','size','pos','volume','gain','dub','hide','deep','mode','loop','voice','clean','strip'])el(k).oninput=update
function scaleSub(){
 const h=player.parentElement.clientHeight
 el('sub').style.fontSize=Math.round(+el('size').value*.77)*(isFlat()?1.45:1)*h/288*.88+'px'
}
new ResizeObserver(scaleSub).observe(player.parentElement)
el('mode').oninput=()=>{
 const mode=el('mode').value
 el('subs').checked=mode!=='raw'
 if(mode==='raw')el('voice').value='Giữ tiếng nhân vật'
 update()
}
el('subs').oninput=()=>{
 if(el('subs').checked&&el('mode').value==='raw')el('mode').value=cues.length?'srt':'translate'
 update()
}
el('voice').oninput=()=>{
 stopDemo()
 if(el('mode').value==='raw'&&el('voice').value!=='Giữ tiếng nhân vật'){
  el('mode').value='translate'
  el('subs').checked=true
  say('Đã bật Dịch Trung → Việt để lồng tiếng.')
 }
 update()
}
all('[data-q]').forEach(b=>b.onclick=()=>{quality=+b.dataset.q;update()})
all('[data-o]').forEach(b=>b.onclick=()=>{orient=b.dataset.o;update()})
all('[data-p]').forEach(b=>b.onclick=()=>{parts=+b.dataset.p;update()})
el('music').onclick=()=>el('musicfile').click()
el('musicfile').onchange=async e=>{
 const file=e.target.files[0];if(!file)return
 e.target.value=''
 if(!file.size||file.size>512*1024*1024)return say('Chọn tệp nhạc không rỗng, tối đa 512 MB.')
 const b=el('music')
 b.disabled=el('start').disabled=true;b.textContent='Đang đọc nhạc…'
 try{
  const a=await call('music',file)
  song={...a,name:file.name};music.src='/asset/'+a.id;music.hidden=el('remove').hidden=false
  update()
 }finally{b.disabled=false;el('start').disabled=analyzing;b.textContent=song?.name||'Chọn nhạc từ máy'}
}
music.onerror=()=>{if(song&&music.hasAttribute('src'))say('Không phát được nhạc. Hãy kiểm tra kết nối VietClip hoặc chọn tệp khác.')}
function useSong(a){song=a;music.src='/asset/'+a.id;music.hidden=el('remove').hidden=false;el('music').textContent=a.name;update()}
el('stock').onclick=()=>useSong({...state.stock,name:'Piano • Mèo tinh nghịch'})
el('myvoice').onclick=()=>call('myvoice')
el('perf').onchange=async()=>{await call('performance',{mode:el('perf').value});poll()}
el('remove').onclick=()=>{music.pause();music.removeAttribute('src');music.load();music.hidden=el('remove').hidden=true;song=null;el('music').textContent='Chọn nhạc từ máy';update()}
el('start').onclick=async()=>{
 if(!source)return el('pick').click()
 el('start').disabled=true
 try{await call('create',{...settings(),now:true});go('queue')}finally{el('start').disabled=analyzing||el('music').disabled}
}
el('add').onclick=async()=>{
 let data=settings()
 // Lines and title belong to the open video. Everything else applies to the new links.
 if(data.mode==='srt')Object.assign(data,choice)
 if(source)data.title=''
 await call('create',{...data,cues:[],generated:false,url:el('url').value,source:null,notes:'',now:false})
 el('url').value='';poll()
}
el('all').onclick=()=>call('start',{value:state.jobs.filter(j=>j.state==='Chờ').map(j=>j.uid)})
el('pause').onclick=()=>call('pause')
el('canceljob').onclick=()=>call('cancel')
el('moment').oninput=e=>{el('stamp').textContent=clock(+e.target.value);movie.currentTime=+e.target.value}
el('snap').onclick=async()=>{let dest=await call('thumb',{source:source.id,time:+el('moment').value});if(dest)el('frameinfo').textContent='Đã lưu '+dest}
el('generate').onclick=()=>{
 let text=el('syn').value.trim()||source?.name||''
 if(!text)return say('Nhập nội dung chính trước.')
 let title=el('text').value.trim()
 el('prompt').value='Thiết kế thumbnail '+el('aspect').value+' theo khung hình gốc đính kèm. Giữ nhận diện nhân vật, bối cảnh và trang phục. Câu chuyện: '+text+' Chọn khoảnh khắc giàu cảm xúc, tách chủ thể khỏi nền, màu điện ảnh, tương phản cao. '+(title&&el('show').checked?'Chèn chữ “'+title+'” trắng và vàng viền tối, tránh che mặt.':'Không chèn chữ.')+' Giữ khoảng trống 15% mép dưới và 12% mép phải.'
 el('desc').value=text+'\n\nBạn ấn tượng nhất với khoảnh khắc nào? Chia sẻ ở phần bình luận nhé!\n#PhimNgan #Vietsub'
 el('postdesc').value=el('desc').value;el('copied').textContent='Gợi ý theo mẫu, dùng cùng ảnh gốc trong công cụ AI bạn chọn.'
}
el('desc').oninput=()=>el('postdesc').value=el('desc').value
el('postdesc').oninput=()=>el('desc').value=el('postdesc').value
all('[data-copy]').forEach(b=>b.onclick=async()=>{await navigator.clipboard.writeText(el(b.dataset.copy).value);el('copied').textContent='Đã sao chép.'})
// Tell the person how an export ended, on whatever page they are.
const seen=new Map()
let ended=null
function drawEnd(){
 for(const j of state.jobs){
  if(['Đang xuất','Tạm dừng'].includes(seen.get(j.uid))&&['Đã xuất','Lỗi'].includes(j.state))ended=j.uid
  seen.set(j.uid,j.state)
 }
 const j=state.jobs.find(x=>x.uid===ended&&['Đã xuất','Lỗi'].includes(x.state))
 el('finished').hidden=!j
 if(!j)return
 const bad=j.state==='Lỗi'
 el('finished').classList.toggle('bad',bad)
 el('finishedtitle').textContent=(bad?'Chưa xuất được: ':'Đã xuất xong: ')+j.name
 el('finishedtext').textContent=bad?j.error:'Lưu tại '+j.folder+(j.spare?' · Dịch vụ giọng đọc chập chờn nên một số câu dùng giọng có sẵn trên máy, xem Cau doi giong.txt':'')
 el('openvideo').hidden=el('openplace').hidden=bad
 el('tryagain').hidden=!bad||state.running
}
el('openvideo').onclick=()=>call('open',{value:ended})
el('openplace').onclick=()=>call('show',{value:ended})
el('tryagain').onclick=async()=>{await call('start',{value:[ended]});poll()}
el('dismiss').onclick=()=>{ended=null;el('finished').hidden=true}
el('openfolder').onclick=()=>call('openfolder')
function drawQueue(){
 drawEnd()
 el('runbar').hidden=!state.running
 el('runbar').value=state.progress
 let key=JSON.stringify(state.jobs)
 el('msg').textContent=(state.running?state.progress+'% · ':'')+state.message
 el('all').disabled=state.running||!state.jobs.some(j=>j.state==='Chờ')
 el('canceljob').disabled=el('pause').disabled=!state.running
 if(key===jobsKey)return
 jobsKey=key
 let list=clear('jobs')
 node(list,'h3','Thư viện · '+state.jobs.length+' video')
 let prev=el('publishfile').value,choice=clear('publishfile')
 choice.add(new Option('Chọn video đã xuất',''))
 for(let job of state.jobs){
  let row=node(list,'div','','item'),d=node(row,'div','','colfill')
  node(d,'b',job.name)
  node(d,'div',job.state+(job.error?' · '+job.error:job.folder?' · '+job.folder:''),job.error?'failed':'muted')
  const locked=['Đang xuất','Tạm dừng'].includes(job.state)
  if(job.ready)act(row,'▶ Mở video',()=>call('open',{value:job.uid}))
  if(!locked){
   act(row,'Đổi tên',async()=>{const name=prompt('Tên video',job.name);if(name?.trim()){await call('rename',{uid:job.uid,name});poll()}})
   act(row,'Bỏ khỏi danh sách',async()=>{if(confirm('Bỏ “'+job.name+'” khỏi danh sách? File đã xuất vẫn giữ trên máy.')){await call('remove',{uid:job.uid});poll()}})
  }
  if(job.ready){
   choice.add(new Option(job.name,job.uid))
   act(row,'Mở thư mục',()=>call('show',{value:job.uid}))
   act(row,'Hẹn giờ',()=>{choice.value=job.uid;el('posttitle').value=job.name.replace(/ - 01$/,'').slice(0,80);go('schedule');loadOutputs()})
  }else if(!state.running&&['Chờ','Lỗi','Đã hủy'].includes(job.state))act(row,job.state==='Chờ'?'Xuất':'Xuất lại',()=>call('start',{value:[job.uid]}),'soft')
 }
 choice.value=prev
}
let tasksKey=''
function drawAI(){
 el('api').checked=state.api
 el('auto').checked=state.auto
 const planned=JSON.stringify(state.tasks)
 if(planned!==tasksKey){
  tasksKey=planned
  const list=clear('tasks')
  if(!state.tasks.length)node(list,'p','Chưa có lịch. Nhờ Claude hẹn giờ xuất video.','muted')
  for(const t of state.tasks){
   const row=node(list,'div','','item'),d=node(row,'div','','colfill')
   node(d,'b',t.at+' · '+t.videos+' video');node(d,'div',(t.title?t.title+' · ':'')+t.state,'muted')
   if(t.state==='Chờ')act(row,'Hủy lịch',async()=>{await call('untask',{id:t.id});poll()})
  }
 }
 const key=JSON.stringify([state.api,state.clients])
 if(key!==clientKey){
  clientKey=key
  const list=clear('clients')
  if(!state.clients.length)node(list,'p',state.api?'Đang chờ yêu cầu từ AI. Duyệt kết nối trong cửa sổ VietClip.':'Bật API để nhận yêu cầu kết nối.','muted')
  for(let c of state.clients){
   const row=node(list,'div','','item'),d=node(row,'div','','colfill')
   node(d,'b',c.id);node(d,'div',c.state+(c.saved?' · Đã ghi nhớ':'')+(c.publish?' · Được đặt lịch đăng':''),'muted')
   if(c.state==='Đã cấp quyền')act(row,'Thu hồi quyền',async()=>{await call('revoke',{id:c.id});poll()})
  }
 }
 if(state.history&&JSON.stringify(state.history)!==historyKey){
  historyKey=JSON.stringify(state.history)
  let list=clear('logs')
  if(!state.history.length)node(list,'p','Chưa có lịch sử.')
  for(let [time,name,cmd,result] of state.history){
   let row=node(list,'div','','log')
   node(row,'span',time,'time');let d=node(row,'div','');node(d,'b',name);node(d,'div',cmd,'muted');node(row,'small',result)
  }
 }
}
el('auto').onchange=async()=>{await call('autoai',{on:el('auto').checked});poll()}
el('api').onchange=async()=>{await call('ai',{on:el('api').checked});poll()}
const sites={yt:'▶',tt:'♪',fb:'f'}
function drawWeb(ch){
 const list=clear('web')
 for(const w of ch.web){
  const row=node(list,'div','','item')
  node(row,'span',sites[w.id],'brand '+w.id)
  const d=node(row,'div','','colfill')
  node(d,'b',w.name);node(d,'div',ch.signing===w.id?'Đang chờ bạn đăng nhập':w.linked?'Đã đăng nhập'+(w.who?' · '+w.who:''):'Chưa đăng nhập','muted')
  if(ch.signing===w.id)act(row,'Tôi đã đăng nhập xong',()=>call('webdone'),'primary')
  else{
   act(row,w.linked?'Đăng nhập lại':'Đăng nhập',async()=>{await call('weblogin',{site:w.id});poll()},w.linked?'mini':'soft').disabled=ch.login
   if(w.linked)act(row,'Đăng xuất',async()=>{if(confirm('Xóa phiên '+w.name+' trên máy và hủy lịch chờ của kênh này?')){await call('weblogout',{site:w.id});poll()}}).disabled=ch.login
  }
 }
}
el('webauto').onchange=async()=>{
 const on=el('webauto').checked
 if(on&&!confirm('VietClip sẽ tự bấm Đăng khi đến giờ, không dừng lại cho bạn xem. Bật?')){el('webauto').checked=false;return}
 await call('webauto',{on});poll()
}
const labels={yt:'YouTube',fb:'Facebook Reels'}
function drawAccounts(){
 const ch=state.channels
 el('note').textContent=ch.note;el('note').hidden=!ch.note
 el('webauto').checked=ch.webauto
 let key=JSON.stringify([ch.accounts,ch.configured,ch.login,ch.signing,ch.web])
 if(key!==accountsKey){
  accountsKey=key
  const picked=new Set(all('#vplatforms input:checked').map(c=>c.value))
  let list=clear('connections'),platforms=clear('platforms')
  const offer=(value,text)=>{
   const label=node(platforms,'label','','item')
   node(label,'span',text,'colfill')
   const c=node(label,'input','');c.type='checkbox';c.value=value;c.checked=picked.has(value);c.onchange=plan
  }
  drawWeb(ch)
  for(const w of ch.web)if(w.linked)offer('web:'+w.id,w.name+(w.who?' · '+w.who:'')+' · Trình duyệt')
  for(const [p,name] of Object.entries(labels)){
   let matches=ch.accounts.filter(a=>a.platform===p)
   let row=node(list,'div','','item')
   node(row,'span',p==='fb'?'f':'▶','brand '+p)
   let d=node(row,'div','','colfill')
   node(d,'b',name)
   let ok=ch.configured.includes(p)
   node(d,'div',matches.length?matches.map(a=>a.name).join(', '):ok?'Sẵn sàng đăng nhập':'Cần cấu hình OAuth','muted')
   if(!matches.length){
    act(row,'Chọn JSON',()=>call('setup',{platform:p})).disabled=ch.login
    act(row,'Đăng nhập '+(p==='yt'?'Google':'Facebook'),()=>call('link',{platform:p}),'primary').disabled=!ok||ch.login
   }else act(row,'Ngắt liên kết',async()=>{if(confirm('Xóa liên kết trên máy và hủy lịch chờ của '+name+'?'))await call('unlink',{platform:p})})
   for(const a of matches)offer(p+':'+a.id,name+' · '+a.name)
  }
  if(!ch.accounts.length)act(platforms,'Đăng nhập tài khoản',()=>go('accounts'))
  plan()
 }
 let schedule=JSON.stringify(ch.schedule)
 if(schedule!==scheduleKey){
  scheduleKey=schedule
  const list=clear('booked')
  for(const j of ch.schedule){
   const r=node(list,'div','','item'),d=node(r,'div','','colfill')
   node(d,'b',j.title);node(d,'div',j.dest+' · '+vnTime(j.at)+' · '+(j.hint||j.state),'muted')
   if(j.state==='Chờ')act(r,'Hủy lịch',async()=>{if(confirm('Hủy lịch đăng bài này?'))await call('unschedule',{uid:j.uid})})
  }
 }
}
function vnTime(at){return new Date(at*1000).toLocaleString('vi-VN',{timeZone:'Asia/Ho_Chi_Minh',dateStyle:'short',timeStyle:'short'})}
function booking(){
 return {uid:el('publishfile').value,targets:all('#vplatforms input:checked').map(c=>c.value),gap:+el('gap').value,
 at:Date.parse(el('date').value+'+07:00')/1000,title:el('posttitle').value.trim(),desc:el('postdesc').value,
 privacy:el('privacy').value,kids:el('kids').checked,synthetic:el('synthetic').checked}
}
const isYoutube=x=>x.startsWith('yt:')||x==='web:yt'
function plan(){
 let b=booking(),list=clear('plan')
 const youtube=b.targets.some(isYoutube)
 for(const id of ['privacy','kids','synthetic'])el(id).disabled=!youtube
 el('ythint').hidden=youtube
 el('gap').disabled=outputNames.length<=1
 for(let i=0;i<outputNames.length;i++){
  let row=node(list,'div','','item'),d=node(row,'div','','colfill')
  node(d,'b',vnTime(b.at+i*b.gap*60));node(d,'div',outputNames[i],'muted')
 }
 const late='Chọn giờ trong tương lai để đặt lịch, hoặc bấm Đăng ngay.'
 const invalid=!b.uid||!outputNames.length?'Chọn một lượt đã xuất.':!b.targets.length?'Chọn kênh trước khi đặt lịch.':!b.title?'Cần nhập tiêu đề.':!(b.at>Date.now()/1000+10)?late:''
 el('result').textContent=invalid
 el('book').disabled=!!invalid
 el('postnow').disabled=!!invalid&&invalid!==late
}
async function loadOutputs(){
 let uid=el('publishfile').value
 outputNames=[];plan()
 if(uid){
  let files=await call('outputs',{uid})
  if(uid===el('publishfile').value){outputNames=files;plan()}
 }
}
el('date').value=new Date(Date.now()+8*3600000).toISOString().slice(0,16)
el('publishfile').onchange=loadOutputs
for(let id of ['date','gap','posttitle'])el(id).oninput=plan
el('book').onclick=()=>book(booking())
el('postnow').onclick=()=>book({...booking(),at:Math.ceil(Date.now()/1000)+20},true)
async function book(b,now){
 const names=all('#vplatforms input:checked').map(c=>c.parentNode.textContent+(!isYoutube(c.value)?' (công khai)':' ('+el('privacy').selectedOptions[0].text+')'))
 if(!confirm((now?'Đăng ngay ':'Đặt lịch tự động tải ')+outputNames.length+' video lên '+names.join(', ')+'?\n'+b.title+'\n'+outputNames.map((n,i)=>n+' · '+vnTime(b.at+b.gap*60*i)).join('\n')))return
 el('book').disabled=el('postnow').disabled=true
 try{const n=await call('schedule',b);say(now?'Bắt đầu đăng trong khoảng nửa phút. Theo dõi ở cuối trang này.':'Đã lưu '+n+' lịch trên máy.');poll()}finally{plan()}
}
el('exit').onclick=async()=>{
 if(confirm('Thoát cả dịch vụ VietClip? Lịch đăng sẽ không chạy khi ứng dụng tắt.')){await flushPrefs();await call('exit');window.close()}
}
async function poll(){
 if(busy)return
 busy=true
 try{
  state=await call('state',{history:tab==='history'})
  if(!voiceNames.length){
   voiceNames=state.voices
   let v=clear('voice');for(let name of voiceNames)v.add(new Option(name,name))
   v.value='Giữ tiếng nhân vật'
   restore(state.prefs||{},state.song)
   update()
  }
  const perf=state.performance
  if(!el('perf').options.length)for(const m of perf.modes)el('perf').add(new Option(m==='Auto'?'Tự động':m,m))
  if(document.activeElement!==el('perf'))el('perf').value=perf.mode
  el('usage').textContent=perf.usage+' · '+perf.threads+' luồng CPU'
  el('stock').hidden=!state.stock
  el('mine').textContent=state.mine?'Đã lưu. Chọn “Giọng của tôi • AI” trong danh sách để dùng.':'Chưa có. Thu âm 12 giây hoặc chọn tệp mẫu, xử lý ngay trên máy.'
  el('outputfolder').textContent='Lưu tại '+state.folder
  el('foot').textContent=state.running?state.progress+'% · '+state.message:'VietClip '+root.dataset.version+' · '+root.dataset.released+' · Xử lý trên máy'
  el('load').disabled=!!state.download?.busy
  el('load').textContent=state.download?.busy?'Đang tải…':'Tải video'
  if(state.download&&!state.download.busy){
    if(state.download.asset){
     sourceChange({...state.download.asset,remote:true})
     say(source.cover?'Đã tải video và ảnh bìa gốc.':'Đã tải video. Nguồn này không cho lấy ảnh bìa gốc.')
    }
    else say(state.download.error)
    await call('ack')
  }
  drawQueue();drawAI();drawAccounts()
 }finally{busy=false}
}
go('edit')
setInterval(()=>poll().catch(()=>{el('foot').textContent='Đã mất kết nối. Mở lại VietClip.'}),1800)
