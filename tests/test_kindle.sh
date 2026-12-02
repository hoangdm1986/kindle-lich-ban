#!/usr/bin/env bash
# Kiểm tra các script của Kindle bằng dash (gần với busybox ash), máy chủ HTTP giả và
# các lệnh lipc/eips giả. Chạy từ thư mục gốc repo:   bash tests/test_kindle.sh
set -u
REPO=$(cd "$(dirname "$0")/.." && pwd)
SH=${SH:-dash}
T=$(mktemp -d)
PORT=$(python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1]); s.close()')
pass=0; fail=0
ok()   { pass=$((pass+1)); echo "  ✓ $1"; }
bad()  { fail=$((fail+1)); echo "  ✗ $1"; }
check() { if eval "$2"; then ok "$1"; else bad "$1   [$2]"; fi; }
cleanup() { kill "${SRV:-}" 2>/dev/null; rm -rf "$T"; }
trap cleanup EXIT

epoch_vn() { python3 -c "import sys,datetime as d; print(int(d.datetime.fromisoformat(sys.argv[1]).replace(tzinfo=d.timezone(d.timedelta(hours=7))).timestamp()))" "$1"; }

# ---- dựng môi trường giả ---------------------------------------------------------------
mkdir -p "$T/site" "$T/ss" "$T/tmp" "$T/bin" "$T/ext"
cp -r "$REPO/kindle/extensions/lich-ban/." "$T/ext/"
python3 "$REPO/generator/render.py" --out "$T/site" --date 2026-11-28 --now 2026-11-28T03:17:00 \
        --weather-json "$REPO/tests/fixtures/open_meteo_sample.json" >/dev/null || { echo "render lỗi"; exit 1; }
python3 -c "from PIL import Image; Image.new('L',(1264,1680),200).save('$T/ss/bg_ss00.png')"
cp "$T/ss/bg_ss00.png" "$T/original.png"

cat > "$T/bin/lipc-get-prop" <<EOF
#!/bin/sh
case "\$*" in
  "com.lab126.cmd wirelessEnable") cat "$T/wifi" 2>/dev/null || echo 0 ;;
  "com.lab126.powerd status") echo "Powerd state: Screen Saver" ;;
esac
EOF
cat > "$T/bin/lipc-set-prop" <<EOF
#!/bin/sh
echo "\$*" >> "$T/lipc.log"
case "\$*" in
  "com.lab126.cmd wirelessEnable "*) echo "\${3}" > "$T/wifi" ;;
