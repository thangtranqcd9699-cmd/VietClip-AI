# Điều khiển VietClip bằng AI

## Dùng Codex trên máy này

1. Đóng rồi mở lại VietClip sau khi các lượt xuất hiện tại kết thúc. Chọn **Quản lý AI → Bật API**.
2. Mở cuộc trò chuyện mới trong Codex. Nếu chưa thấy công cụ VietClip, khởi động lại Codex.
3. Thử lệnh “Dùng VietClip kiểm tra hàng chờ và liệt kê giọng đọc”. Sau đó dán link và yêu cầu “Thêm video này, chọn OmniVoice • Nữ Việt, ẩn tiêu đề, chỉ xuất video vừa thêm”.
4. Khi có yêu cầu kết nối, kiểm tra tên ứng dụng và lệnh đầu tiên. Chọn **Cho phép phiên này** nếu bạn vừa yêu cầu lệnh đó. Hộp thoại tự từ chối sau tối đa 40 giây.
5. Để ngắt một kết nối, mở **AI • Đang bật → Kết nối**, chọn đúng dòng và bấm **Thu hồi quyền**. Các lệnh mới từ kết nối đó sẽ bị chặn. Lượt xuất đã bắt đầu, kể cả các video thuộc cùng lượt, vẫn tiếp tục.
6. Chọn **Tắt API** để kết thúc tất cả quyền. Mỗi lần bật lại, từng kết nối cần được duyệt lại. Nếu đã từ chối và muốn cấp lại quyền, hãy khởi động lại cầu nối MCP hoặc tắt rồi bật API.

## Nhật ký và phạm vi quyền

Thẻ **Lịch sử lệnh** lưu 1.000 sự kiện gần nhất trong %LOCALAPPDATA%/VietClip/activity.sqlite3. Nhật ký có thời điểm, tên ứng dụng tự khai báo, mã nhận diện rút gọn, thao tác và kết quả. Nhật ký không lưu khóa, URL, tiêu đề hay nội dung thoại. Trạng thái gửi lệnh xuất chỉ cho biết VietClip đã nhận lệnh. Kiểm tra kết quả từng video trong Thư viện.

Quyền áp dụng cho một tiến trình cầu nối. Nếu ứng dụng mở cầu nối mới, VietClip sẽ hỏi lại. Mã rút gọn giúp phân biệt các kết nối cùng tên. Tên hiển thị không xác minh nhà phát hành. Chỉ duyệt khi bạn vừa chủ động gửi lệnh. Sau khi được duyệt, kết nối có thể dùng cả sáu công cụ cho đến khi mất quyền.

Cầu nối đã được đăng ký cho tài khoản Codex trên máy này. Gỡ đăng ký bằng lệnh codex mcp remove vietclip. Cầu nối không cần khóa API OpenAI hoặc Anthropic. Kết nối này dành cho trình khách MCP cục bộ. ChatGPT trên web chưa kết nối với máy này.

## Claude Desktop

Trong phần cấu hình MCP của Claude Desktop, ghép mục vietclip từ Claude-VietClip.example.json vào mcpServers trong claude_desktop_config.json, giữ nguyên các mục khác. Khởi động lại Claude Desktop, bật AI trong VietClip và thử lệnh kiểm tra hàng chờ. Điều chỉnh đường dẫn trong mẫu theo máy của bạn.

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

Các lệnh dùng POST /v1/status, /v1/add, /v1/export, /v1/pause, /v1/resume và /v1/profile. Gửi JSON với các tham số như bảng trên, ví dụ {"ids":["mã do add trả về"]}. Dùng Authorization Bearer với token trong %TEMP%/VietClip-AI-session.json và cổng port trong cùng tệp. Gửi thêm X-VietClip-Key gồm 64 chữ số hex viết thường ngẫu nhiên riêng cho từng tiến trình và X-VietClip-Client chứa tên ASCII của ứng dụng. Giữ khóa riêng trong bộ nhớ của tiến trình, không ghi vào nhật ký. Đặt thời gian chờ tối thiểu 55 giây cho lệnh đầu tiên. Không chuyển tiếp cổng ra mạng ngoài.
