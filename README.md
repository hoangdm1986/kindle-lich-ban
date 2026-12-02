# Lịch để bàn cho Kindle Oasis 2

Mỗi ngày GitHub tự vẽ một ảnh lịch ngang (dương lịch, âm lịch, can chi, tiết khí, ngày lễ, thời tiết Hà Nội)
và đăng lên GitHub Pages. Kindle tự thức dậy lúc 04:30 giờ Việt Nam, tải ảnh về làm ảnh màn hình chờ rồi ngủ lại.
Không cần laptop hay máy tính nào bật thường trực, và không tốn tiền.

```
GitHub Actions (00:23, 02:23, 03:53 hằng ngày) ─▶ vẽ ảnh ─▶ GitHub Pages ─▶ Kindle (04:30) tải ảnh ─▶ màn hình chờ
```

> **Lưu ý quan trọng:** phần chạy trên Kindle được viết theo cách `onlinescreensaver` và `kindle-dash` hoạt động và đã được
> kiểm tra bằng máy giả lập, **nhưng chưa thử trên một chiếc Oasis 2 thật**. Vì vậy phần "thử hướng ảnh" ở Bước B4 là bắt buộc,
> và nếu có gì lạ hãy xem file `lich-ban.log` (mục Xử lý sự cố).

---

## A. Đưa lên GitHub (làm một lần, ~5 phút)

1. Tạo repo **Public** tên `kindle-lich-ban` (GitHub Pages miễn phí cần repo công khai).
2. Đưa toàn bộ thư mục này lên repo. Nên dùng git vì thư mục ẩn `.github/` dễ bị sót khi kéo thả trên web:
   ```bash
   cd kindle-lich-ban          # thư mục chứa README.md này
   git init -b main
   git add -A && git commit -m "Lịch để bàn Kindle"
   git remote add origin https://github.com/TEN_GITHUB/kindle-lich-ban.git
   git push -u origin main
   ```
3. Vào **Settings → Pages → Build and deployment → Source: GitHub Actions**.
4. Vào tab **Actions → "Tạo lịch Kindle" → Run workflow** (lần push đầu thường chạy trước khi bật Pages nên có thể báo lỗi, chạy lại là được).
5. Sau khoảng 1 phút mở `https://TEN_GITHUB.github.io/kindle-lich-ban/` sẽ thấy ảnh lịch hôm nay.

Từ đó workflow tự chạy mỗi ngày ba lần (00:23, 02:23, 03:53 giờ VN; GitHub đôi khi trễ hoặc bỏ lỡ một lần nên có dự phòng). Nếu sau hơn hai tháng không ai đụng tới repo mà lịch ngừng cập nhật,
vào tab Actions bấm **Enable workflow** (GitHub tự tắt workflow theo lịch của repo công khai không hoạt động 60 ngày;
workflow này có bước hỗ trợ giữ nó luôn bật nhưng không đảm bảo).

## B. Cài lên Kindle

1. Cắm USB. Chép thư mục `kindle/extensions/lich-ban` vào thư mục `extensions` của Kindle
   (kết quả: `extensions/lich-ban/config.sh`, `extensions/lich-ban/bin/...`).
2. Mở `extensions/lich-ban/config.sh` bằng trình soạn thảo văn bản thuần, sửa dòng đầu cho đúng tài khoản của bạn:
   ```sh
   : "${IMAGE_BASE_URL:=https://TEN_GITHUB.github.io/kindle-lich-ban}"
   ```
3. Trong thư mục `linkss/screensavers/` trên Kindle, **chỉ để lại một ảnh .png** (chuyển các ảnh khác ra ngoài).
   Script sẽ ghi đè đúng ảnh đó. Rút USB an toàn.
4. Mở **KUAL → Lich Ban → Cap nhat ngay**, đợi khoảng 30 giây rồi bấm nút nguồn cho Kindle vào chế độ chờ. Xem ảnh:
   - Đúng chiều, vừa màn hình: xong.
   - Bị lộn ngược: đổi `ORIENTATION` thành `rot270` trong `config.sh`, chạy lại "Cap nhat ngay".
   - Vẫn sai (nằm ngang bị méo/cắt): thử `landscape`.
   
   (Mỗi lần đổi hướng, xóa file `extensions/lich-ban/last_date` hoặc chờ sang ngày mới để script tải lại ảnh theo hướng mới.)
