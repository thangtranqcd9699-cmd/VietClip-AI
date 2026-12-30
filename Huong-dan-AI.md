# Điều khiển VietClip bằng AI

## Dùng Codex trên máy này

1. Đóng rồi mở lại VietClip sau khi các lượt xuất hiện tại kết thúc. Bấm **AI / API • Tắt** để chuyển sang **AI / API • Bật**.
2. Mở cuộc trò chuyện mới trong Codex. Nếu chưa thấy công cụ VietClip, khởi động lại Codex.
3. Thử lệnh “Dùng VietClip kiểm tra hàng chờ và liệt kê giọng đọc”. Sau đó dán link và yêu cầu “Thêm video này, chọn OmniVoice • Nữ Việt, ẩn tiêu đề, chỉ xuất video vừa thêm”.
4. Bấm lại nút để ngắt điều khiển. Video đang xử lý vẫn tiếp tục. Mỗi lần mở VietClip, API mặc định tắt.

Cầu nối đã được đăng ký cho tài khoản Codex trên máy này. Gỡ đăng ký bằng lệnh codex mcp remove vietclip. Cầu nối không cần khóa API OpenAI hoặc Anthropic. Kết nối này dành cho trình khách MCP cục bộ. ChatGPT trên web chưa kết nối với máy này.

## Claude Desktop

Trong phần cấu hình MCP của Claude Desktop, ghép mục vietclip từ Claude-VietClip.example.json vào mcpServers trong claude_desktop_config.json, giữ nguyên các mục khác. Khởi động lại Claude Desktop, bật AI trong VietClip và thử lệnh kiểm tra hàng chờ. Thay đường dẫn Python và tệp vietclip_mcp.py trong mẫu theo máy của bạn.

## Công cụ

| Công cụ | Công dụng |
| --- | --- |
| vietclip_status | Xem tiến độ, giọng đọc và 50 mục gần nhất. Tăng offset thêm 50 để xem tiếp. |
| vietclip_add | Thêm tối đa 50 link video HTTPS Douyin, Bilibili. Chọn voice theo tên trong status. Bỏ qua title để dùng cài đặt hiện hành, gửi chuỗi rỗng để ẩn, hoặc nhập tiêu đề riêng. |
| vietclip_export | Xuất các mã ids đang chờ theo thứ tự hàng chờ, dùng thư mục lưu đang chọn. |
| vietclip_pause | Tạm dừng video đang xuất. |
| vietclip_resume | Tiếp tục video. |
| vietclip_profile | Mở hộp thoại với link trang cá nhân đầy đủ. Người dùng bấm quét rồi quyết định có xuất hay không. |

Khi bật, các ứng dụng chạy dưới tài khoản Windows có thể đọc khóa phiên. Chỉ bật khi cần. Tên các mục trong thư viện được trả về cho AI khi yêu cầu trạng thái. Đừng gửi khóa phiên vào cuộc trò chuyện. Cầu nối không hỗ trợ xóa tệp, đăng bài hoặc chạy lệnh hệ thống.

## API cho lập trình viên

Dùng Python trong thư mục VietClip. Hàm request trong ai_local.py tự đọc khóa phiên và cổng, chỉ kết nối đến 127.0.0.1.

~~~python
from ai_local import request
print(request("status", offset=0))
~~~

Các lệnh dùng POST /v1/status, /v1/add, /v1/export, /v1/pause, /v1/resume và /v1/profile. Gửi JSON với các tham số như bảng trên, ví dụ {"ids":["mã do add trả về"]}. Dùng Authorization Bearer với token trong %TEMP%/VietClip-AI-session.json và cổng port trong cùng tệp. Không chuyển tiếp cổng ra mạng ngoài.
