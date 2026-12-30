import app,speaker,wave
speaker.preview_path('test').parent.mkdir(exist_ok=True)
for name in speaker.PROFILES:
    p=speaker.preview_path(name)
    speaker.narrate('Bạn có tin không? Chú chó này chỉ cần nghe tiếng mở tủ lạnh là chạy ngay vào bếp.',p,name)
    with wave.open(str(p)) as f: print(name,round(f.getnframes()/f.getframerate(),2))
