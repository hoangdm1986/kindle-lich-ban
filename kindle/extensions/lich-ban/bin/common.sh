#!/bin/sh
# Hàm dùng chung. Nạp bằng:   LB_ROOT=...; . "$LB_ROOT/bin/common.sh"
# Chỉ dùng cú pháp POSIX (busybox ash trên Kindle).

: "${LB_ROOT:?LB_ROOT chưa được đặt}"
. "$LB_ROOT/config.sh"

: "${LOG_FILE:=$LB_ROOT/lich-ban.log}"
: "${STATE_FILE:=$LB_ROOT/last_date}"
: "${TMP_DIR:=/tmp}"

have() { command -v "$1" >/dev/null 2>&1; }

now_epoch() {
	if [ -n "$LB_NOW" ]; then echo "$LB_NOW"; else date +%s; fi
}

log() {
	echo "$(date '+%Y-%m-%d %H:%M:%S') $*" >> "$LOG_FILE" 2>/dev/null
	have logger && logger -t lich-ban "$*" 2>/dev/null
	[ -n "$LB_VERBOSE" ] && echo "$*"
	return 0
}

trim_log() {
	[ -f "$LOG_FILE" ] || return 0
	size=$(wc -c < "$LOG_FILE" 2>/dev/null)
	if [ "${size:-0}" -gt 60000 ]; then
		tail -n 300 "$LOG_FILE" > "$LOG_FILE.tmp" 2>/dev/null && mv "$LOG_FILE.tmp" "$LOG_FILE"
	fi
	return 0
}

# Đồng hồ máy có vẻ đã đúng chưa (sau 01/01/2026)?
clock_ok() { [ "$(now_epoch)" -gt 1767225600 ]; }

# Ngày hiện tại theo giờ Việt Nam: YYYY-MM-DD (từ epoch, không dùng `date -d`).
vn_today() {
	t=${1:-$(now_epoch)}
	z=$(( (t + TZ_OFFSET_HOURS * 3600) / 86400 + 719468 ))
	era=$(( z / 146097 ))
	doe=$(( z - era * 146097 ))
	yoe=$(( (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365 ))
	y=$(( yoe + era * 400 ))
	doy=$(( doe - (365 * yoe + yoe / 4 - yoe / 100) ))
	mp=$(( (5 * doy + 2) / 153 ))
	d=$(( doy - (153 * mp + 2) / 5 + 1 ))
	if [ "$mp" -lt 10 ]; then m=$(( mp + 3 )); else m=$(( mp - 9 )); fi
	if [ "$m" -le 2 ]; then y=$(( y + 1 )); fi
	printf '%04d-%02d-%02d' "$y" "$m" "$d"
}

# Số giây từ bây giờ tới lần cập nhật kế tiếp (UPDATE_HOUR:UPDATE_MINUTE giờ VN).
# Nếu chỉ còn <= 5 phút thì coi như lần của hôm nay đã chạy rồi -> lấy ngày mai.
secs_to_next_update() {
	t=$(now_epoch)
	sod=$(( (t + TZ_OFFSET_HOURS * 3600) % 86400 ))
	w=$(( UPDATE_HOUR * 3600 + UPDATE_MINUTE * 60 - sod ))
	[ "$w" -le 300 ] && w=$(( w + 86400 ))
	echo "$w"
}

# ---- Wi-Fi ------------------------------------------------------------------
wifi_is_on() { [ "$(lipc-get-prop com.lab126.cmd wirelessEnable 2>/dev/null)" = "1" ]; }
wifi_on()  { have lipc-set-prop && lipc-set-prop com.lab126.cmd wirelessEnable 1 2>/dev/null; }
wifi_off() { have lipc-set-prop && lipc-set-prop com.lab126.cmd wirelessEnable 0 2>/dev/null; }

# ---- Tải file ---------------------------------------------------------------
# http_get URL ĐÍCH  -> 0 nếu tải được. Nếu lỗi chứng chỉ và ALLOW_INSECURE=1 thì thử lại với -k.
http_get() {
	if [ -z "$CURL_INSECURE" ]; then
		curl -fsL --connect-timeout 15 --max-time 120 -o "$2" "$1" 2>/dev/null
		_hrc=$?
		[ "$_hrc" -eq 0 ] && return 0
		# 35 = lỗi bắt tay SSL, 60 = chứng chỉ không xác thực được, 77 = không đọc được CA bundle
		if [ "$ALLOW_INSECURE" = "1" ] && { [ "$_hrc" -eq 60 ] || [ "$_hrc" -eq 77 ] || [ "$_hrc" -eq 35 ]; }; then
			CURL_INSECURE=1
			log "HTTPS: Kindle không xác thực được chứng chỉ (mã $_hrc) -> tải không kiểm tra chứng chỉ"
		else
			return "$_hrc"
		fi
	fi
	curl -fskL --connect-timeout 15 --max-time 120 -o "$2" "$1" 2>/dev/null
}

# ---- Kiểm tra ảnh PNG ---------------------------------------------------------
# Kích thước mong muốn theo hướng ảnh.
expected_dims() {
	case "$ORIENTATION" in
		landscape) echo "1680 1264" ;;
		*)         echo "1264 1680" ;;
	esac
}

# valid_png FILE -> 0 nếu đúng là PNG, đủ lớn, đúng kích thước (nếu máy có `od`).
valid_png() {
	f=$1
	[ -f "$f" ] || return 1
	size=$(wc -c < "$f" 2>/dev/null)
	[ "${size:-0}" -gt 5000 ] || return 1
	[ "$(dd if="$f" bs=1 skip=1 count=3 2>/dev/null)" = "PNG" ] || return 1
	if have od; then
		set -- $(dd if="$f" bs=1 skip=16 count=8 2>/dev/null | od -An -tu1)
		[ $# -eq 8 ] || return 1
		w=$(( $1 * 16777216 + $2 * 65536 + $3 * 256 + $4 ))
		h=$(( $5 * 16777216 + $6 * 65536 + $7 * 256 + $8 ))
		[ "$w $h" = "$(expected_dims)" ] || { log "Ảnh có kích thước ${w}x${h}, cần $(expected_dims)"; return 1; }
	fi
	return 0
}

# Đường dẫn file screensaver cần ghi đè.
ss_target_file() {
	if [ -n "$SCREENSAVER_FILE" ]; then
		echo "$SCREENSAVER_DIR/$SCREENSAVER_FILE"
		return
	fi
	f=$(ls "$SCREENSAVER_DIR"/*.png 2>/dev/null | head -n 1)
	if [ -n "$f" ]; then echo "$f"; else echo "$SCREENSAVER_DIR/bg_ss00.png"; fi
}
