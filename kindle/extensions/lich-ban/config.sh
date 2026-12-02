#!/bin/sh
# ============================================================================
#  CẤU HÌNH LỊCH ĐỂ BÀN – chỉnh các giá trị dưới đây rồi lưu lại.
#  (Mở file bằng trình soạn thảo thuần văn bản, giữ nguyên dấu nháy.)
# ============================================================================

# [BẮT BUỘC] Địa chỉ gốc của trang GitHub Pages, KHÔNG có dấu / ở cuối.
# Dạng: https://<tên-tài-khoản-github>.github.io/<tên-repo>
: "${IMAGE_BASE_URL:=https://TEN_GITHUB.github.io/kindle-lich-ban}"

# Hướng ảnh gửi cho Kindle:
#   rot90      ảnh xoay sẵn 90° ngược chiều kim đồng hồ (thử cái này trước)
#   rot270     xoay 90° cùng chiều kim đồng hồ (dùng nếu rot90 bị lộn ngược)
#   landscape  ảnh ngang nguyên bản 1680x1264 (chỉ dùng nếu hai cái trên đều sai)
: "${ORIENTATION:=rot90}"

# Nếu sau khi cập nhật ban ngày, màn hình chờ hiện LỘN NGƯỢC 180° (so với lúc máy tự bật màn hình chờ),
# đặt 1: lúc vẽ lại ngay tại chỗ, script dùng ảnh xoay ngược lại (rot90 <-> rot270). Mặc định 0 = không đổi.
: "${REDRAW_FLIP:=0}"

# Giờ cập nhật mỗi ngày theo GIỜ VIỆT NAM (máy chủ tạo ảnh mới lúc ~03:17).
: "${UPDATE_HOUR:=4}"
: "${UPDATE_MINUTE:=30}"

# Thư mục ảnh chờ của screensaver hack (linkss). Để trống SCREENSAVER_FILE thì tự lấy
# ảnh .png đầu tiên trong thư mục; nên chỉ để MỘT ảnh duy nhất trong thư mục này.
: "${SCREENSAVER_DIR:=/mnt/us/linkss/screensavers}"
: "${SCREENSAVER_FILE:=}"

# Tắt Wi-Fi sau mỗi lần cập nhật để tiết kiệm pin (1 = tắt, 0 = giữ nguyên).
: "${WIFI_OFF_AFTER:=1}"

# Chờ mạng tối đa bao nhiêu giây mỗi lần thử.
: "${NETWORK_TIMEOUT:=90}"

# Nếu ảnh trên máy chủ chưa phải của hôm nay hoặc mất mạng: thử lại sau X phút, tối đa Y lần.
: "${RETRY_MINUTES:=30}"
: "${MAX_RETRIES:=6}"

# Kindle thường thiếu chứng chỉ gốc nên HTTPS hay báo lỗi chứng chỉ. 1 = nếu lỗi chứng chỉ thì
# tải lại không kiểm tra chứng chỉ (như onlinescreensaver). Ảnh luôn được kiểm tra là PNG đúng
# kích thước trước khi dùng, và không có gì tải về được chạy như mã lệnh. 0 = từ chối hẳn.
: "${ALLOW_INSECURE:=1}"

# Chênh lệch múi giờ so với UTC (Việt Nam = 7). Dùng để tính "hôm nay" mà không phụ thuộc
# cài đặt múi giờ của Kindle.
: "${TZ_OFFSET_HOURS:=7}"

# Mỗi lần ngủ tối đa bao nhiêu giây trước khi tự thức dậy kiểm tra lại (18000 = 5 giờ, giá trị
# onlinescreensaver đã dùng ổn định). Không cần chỉnh.
: "${MAX_RTC_SECS:=18000}"