5. Hài lòng thì chọn **KUAL → Lich Ban → Bat tu dong (hang ngay)**. Việc này cài một job khởi động
   (`/etc/upstart/lich-ban.conf`) để scheduler tự chạy lại sau mỗi lần Kindle khởi động, và chạy nó ngay.
   Muốn tắt: **Tat tu dong**.

Để pin bền: Kindle chỉ bật Wi-Fi khoảng nửa phút mỗi ngày, còn lại ngủ. Khuyến nghị để Kindle ở chế độ chờ, không cắm
USB vào máy tính (cắm dữ liệu thì máy không ngủ được), và không để máy tự tải firmware mới (xem hướng dẫn chặn OTA của
bản jailbreak bạn đang dùng, vì cập nhật firmware có thể làm mất jailbreak).

## Dùng iPad cũ làm lịch để bàn (tùy chọn)

Trang `https://TEN_GITHUB.github.io/kindle-lich-ban/ipad.html` hiển thị ảnh lịch toàn màn hình, vừa khít iPad 4:3, tự kiểm tra
ảnh mới mỗi 10 phút. Viết bằng cú pháp cũ để chạy được trên Safari iOS 9 (iPad mini đời 1).

1. Mở địa chỉ trên bằng Safari. Nếu Safari báo lỗi chứng chỉ thì máy quá cũ để mở GitHub Pages, hãy dừng ở đây.
2. Bấm nút Chia sẻ → **Thêm vào Màn hình chính**, rồi mở từ biểu tượng mới để chạy toàn màn hình (không có thanh địa chỉ).
3. **Cài đặt → Cài đặt chung → Tự động khóa → Không bao giờ**, và cắm sạc liên tục.
4. Tùy chọn: **Cài đặt chung → Trợ năng → Truy cập được hướng dẫn** để khóa máy ở trang lịch, và hạ độ sáng màn hình xuống thấp.

## Lịch tháng từ iCloud cho iPad (tùy chọn)

Hiển thị lịch tháng (kiểu ứng dụng Lịch của macOS) kèm sự kiện từ một lịch iCloud, âm lịch và ngày lễ. iPad chỉ mở một trang web
nên không cần đăng nhập iCloud (hợp với iOS cũ).

1. Trên Mac, Lịch → rê chuột vào tên lịch → biểu tượng chia sẻ → bật **Lịch công khai** → sao chép liên kết `webcal://...`.
   Nên dùng một lịch riêng chỉ chứa sự kiện không nhạy cảm. Chỉ có sự kiện, **không có mục Nhắc nhở**.
2. Dán liên kết vào `config.json` ở mục `ics_url` (và đổi `month_path` nếu muốn), rồi `git push`. Workflow chạy ngay.
3. Mở `https://TEN_GITHUB.github.io/kindle-lich-ban/lich-thang/` trên iPad, rồi làm như phần iPad ở trên.

Trang tự cập nhật theo lịch chạy của workflow (khoảng mỗi 3 giờ và 3 lần quanh nửa đêm); iPad kiểm tra ảnh mới mỗi 10 phút.
Muốn đổi tuần bắt đầu từ Chủ nhật: thêm `"week_start": "sun"` vào `config.json`.

**Riêng tư:** repo và trang đều công khai, nên liên kết lịch trong `config.json` và toàn bộ sự kiện hiển thị ai cũng xem được.
Chỉ dùng cho lịch không có thông tin nhạy cảm. Muốn kín hơn, đặt liên kết vào GitHub Secrets tên `ICS_URL` (và `PAGE_TOKEN` là một chuỗi ngẫu nhiên
làm tên thư mục): hai biến này, nếu có, được ưu tiên hơn `config.json`. Nếu liên kết bị lộ, tắt rồi bật lại Lịch công khai để iCloud cấp liên kết mới.

## Ảnh Kindle bị lộn ngược / thời tiết

