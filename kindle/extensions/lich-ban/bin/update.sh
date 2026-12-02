#!/bin/sh
# Tải ảnh lịch mới từ GitHub Pages về làm ảnh screensaver.
# Mã thoát: 0 = ảnh của hôm nay đã sẵn sàng; 2 = có ảnh nhưng chưa phải của hôm nay;
#           1 = lỗi (mất mạng, ảnh hỏng, chưa cấu hình...).

LB_ROOT=${LB_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}
. "$LB_ROOT/bin/common.sh"

trim_log
log "== Bắt đầu cập nhật"

case "$IMAGE_BASE_URL" in
	*TEN_GITHUB*|"")
		log "LỖI: chưa đặt IMAGE_BASE_URL trong config.sh"
		exit 1 ;;
esac
BASE=${IMAGE_BASE_URL%/}

case "$ORIENTATION" in
	rot90|rot270|landscape) ;;
	*) log "LỖI: ORIENTATION='$ORIENTATION' không hợp lệ (rot90 | rot270 | landscape)"; exit 1 ;;
esac

DATE_TMP="$TMP_DIR/lich-ban.date.$$"
IMG_TMP="$TMP_DIR/lich-ban.img.$$"
FLIP_TMP="$TMP_DIR/lich-ban.flip.$$"
cleanup() { rm -f "$DATE_TMP" "$IMG_TMP" "$FLIP_TMP"; }
trap cleanup EXIT

# 1) Bật Wi-Fi nếu đang tắt
if have lipc-get-prop && ! wifi_is_on; then
	log "Bật Wi-Fi"
	wifi_on
fi

# 2) Chờ mạng: lấy file date.txt (rất nhỏ) cho tới khi được hoặc hết NETWORK_TIMEOUT giây
result=1
waited=0
got=0
while [ "$waited" -lt "$NETWORK_TIMEOUT" ]; do
	if http_get "$BASE/date.txt" "$DATE_TMP"; then got=1; break; fi
	sleep 3
	waited=$(( waited + 3 ))
done

if [ "$got" -ne 1 ]; then
	log "Không kết nối được tới $BASE sau ${NETWORK_TIMEOUT}s"
else
	server_date=$(head -n 1 "$DATE_TMP" | tr -d ' \r\n')
	case "$server_date" in
		[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]) ;;
		*) log "date.txt có nội dung lạ: '$server_date'"; server_date="" ;;
	esac

	if [ -n "$server_date" ]; then
		today=$(vn_today)
		last=$(cat "$STATE_FILE" 2>/dev/null)
		target=$(ss_target_file)
		installed=0

		if [ "$server_date" = "$last" ] && [ -f "$target" ]; then
			log "Ảnh ngày $server_date đã có sẵn, không tải lại"
			installed=1
		else
			if http_get "$BASE/calendar_$ORIENTATION.png" "$IMG_TMP" && valid_png "$IMG_TMP"; then
				mkdir -p "$SCREENSAVER_DIR" 2>/dev/null
				if cp "$IMG_TMP" "$target.new" && mv "$target.new" "$target"; then
					echo "$server_date" > "$STATE_FILE"
					log "Đã cập nhật $target (ảnh ngày $server_date)"
					installed=1
					n=$(ls "$SCREENSAVER_DIR"/*.png 2>/dev/null | wc -l)
					[ "$n" -gt 1 ] && log "CẢNH BÁO: thư mục screensaver có $n ảnh .png; nên chỉ để một ảnh"
					# Đang ở màn hình chờ thì vẽ lại ngay
					if have lipc-get-prop && have eips && lipc-get-prop com.lab126.powerd status 2>/dev/null | grep -q "Screen Saver"; then
						draw="$target"
						# eips vẽ thẳng lên bộ đệm màn hình nên có thể lệch 180° so với ảnh chờ do hệ thống vẽ;
						# REDRAW_FLIP=1 dùng ảnh xoay ngược (rot90 <-> rot270) cho riêng lần vẽ lại này.
						if [ "$REDRAW_FLIP" = "1" ]; then
							case "$ORIENTATION" in rot90) other=rot270 ;; rot270) other=rot90 ;; *) other="" ;; esac
							if [ -n "$other" ] && http_get "$BASE/calendar_$other.png" "$FLIP_TMP" && valid_png "$FLIP_TMP"; then
								draw="$FLIP_TMP"
								log "Vẽ lại bằng ảnh $other (REDRAW_FLIP=1)"
							else
								log "Không lấy được ảnh ${other:-khác} để vẽ lại ngược, dùng ảnh thường"
							fi
						fi
						eips -f -g "$draw"
						log "Đã vẽ lại màn hình chờ"
					fi
				else
					rm -f "$target.new"
					log "LỖI: không ghi được $target"
				fi
			else
				log "LỖI: tải ảnh calendar_$ORIENTATION.png thất bại hoặc ảnh không hợp lệ"
			fi
		fi

		if [ "$installed" -eq 1 ]; then
			if [ "$server_date" = "$today" ]; then result=0; else result=2; log "Ảnh trên máy chủ là ngày $server_date, hôm nay là $today (có thể chưa kịp tạo)"; fi
		fi
	fi
fi

# 3) Tắt Wi-Fi cho đỡ tốn pin
if [ "$WIFI_OFF_AFTER" = "1" ] && have lipc-set-prop; then
	wifi_off
	log "Đã tắt Wi-Fi"
fi

log "== Kết thúc cập nhật (mã $result)"
exit "$result"
