"""Names, notes, meaning checks and dub timing. No network, no AI model."""
import tempfile,wave,math,struct
from pathlib import Path
from unittest.mock import patch
import requests,app,contextual,names,omni_engine

# Names and notes
assert names.hanviet('许佳宁')=='Hứa Giai Ninh' and names.hanviet('你好')==''
notes='陈诺, 诺诺 = Trần Nặc (nam sinh)\n许佳宁=Hứa Giai Ninh. Hai bạn xưng tớ, gọi cậu.'
cast=names.parse_notes(notes)
assert cast=={'陈诺':'Trần Nặc','诺诺':'Trần Nặc','许佳宁':'Hứa Giai Ninh'},cast
wide=names.expand(cast,'陈诺 佳宁 佳佳 诺哥')
assert wide=={'陈诺':'Trần Nặc','佳宁':'Giai Ninh','佳佳':'Giai Giai','诺哥':'anh Nặc'},wide
assert names.apply('佳佳没事吧',wide)=='Giai Giai 没事吧'
assert names.missing('陈诺走了','Anh ấy đi rồi',cast)==1
assert names.detect('陈诺走了 陈诺 王伟',lambda *a,**k:{'names':'陈诺，王伟，李娜'})=={'陈诺':'Trần Nặc'}

# Lost numbers and negatives
for zh,vi,n in [('2000字今晚交','Tối nay nộp bài',1),('2000字今晚交','Tối nay nộp 2.000 chữ',0),
        ('能不能先别说话','Có thể nói chuyện không',1),('先别说话','Nói chuyện đi',1),('先别说话','Đừng nói nữa',0),
        ('对不起','Xin lỗi',0),('我不是道歉了吗','Tớ xin lỗi rồi mà',0),('不错','Khá đấy',0)]:
    assert names.lost(zh,vi)==n,(zh,vi,names.lost(zh,vi))

# The user's pronouns win over ones the notes never mention
for zh,vi,want in [('我把你当小偷','Tôi tưởng anh là trộm','Tớ tưởng cậu là trộm'),('你见过他吗','Anh gặp anh ấy chưa','Cậu gặp anh ấy chưa'),
        ('你跟家里说','Anh nói với nhà mình','Cậu nói với nhà mình'),('诺哥你来','Anh Nặc, anh đến đi','Anh Nặc, cậu đến đi'),('他走了','Anh đi rồi','Anh đi rồi')]:
    assert names.address(zh,vi,notes)==want,(vi,names.address(zh,vi,notes))
assert names.address('我','Tôi','')=='Tôi'

# Timing: the pause after a line counts, up to 1.2 s
rows=[(0,1,'a'),(1.5,2.5,'b'),(9,10,'c')]
assert [round(names.window(rows,i,10),2) for i in range(3)]==[1.5,2.2,1]

# Translation uses names and notes, repairs a lost negative, and shortens only safely
lines=[(0,1,'陈诺先别说话',''),(1,2,'我还得写2000字检讨呢',''),(2,3,'快走吧','')]
seen=[]
def fake(data,ids,cpu=False,system=''):
    seen.append((data,system))
    if 'Số từ tối đa' in data:
        return {k:{'1':'Trần Nặc nói mau','2':'Tớ phải viết bản kiểm điểm','3':'Mau đi nhanh thôi nào'}[k] for k in ids}
    if 'Bản trước' in data.get('Công việc',''):return {k:'Trần Nặc, đừng nói nữa' for k in ids}
    return {k:{'1':'Trần Nặc nói đi','2':'Tớ còn phải viết bản kiểm điểm dài 2000 chữ nữa cơ mà','3':'Chúng ta hãy mau mau đi nhanh thôi'}[k] for k in ids}
with patch('contextual.ask',fake),patch('contextual.ready',return_value=True),patch('contextual.memory_for',return_value={}):
    people={}
    _,out,audit=contextual.translate_scene(lines,'',lambda m:None,False,notes,people,3)
texts=[x[2] for x in out]
assert texts[0]=='Trần Nặc, đừng nói nữa',texts
assert '2000' in texts[1],('shortening must not drop the number',texts)
assert texts[2]=='Mau đi nhanh thôi nào',texts
assert people['陈诺']=='Trần Nặc' and 'xưng tớ' in seen[0][1]
assert seen[0][0]['Dòng cần dịch']['1'].startswith('Trần Nặc')

# GPU first, CPU only when Ollama fails
calls=[]
class Reply:
    def __init__(self,ok):self.ok=ok
    def raise_for_status(self):
        if not self.ok:raise requests.HTTPError('out of memory')
    def json(self):return {'message':{'content':'{"1":"Chào"}'}}
def post(url,json=None,timeout=None):
    calls.append(json['options'].get('num_gpu'))
    return Reply(calls[-1]==0)
with patch('requests.post',post):assert contextual.ask({},['1'])=={'1':'Chào'}
assert calls==[None,0],calls

# The voice skips leading silence, runs into the pause, and hurried lines are reported
def tone(path,silence,seconds):
    with wave.open(str(path),'wb') as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(24000)
        w.writeframes(b''.join(struct.pack('<h',0 if i<silence*24000 else int(9000*math.sin(i*.09))) for i in range(int((silence+seconds)*24000))))
def render(rows,d,voice,log):
    tone(d/'omni0.wav',.6,1.5);tone(d/'omni1.wav',0,1.5)
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp);out=d/'out';out.mkdir()
    app.ff(d,'-f','lavfi','-i','testsrc2=s=180x320:r=25:d=5','-c:v','libx264','in.mp4')
    with patch('omni_engine.render',render):
        app.export(d/'in.mp4',d,out,[(1,2,'một hai ba bốn năm'),(4,4.6,'sáu bảy tám')],next(iter(omni_engine.VOICES.values())),0,lambda m:None,clean=False)
    raw=(d/'voice.raw').read_bytes()
    def loud(a,b):
        s=struct.unpack(f'<{round((b-a)*24000)}h',raw[2*round(a*24000):2*round(b*24000)])
        return max(map(abs,s))>3000
    assert loud(1.05,1.2),'leading silence not trimmed'
    assert loud(2.2,2.4),'voice was cut at the subtitle end'
    assert not loud(2.8,3.9)
    report=(out/'Cau doc nhanh.txt').read_text(encoding='utf-8-sig')
    assert 'sáu bảy tám' in report and 'một hai' not in report,report
print('Names, notes, meaning and timing OK')