- `config.json` → `"kindle_flip": true` xoay thêm 180° các ảnh cho Kindle (hai file `calendar_rot90.png` và `calendar_rot270.png` đổi chỗ cho nhau). Trang iPad không bị ảnh hưởng.
- Thời tiết: gọi Open-Meteo, thử lại 5 lần có chờ lâu dần. Nếu vẫn lỗi, dùng tạm bản dự báo đã lưu ở lần chạy trước (`weather.json` trên Pages) miễn là còn ngày hôm nay.

## Tùy chỉnh

| Muốn đổi | Sửa ở đâu |
|---|---|
| Thành phố / tọa độ thời tiết | `config.json` → `city`, `latitude`, `longitude` |
| Thêm sinh nhật, ngày giỗ... | `config.json` → `custom_events`, ví dụ `{"name": "Giỗ ông", "lunar": "10-19"}` hoặc `{"name": "Sinh nhật A", "solar": "11-27"}` |
| Giờ Kindle cập nhật | `kindle/.../config.sh` → `UPDATE_HOUR`, `UPDATE_MINUTE` (giờ VN) |
| Giữ Wi-Fi bật | `WIFI_OFF_AFTER=0` |

Repo công khai nên **mọi người đều đọc được `config.json`**. Đừng ghi thông tin riêng tư (tên người thân, ngày sinh thật) vào `custom_events`.
Muốn riêng tư thì dùng repo riêng tư và một nơi đăng khác (Cloudflare Pages, v.v.).

Âm lịch tính theo múi giờ UTC+7 (đúng lịch Việt Nam, khác lịch Trung Quốc ở một vài tháng). Ngày lễ mặc định gồm các
ngày lễ chính của Việt Nam; muốn thêm hay bớt, sửa `SOLAR_EVENTS` / `LUNAR_EVENTS` trong `generator/lunar.py`.
Thời tiết lấy từ [Open-Meteo](https://open-meteo.com) (miễn phí cho dùng phi thương mại).

## Xử lý sự cố

Nhật ký ở `extensions/lich-ban/lich-ban.log` trên Kindle (đọc qua USB). Một số dấu hiệu thường gặp:

| Trong log | Ý nghĩa / cách xử lý |
|---|---|
| `chưa đặt IMAGE_BASE_URL` | Chưa sửa `config.sh` (Bước B2) |
| `Không kết nối được tới ...` | Kindle chưa có Wi-Fi đã lưu, hoặc URL sai. Thử mở URL trên điện thoại; kết nối Wi-Fi nhà một lần ở cài đặt Kindle |
| `kích thước ..., cần ...` | Sai `ORIENTATION` so với file trên server (xem Bước B4) |
| `Ảnh trên máy chủ là ngày X, hôm nay là Y` | GitHub chưa kịp tạo ảnh; script tự thử lại 30 phút một lần, tối đa 6 lần |
| `Đồng hồ máy chưa đúng` | Đồng hồ Kindle sai (ví dụ sau khi hết pin); bật Wi-Fi một lúc để máy tự đồng bộ giờ |
| `CẢNH BÁO: ... có N ảnh .png` | Dọn thư mục screensavers, chỉ để một ảnh |

Muốn tự chạy kiểm tra trên máy tính: `python3 -m unittest discover -s tests` (âm lịch, can chi, tiết khí) và
`bash tests/test_kindle.sh` (các script Kindle với máy chủ và lệnh `lipc`/`eips` giả; cần `dash`, `curl`, Python + Pillow).
Xem thử ảnh: `pip install pillow && python3 generator/render.py --out site`.

## Ghi công

- Cách ngủ/thức dậy và vẽ ảnh trên Kindle dựa trên cách làm của [onlinescreensaver](https://github.com/poja1993/onlinescreensaver)
  và [kindle-dash](https://github.com/pascalw/kindle-dash) (MIT). Mã ở đây viết lại từ đầu, không sao chép.
- Thuật toán âm lịch: Hồ Ngọc Đức, dựa trên Jean Meeus, *Astronomical Algorithms*.
- Font [Fira Sans](https://github.com/mozilla/Fira) theo giấy phép SIL OFL (xem `generator/fonts/OFL.txt`).
