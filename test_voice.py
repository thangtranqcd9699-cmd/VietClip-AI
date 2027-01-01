"""Dubbing keeps going when the online voice service drops the connection. No network."""
import app,tempfile
from pathlib import Path
from unittest.mock import patch

calls=[]
def tone(path,seconds=1):app.ff(path.parent,'-f','lavfi','-i',f'sine=frequency=300:duration={seconds}',path.name)
def local(t,path,*name):calls.append(('local',name));tone(path)
def dead(t,d,voice):calls.append(('net',voice));raise OSError('mất mạng')
def flaky(t,d,voice):
    calls.append(('net',voice))
    if len(calls)<4:raise OSError('mất mạng')
    tone(d/'line.mp3')

with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    with patch('time.sleep'),patch.object(app.speaker,'narrate',local),patch.object(app.speaker,'offline',local):
        with patch.object(app,'online',flaky):
            assert app.speak('Xin chào',d,'vi-VN-NamMinhNeural')==('line.mp3',False) and len(calls)==4
        calls.clear()
        with patch.object(app,'online',dead):
            assert app.speak('Xin chào',d,'vi-VN-NamMinhNeural')==('line.wav',True) and calls[-1]==('local',('Minh Quân',))
            assert app.speak('Xin chào',d,'google')==('line.wav',True) and calls[-1]==('local',())
            # A hanging service is not asked again for the same line
            calls.clear()
            def hang(t,d,voice):calls.append(('net',voice));raise TimeoutError
            with patch.object(app,'online',hang):assert app.speak('Xin chào',d,'vi-VN-NamMinhNeural')[1] and len(calls)==2
            # A whole export with no network still produces the video and lists the changed lines
            app.ff(d,'-f','lavfi','-i','testsrc2=s=180x320:r=10:d=6','-f','lavfi','-i','sine=duration=6','-shortest','-c:v','libx264','in.mp4')
            out=d/'out';out.mkdir();rows=[(0,1.5,'Một câu'),(2,3,'...'),(3,5,'Hai câu')]
            app.export(d/'in.mp4',d,out,rows,'vi-VN-HoaiMyNeural',.5,lambda t:None,clean=False)
            assert (out/'Viet.mp4').stat().st_size>1000
            # After three failures the rest of the video goes straight to the local voices
            calls.clear();many=d/'many';many.mkdir()
            app.export(d/'in.mp4',d,many,[(i*.9,i*.9+.8,f'Câu {i}') for i in range(6)],'vi-VN-HoaiMyNeural',.5,lambda t:None,clean=False)
            assert sum(c[0]=='net' for c in calls)==12 and sum(c[0]=='local' for c in calls)==6,calls
            note=(out/'Cau doi giong.txt').read_text('utf-8-sig')
            assert 'Một câu' in note and 'Hai câu' in note and '...' not in note
# IPv4 first, any address after that
import edge_tts,socket
used=[]
class Fake:
    def __init__(self,t,v,connector):used.append(connector.family)
    async def save(self,path):
        if len(used)==1:raise OSError('no IPv4')
with patch.object(edge_tts,'Communicate',Fake):app.online('Xin chào',Path('.'),'vi-VN-HoaiMyNeural')
assert used==[socket.AF_INET,socket.AF_UNSPEC],used
print('Voice fallback OK')
