# VietClip 3.2.2

Ứng dụng Windows xử lý video Douyin và Bilibili, tạo phụ đề tiếng Việt, lồng tiếng và quản lý hàng chờ. Chạy VietClip3.cmd để mở desktop3.py hoặc VietClip.cmd để dùng giao diện cũ. Ứng dụng, dùng Python 3.12 và Tkinter.

Đây là bản mã nguồn. Cần cài riêng các thư viện và mô hình để chạy. Các thư viện chính gồm imageio-ffmpeg, yt-dlp, requests, numpy, psutil, Pillow, opencv-python, rapidocr-onnxruntime, faster-whisper, edge-tts pywin32 và playwright. Tùy chức năng cần thêm Ollama, Piper, VieNeu hoặc OmniVoice. Kiểm tra vị trí các thư mục models, Voices và .omni trong mã trước khi chạy.

Với MCP, cài mcp phiên bản 1.x trong môi trường riêng và dùng vietclip_mcp.py qua stdio. Xem Huong-dan-AI.md về cách sử dụng trên máy ban đầu. Máy mới cần tự đăng ký MCP và cấu hình đường dẫn Python. Không chia sẻ khóa phiên.

Gói này không chứa dữ liệu cá nhân, lịch sử xuất, video, bản thu, nhạc, trọng số mô hình hoặc bộ thư viện cài sẵn.

## Sử dụng Studio

Mở video trên máy hoặc nhập liên kết. Kiểm tra chế độ dịch, tiêu đề và phụ đề trước khi xuất. Chọn 720p, 1080p hoặc 4K, thêm nhạc và xuất nguyên video hoặc chia đều thành hai hay ba tệp. Với video 30 phút, chọn ba phần để tạo ba tệp khoảng 10 phút. Có thể trích khung hình PNG và sao chép gợi ý mô tả hoặc câu lệnh tạo ảnh theo mẫu.

Trong Studio, ô Nhân vật và xưng hô giúp bản dịch giữ đúng tên và cách gọi. Ghi mỗi tên một dòng, ví dụ `陈诺 = Trần Nặc (nam sinh)`, rồi ghi cách xưng hô, ví dụ `Hai bạn xưng tớ, gọi cậu`. Cặp xưng hô đầu tiên là cặp chính. Bấm Dịch lại theo ghi chú để dịch lại mà không phải đọc lại video. Câu có dấu ⚠ quá dài so với thời gian nói, nên rút gọn. Khi lồng tiếng, các câu phải đọc nhanh được ghi trong tệp `Cau doc nhanh.txt`.

VietClip3.cmd ưu tiên Python trong bộ công cụ Codex rồi mới tìm python trên PATH. Kiểm tra thư mục ai_engine và profile_engine khi cài thư viện riêng. Thư viện video của Studio dùng library3.json riêng. Giữ cửa sổ công cụ nâng cao chạy để phục vụ giao diện và lịch đăng.

## Kết nối kênh

Chọn tệp JSON OAuth loại Desktop app của Google cho YouTube. Với Facebook Page, dùng JSON riêng chứa app_id và app_secret của Meta và cấu hình địa chỉ trả về http://localhost:48961/callback nếu ứng dụng Meta cho phép. Chỉ dùng cấu hình riêng trên máy tin cậy. Đăng nhập và cấp quyền trên trang của nhà cung cấp. Không lưu các tệp này vào Git.

Kiểm tra đúng kênh và quyền riêng tư trước khi hẹn giờ. Facebook Reels đăng công khai trên Trang. YouTube mặc định riêng tư. Máy phải thức, có mạng và VietClip đang chạy vào giờ hẹn. Đây là lúc bắt đầu tải lên. Lịch trễ quá 5 phút sẽ bị bỏ qua, trừ khi đang đợi một video khác tải lên xong. Giữ nguyên đường dẫn video đến khi tải xong. Việc đăng thật phụ thuộc vào quyền được cấp cho ứng dụng và tài khoản.

## Kiểm tra

Chạy các tệp test_*.py riêng trong môi trường đã cài thư viện. Các bài thử lịch đăng dùng dữ liệu giả lập. Cần kiểm tra riêng với tài khoản đã cấp quyền trước khi dùng để đăng chính thức.