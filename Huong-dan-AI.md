# Điều khiển VietClip bằng AI

## Dùng Codex trên máy này

1. Đóng rồi mở lại VietClip sau khi các lượt xuất hiện tại kết thúc. Chọn **Cài đặt → Quản lý AI → Bật API**.
2. Mở cuộc trò chuyện mới trong Codex. Nếu chưa thấy công cụ VietClip, khởi động lại Codex.
3. Thử lệnh “Dùng VietClip kiểm tra hàng chờ và liệt kê giọng đọc”. Sau đó dán link và yêu cầu “Thêm video này, chọn OmniVoice • Nữ Việt, ẩn tiêu đề, chỉ xuất video vừa thêm”.
4. Khi có yêu cầu kết nối, kiểm tra tên ứng dụng và lệnh đầu tiên. Chọn **Cho phép phiên này** nếu bạn vừa yêu cầu lệnh đó. Hộp thoại tự từ chối sau tối đa 40 giây.
5. Để ngắt một kết nối, mở **AI • Đang bật → Kết nối**, chọn đúng dòng và bấm **Thu hồi quyền**. Các lệnh mới từ kết nối đó sẽ bị chặn. Lượt xuất đã bắt đầu, kể cả các video thuộc cùng lượt, vẫn tiếp tục.
6. Chọn **Tắt API** để chặn mọi lệnh. Khi bật lại, kết nối chưa ghi nhớ cần được duyệt lại. Nếu đã từ chối và muốn cấp lại quyền, hãy tắt rồi bật API.

## Điều khiển từ xa bằng Claude

Điện thoại nói chuyện với Claude Code đang chạy trên máy này qua Remote Control. Claude Code gọi VietClip qua cầu nối nội bộ. VietClip không mở cổng ra Internet.

1. Đăng ký cầu nối một lần bằng lệnh `claude mcp add --scope user vietclip -- <python.exe> -I -X utf8 <thư mục VietClip>/vietclip_mcp.py`.
2. Trong VietClip, mở **Cài đặt → Quản lý AI**, bật **API trên máy** và **Tự bật API khi mở VietClip**.
3. Mở phiên Claude Code mới, nhờ Claude xem hàng chờ VietClip. Khi hộp thoại hiện ra, đánh dấu **Ghi nhớ kết nối này để dùng từ xa**. Chỉ đánh dấu ô lịch đăng nếu muốn Claude đặt lịch lên kênh.
4. Gõ `/remote-control` trong phiên đó, rồi mở phiên từ thẻ Code của ứng dụng Claude trên điện thoại. Cần đăng nhập cùng tài khoản claude.ai.

Máy phải thức, VietClip và phiên Claude Code phải đang mở. Lịch xuất trễ dưới 12 giờ vẫn chạy khi mở lại VietClip. Lịch đăng trễ quá 5 phút bị bỏ qua. Giờ trong mọi lệnh là giờ Việt Nam.

## Nhật ký và phạm vi quyền

Thẻ **Lịch sử lệnh** lưu 1.000 sự kiện gần nhất trong %LOCALAPPDATA%/VietClip/activity.sqlite3. Nhật ký có thời điểm, tên ứng dụng tự khai báo, mã nhận diện rút gọn, thao tác và kết quả. Nhật ký không lưu khóa, URL, tiêu đề hay nội dung thoại. Trạng thái gửi lệnh xuất chỉ cho biết VietClip đã nhận lệnh. Kiểm tra kết quả từng video trong Thư viện.

Mỗi ứng dụng có một khóa riêng, mã hóa theo tài khoản Windows. Nếu không ghi nhớ, quyền kết thúc khi tắt API. Kết nối đã ghi nhớ được dùng lại khi bật API, cho đến khi bạn thu hồi. Chương trình khác chạy dưới cùng tài khoản Windows có thể đọc khóa này, nên chỉ ghi nhớ trên máy của riêng bạn. Mã rút gọn giúp phân biệt các kết nối cùng tên. Tên hiển thị không xác minh nhà phát hành. Chỉ duyệt khi bạn vừa chủ động gửi lệnh. Sau khi được duyệt, kết nối dùng được các công cụ bên dưới cho đến khi mất quyền. Hai công cụ đăng bài cần quyền riêng.

