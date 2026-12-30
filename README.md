# VietClip

Ứng dụng Windows xử lý video Douyin và Bilibili, tạo phụ đề tiếng Việt, lồng tiếng và quản lý hàng chờ. Điểm vào là app.py, dùng Python 3.12 và Tkinter.

Đây là bản mã nguồn. Cần cài riêng các thư viện và mô hình để chạy. Các thư viện chính gồm imageio-ffmpeg, yt-dlp, requests, numpy, psutil, Pillow, opencv-python, rapidocr-onnxruntime, faster-whisper, edge-tts và playwright. Tùy chức năng cần thêm Ollama, Piper, VieNeu hoặc OmniVoice. Kiểm tra vị trí các thư mục models, Voices và .omni trong mã trước khi chạy.

Với MCP, cài mcp phiên bản 1.x trong môi trường riêng và dùng vietclip_mcp.py qua stdio. Xem Huong-dan-AI.md về cách sử dụng trên máy ban đầu. Máy mới cần tự đăng ký MCP và cấu hình đường dẫn Python. Không chia sẻ khóa phiên.

Gói này không chứa dữ liệu cá nhân, lịch sử xuất, video, bản thu, nhạc, trọng số mô hình hoặc bộ thư viện cài sẵn.
