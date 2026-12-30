from pathlib import Path
import sys,wave
from functools import lru_cache
root=Path(__file__).resolve().parent
folder=root/'Voices'
sys.path.insert(0,str(root/'speech'))

@lru_cache(maxsize=1)
def model():
    from piper_tts import PiperVoice
    return PiperVoice.load(str(folder/'vi_VN-vais1000-medium.onnx'))

def offline(text,path):
    with wave.open(str(path),'wb') as f:
        model().synthesize_wav(text,f)

def sample_path(voice):
    if voice in PROFILES: return preview_path(voice)
    key={'vi-VN-HoaiMyNeural':'HoaiMy','vi-VN-NamMinhNeural':'NamMinh','google':'Google','piper':'VAIS1000'}
    return folder/(key[voice]+'.wav')
# Local Vietnamese presets. Order is editorial, not a popularity ranking.
PROFILES = {
    'Mạnh Dũng': ('Nam Bắc','Review nhanh',1.04),
    'Minh Quân': ('Nam Bắc','Review',1.09),
    'Anh Khôi': ('Nam Bắc','Kể chuyện',1.06),
    'Đức Trí': ('Nam Bắc','Đọc truyện',1.02),
    'Hữu Quân': ('Nam Bắc','Bản tin',1.04),
    'Adam': ('Nam miền Nam','Trò chuyện',1.04),
    'Mỹ Duyên': ('Nữ Bắc','Đọc truyện',1.02),
    'Trúc Ly': ('Nữ Bắc','Review',1.08),
    'Ái Hân': ('Nữ miền Nam','Giới thiệu',1.06),
    'Xuân Tiên': ('Nữ Bắc','Bản tin',1.03),
    'Mai Anh': ('Nữ Bắc','Thuyết minh',1.04),
}
PRESETS={f'{name} • {style}':name for name,(_,style,_) in PROFILES.items()}
def preview_path(name):
    return folder/'Viet'/f'{name}.wav'

def narrate(text,path,name):
    import personal
    personal.render(text,path,name,speed=PROFILES[name][2])