Cầu nối đã được đăng ký cho tài khoản Codex trên máy này. Gỡ đăng ký bằng lệnh codex mcp remove vietclip. Cầu nối không cần khóa API OpenAI hoặc Anthropic. Kết nối này dành cho trình khách MCP cục bộ. ChatGPT trên web chưa kết nối với máy này.

## Claude Desktop

Trong phần cấu hình MCP của Claude Desktop, ghép mục vietclip từ Claude-VietClip.example.json vào mcpServers trong claude_desktop_config.json, giữ nguyên các mục khác. Khởi động lại Claude Desktop, bật AI trong VietClip và thử lệnh kiểm tra hàng chờ. Điều chỉnh đường dẫn trong mẫu theo máy của bạn.

## Công cụ

| Công cụ | Công dụng |
| --- | --- |
| vietclip_status | Xem tiến độ, giọng đọc và 50 mục gần nhất. Tăng offset thêm 50 để xem tiếp. |
| vietclip_add | Thêm tối đa 50 link video HTTPS Douyin, Bilibili. Chọn voice theo tên trong status. Bỏ qua title để dùng cài đặt hiện hành, gửi chuỗi rỗng để ẩn, hoặc nhập tiêu đề riêng. Dùng notes để ghi nhân vật và xưng hô. |
| vietclip_export | Xuất các mã ids đang chờ theo thứ tự hàng chờ, dùng thư mục lưu đang chọn. |
| vietclip_pause | Tạm dừng video đang xuất. |
| vietclip_resume | Tiếp tục video. |
| vietclip_schedule | Hẹn giờ dịch và xuất video, giờ ghi dạng 2027-01-05 20:30. |
| vietclip_schedules | Xem lịch xuất, lịch đăng và các kênh đã liên kết. |
| vietclip_cancel_schedule | Hủy một lịch xuất đang chờ. |
| vietclip_post | Đặt lịch đăng video đã xuất. YouTube mặc định riêng tư, Facebook luôn công khai. Cần quyền riêng. |
| vietclip_cancel_post | Hủy một lịch đăng đang chờ. Cần quyền riêng. |
| vietclip_profile | Mở hộp thoại với link trang cá nhân đầy đủ. Người dùng bấm quét rồi quyết định có xuất hay không. |

Khi bật, các ứng dụng chạy dưới tài khoản Windows có thể đọc khóa phiên. Chỉ bật khi cần. Tên các mục trong thư viện được trả về cho AI khi yêu cầu trạng thái. Đừng gửi khóa phiên vào cuộc trò chuyện. Cầu nối không hỗ trợ xóa tệp hoặc chạy lệnh hệ thống.

## API cho lập trình viên

Dùng Python trong thư mục VietClip. Hàm request trong ai_local.py tự đọc khóa phiên và cổng, chỉ kết nối đến 127.0.0.1.

~~~python
from ai_local import request
print(request("status", offset=0))
~~~

Các lệnh dùng POST /v1/status, /v1/add, /v1/export, /v1/pause, /v1/resume, /v1/profile, /v1/schedule, /v1/schedules, /v1/cancel, /v1/post và /v1/unpost. Gửi JSON với các tham số như bảng trên, ví dụ {"ids":["mã do add trả về"]}. Dùng Authorization Bearer với token trong %TEMP%/VietClip-AI-session.json và cổng port trong cùng tệp. Gửi thêm X-VietClip-Key gồm 64 chữ số hex viết thường ngẫu nhiên riêng cho từng tiến trình và X-VietClip-Client chứa tên ASCII của ứng dụng. Giữ khóa riêng trong bộ nhớ của tiến trình, không ghi vào nhật ký. Đặt thời gian chờ tối thiểu 55 giây cho lệnh đầu tiên. Không chuyển tiếp cổng ra mạng ngoài.