esac
EOF
cat > "$T/bin/eips" <<EOF
#!/bin/sh
echo "\$*" >> "$T/eips.log"
for last in "\$@"; do :; done
cp "\$last" "$T/eips.last" 2>/dev/null
EOF
cat > "$T/bin/lipc-wait-event" <<EOF
#!/bin/sh
if [ ! -f "$T/waited" ]; then touch "$T/waited"; echo readyToSuspend; else sleep 30; fi
EOF
chmod +x "$T"/bin/*

python3 -m http.server "$PORT" --bind 127.0.0.1 --directory "$T/site" >"$T/http.log" 2>&1 &
SRV=$!
for _ in $(seq 1 50); do curl -s -o /dev/null "http://127.0.0.1:$PORT/date.txt" && break; sleep 0.1; done

run_update() {  # $1 = LB_NOW ; các biến còn lại qua môi trường của người gọi
	env PATH="$T/bin:$PATH" LB_ROOT="$T/ext" LB_NOW="$1" IMAGE_BASE_URL="http://127.0.0.1:$PORT" \
	    SCREENSAVER_DIR="$T/ss" TMP_DIR="$T/tmp" NETWORK_TIMEOUT="${NETWORK_TIMEOUT:-6}" ORIENTATION="${ORIENTATION:-rot90}" \
	    "$SH" "$T/ext/bin/update.sh"
}
NOW=$(epoch_vn 2026-11-28T04:30:20)

echo "== vn_today so với Python (500 mốc ngẫu nhiên 2026–2060, kể cả sát nửa đêm)"
python3 - "$T" <<'EOF'
import random, datetime as d, sys
random.seed(7)
tz = d.timezone(d.timedelta(hours=7))
pts = []
for _ in range(480):
    pts.append(random.randint(1767225600, 2900000000))
for day in ("2028-02-29", "2026-12-31", "2100-03-01", "2027-01-01", "2030-02-28"):
    for hm in ("00:00:00", "23:59:59", "06:59:59", "07:00:00"):
        pts.append(int(d.datetime.fromisoformat(f"{day}T{hm}").replace(tzinfo=d.timezone.utc).timestamp()))
open(sys.argv[1] + "/pts.txt", "w").write("\n".join(f"{p} {d.datetime.fromtimestamp(p, tz).date()}" for p in pts) + "\n")
EOF
bad_n=0
while read -r ts want; do
	got=$(env LB_ROOT="$T/ext" "$SH" -c '. "$LB_ROOT/bin/common.sh"; vn_today '"$ts")
	[ "$got" = "$want" ] || { bad_n=$((bad_n+1)); echo "    lệch: $ts → $got (cần $want)"; }
done < "$T/pts.txt"
check "vn_today khớp Python ($(wc -l < "$T/pts.txt") mốc)" "[ $bad_n -eq 0 ]"

echo "== secs_to_next_update"
sn() { env LB_ROOT="$T/ext" LB_NOW="$(epoch_vn "$1")" "$SH" -c '. "$LB_ROOT/bin/common.sh"; secs_to_next_update'; }
check "03:00 → còn 5400s"            "[ \"$(sn 2026-11-28T03:00:00)\" = 5400 ]"
check "10:00 → còn 66600s (18h30)"   "[ \"$(sn 2026-11-28T10:00:00)\" = 66600 ]"
check "04:30:40 (vừa chạy) → ~24h"   "[ \"$(sn 2026-11-28T04:30:40)\" = 86360 ]"
check "23:59:59 → 04:30 hôm sau"     "[ \"$(sn 2026-11-28T23:59:59)\" = 16201 ]"

echo "== update.sh: ảnh mới, đúng ngày"
rm -f "$T/eips.log" "$T/lipc.log" "$T/ext/last_date" "$T/ext/lich-ban.log"
run_update "$NOW"; rc=$?
check "mã thoát 0"                            "[ $rc -eq 0 ]"
check "screensaver bị thay bằng calendar_rot90.png" "cmp -s '$T/ss/bg_ss00.png' '$T/site/calendar_rot90.png'"
check "last_date = 2026-11-28"                "[ \"\$(cat '$T/ext/last_date')\" = 2026-11-28 ]"
check "đã gọi eips -f -g để vẽ lại"           "grep -q -- '-f -g $T/ss/bg_ss00.png' '$T/eips.log'"
check "Wi-Fi: bật rồi tắt"                    "grep -q 'wirelessEnable 1' '$T/lipc.log' && grep -q 'wirelessEnable 0' '$T/lipc.log'"
check "không để lại file tạm"                 "[ -z \"\$(ls '$T/tmp')\" ]"
check "không còn file .new"                   "[ ! -e '$T/ss/bg_ss00.png.new' ]"

echo "== update.sh: REDRAW_FLIP=1 vẽ lại bằng ảnh xoay ngược"
rm -f "$T/eips.log" "$T/eips.last" "$T/ext/last_date"
REDRAW_FLIP=1 run_update "$NOW"; rc=$?
check "mã thoát 0"                                 "[ $rc -eq 0 ]"
check "screensaver vẫn là calendar_rot90.png"      "cmp -s '$T/ss/bg_ss00.png' '$T/site/calendar_rot90.png'"
check "eips vẽ ảnh calendar_rot270.png"           "cmp -s '$T/eips.last' '$T/site/calendar_rot270.png'"
check "không để lại file tạm"                      "[ -z \"\$(ls '$T/tmp')\" ]"

echo "== update.sh: chạy lại khi ảnh đã mới"
rm -f "$T/eips.log"; : > "$T/http.log"
run_update "$NOW"; rc=$?
check "mã thoát 0"                            "[ $rc -eq 0 ]"
check "không tải lại ảnh PNG"                 "! grep -q 'calendar_rot90.png' '$T/http.log'"
check "không vẽ lại màn hình"                 "[ ! -e '$T/eips.log' ]"

echo "== update.sh: sang ngày mới nhưng máy chủ chưa kịp tạo ảnh"
run_update "$(epoch_vn 2026-11-29T04:30:20)"; rc=$?
check "mã thoát 2 (cũ, cần thử lại)"          "[ $rc -eq 2 ]"

echo "== update.sh: ảnh sai kích thước bị từ chối, ảnh cũ giữ nguyên"
cp "$T/ss/bg_ss00.png" "$T/before.png"; rm -f "$T/ext/last_date"
cp "$T/site/calendar_rot90.png" "$T/site/calendar_landscape.png.bak"
python3 -c "import os; from PIL import Image; Image.frombytes('L',(800,600),os.urandom(800*600)).save('$T/site/calendar_rot90.png')"
run_update "$NOW"; rc=$?
check "mã thoát 1"                            "[ $rc -eq 1 ]"
check "ảnh screensaver không đổi"             "cmp -s '$T/ss/bg_ss00.png' '$T/before.png'"
check "ghi log lý do sai kích thước"          "grep -q 'kích thước 800x600' '$T/ext/lich-ban.log'"

echo "== update.sh: file không phải PNG bị từ chối"
echo "<html>404 giả</html>" > "$T/site/calendar_rot90.png"
run_update "$NOW"; rc=$?
check "mã thoát 1"                            "[ $rc -eq 1 ]"
check "ảnh screensaver không đổi"             "cmp -s '$T/ss/bg_ss00.png' '$T/before.png'"
mv "$T/site/calendar_landscape.png.bak" "$T/site/calendar_rot90.png"

echo "== update.sh: ORIENTATION=landscape cần ảnh 1680x1264"
rm -f "$T/ext/last_date"
ORIENTATION=landscape run_update "$NOW"; rc=$?
check "mã thoát 0"                            "[ $rc -eq 0 ]"
check "đã dùng calendar_landscape.png"        "cmp -s '$T/ss/bg_ss00.png' '$T/site/calendar_landscape.png'"
ORIENTATION=sai run_update "$NOW"; rc=$?
check "ORIENTATION sai → mã thoát 1"          "[ $rc -eq 1 ]"

echo "== update.sh: mất mạng"
cp "$T/ss/bg_ss00.png" "$T/before.png"
env PATH="$T/bin:$PATH" LB_ROOT="$T/ext" LB_NOW="$NOW" IMAGE_BASE_URL="http://127.0.0.1:1" SCREENSAVER_DIR="$T/ss" \
    TMP_DIR="$T/tmp" NETWORK_TIMEOUT=4 "$SH" "$T/ext/bin/update.sh"; rc=$?
check "mã thoát 1"                            "[ $rc -eq 1 ]"
check "ảnh screensaver không đổi"             "cmp -s '$T/ss/bg_ss00.png' '$T/before.png'"
check "Wi-Fi vẫn được tắt lại"                "[ \"\$(cat '$T/wifi')\" = 0 ]"

echo "== update.sh: chưa cấu hình URL"
env PATH="$T/bin:$PATH" LB_ROOT="$T/ext" LB_NOW="$NOW" SCREENSAVER_DIR="$T/ss" TMP_DIR="$T/tmp" "$SH" "$T/ext/bin/update.sh"; rc=$?
check "mã thoát 1"                            "[ $rc -eq 1 ]"

echo "== scheduler.sh: hẹn giờ thức dậy và chỉ chạy một bản"
rm -f "$T/lipc.log" "$T/waited" "$T/ext/lich-ban.log"
printf '#!/bin/sh\nexit 0\n' > "$T/ext/bin/update.sh"        # giả lập: cập nhật luôn thành công
( env PATH="$T/bin:$PATH" LB_ROOT="$T/ext" LB_NOW="$NOW" PIDFILE="$T/pid" TMP_DIR="$T/tmp" "$SH" "$T/ext/bin/scheduler.sh" ) &
SCHED=$!
sleep 2
env PATH="$T/bin:$PATH" LB_ROOT="$T/ext" LB_NOW="$NOW" PIDFILE="$T/pid" TMP_DIR="$T/tmp" "$SH" "$T/ext/bin/scheduler.sh"
check "bản thứ hai thoát ngay"                "grep -q 'đã chạy' '$T/ext/lich-ban.log'"
want=$(( 86400 - 20 ))                                         # 04:30:20 → còn 86380s tới 04:30 hôm sau
check "tính đúng thời gian ngủ (86380s)"      "grep -q 'Ngủ ${want}s' '$T/ext/lich-ban.log'"
check "hẹn rtcWakeup 18000s (trần 5 giờ)"     "grep -q 'powerd rtcWakeup 18000' '$T/lipc.log'"
check "có file pid"                           "[ -s '$T/pid' ]"
SPID=$(cat "$T/pid")
kill "$SPID" 2>/dev/null; sleep 0.5
check "SIGTERM dừng scheduler ngay (không bị trì hoãn)" "! kill -0 $SPID 2>/dev/null"
pkill -f "lipc-wait-event" 2>/dev/null; pkill -f "sleep 30" 2>/dev/null

echo
echo "Kết quả: $pass đạt, $fail lỗi"
[ "$fail" -eq 0 ]
