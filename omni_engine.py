"""Run OmniVoice in its isolated environment, once per video."""
import json, os, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VOICES = {'OmniVoice • Nữ Việt':'omni_female','OmniVoice • Nam Việt':'omni_male'}
SAMPLE = 'Chào bạn, hôm nay mình sẽ kể cho bạn nghe một câu chuyện thú vị.'

def render(rows, folder, voice, log):
    log('OmniVoice • Đang nạp giọng tiếng Việt')
    with subprocess.Popen([str(ROOT/'.omni/Scripts/python.exe'),'-I','-X','utf8',__file__,str(folder.resolve()),voice],
            cwd=ROOT,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
            text=True,encoding='utf8',errors='replace',creationflags=subprocess.CREATE_NO_WINDOW) as proc:
        proc.stdin.write(json.dumps(rows)+'\n')
        proc.stdin.close()
        tail=''
        for line in proc.stdout:
            if line.startswith('OmniVoice •'):log(line.strip())
            tail=(tail+line)[-600:]
        if proc.wait():raise RuntimeError('OmniVoice: '+tail[-350:])

def synth(rows, folder, voice, device):
    import torch, soundfile as sf, numpy as np
    from omnivoice import OmniVoice
    torch.manual_seed(37)
    model=OmniVoice.from_pretrained(str(ROOT/'models/omnivoice'),device_map=device,
        dtype=torch.bfloat16 if device=='cuda' else torch.float32)
    def generate(text, **kw):
        return model.generate(text=text,language='vi',num_step=20,**kw)[0]
    with torch.inference_mode():
        ref=generate(SAMPLE,instruct=voice.split('_')[1])
        prompt=model.create_voice_clone_prompt(ref_audio=(torch.from_numpy(ref),model.sampling_rate),ref_text=SAMPLE)
        for i,(a,b,t) in enumerate(rows):
            print(f'OmniVoice • {device.upper()} • {i+1}/{len(rows)}',flush=True)
            length=min(max(b-a,.6),max(1,len(t.split())*.29+.25))
            audio=ref if t==SAMPLE else generate(t,voice_clone_prompt=prompt,duration=length)
            if not audio.size or not np.isfinite(audio).all() or np.max(abs(audio))<.001:
                raise ValueError(f'Âm thanh lỗi ở câu {i+1}')
            sf.write(folder/f'omni{i}.wav',audio,model.sampling_rate)

if __name__=='__main__':
    os.environ.update(HF_HUB_OFFLINE='1',HF_HUB_DISABLE_PROGRESS_BARS='1')
    import torch
    args=json.loads(input()),Path(sys.argv[1]),sys.argv[2]
    try:
        synth(*args,'cuda' if torch.cuda.is_available() else 'cpu')
    except torch.cuda.OutOfMemoryError:
        pass
    else:
        sys.exit(0)
    import gc
    gc.collect()
    torch.cuda.empty_cache()
    print('OmniVoice • Thiếu bộ nhớ GPU, chuyển CPU',flush=True)
    synth(*args,'cpu')
