#!/bin/sh
# Vòng lặp nền: cập nhật -> ngủ tới giờ cập nhật kế tiếp (đặt đồng hồ RTC để máy tự thức dậy) -> lặp lại.
# Cách ngủ/thức dựa trên onlinescreensaver (lipc powerd rtcWakeup).

LB_ROOT=${LB_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}
. "$LB_ROOT/bin/common.sh"

PIDFILE=${PIDFILE:-/tmp/lich-ban.pid}

# Chỉ cho một bản chạy
if [ -f "$PIDFILE" ] && kill -0 "$(cat "$PIDFILE" 2>/dev/null)" 2>/dev/null; then
	log "Scheduler đã chạy (pid $(cat "$PIDFILE")), thoát"
	exit 0
fi
echo $$ > "$PIDFILE"
# Không bắt INT/TERM: để tín hiệu dừng tiến trình ngay (shell sẽ trì hoãn trap tới khi lệnh con
# `lipc-wait-event` kết thúc, có thể hàng giờ). File pid cũ được nhận ra bằng `kill -0`.
trap 'rm -f "$PIDFILE"' EXIT

# wait_for GIÂY: chờ đủ số giây, và mỗi khi máy báo sắp ngủ thì hẹn giờ thức dậy.
wait_for() {
	end=$(( $(now_epoch) + $1 ))
	while :; do
		remain=$(( end - $(now_epoch) ))
		[ "$remain" -le 5 ] && break
		if have lipc-wait-event; then
			t0=$(now_epoch)
			ev=$(lipc-wait-event -s "$remain" com.lab126.powerd readyToSuspend,wakeupFromSuspend,resuming 2>/dev/null)
			case "$ev" in
				readyToSuspend*)
					remain=$(( end - $(now_epoch) ))
					[ "$remain" -gt 5 ] || break
					chunk=$remain
					[ "$chunk" -gt "$MAX_RTC_SECS" ] && chunk=$MAX_RTC_SECS
					lipc-set-prop -i com.lab126.powerd rtcWakeup "$chunk" 2>/dev/null
					log "Máy sắp ngủ: hẹn thức dậy sau ${chunk}s (còn ${remain}s tới lần cập nhật)"
					;;
				"")
					# hết thời gian chờ hoặc lệnh lỗi: tránh vòng lặp quay vô ích
					[ $(( $(now_epoch) - t0 )) -lt 2 ] && sleep 5
					;;
			esac
		else
			chunk=$remain
			[ "$chunk" -gt 3600 ] && chunk=3600
			sleep "$chunk"
		fi
	done
}

log "Scheduler khởi động (pid $$), cập nhật lúc ${UPDATE_HOUR}:$(printf '%02d' "$UPDATE_MINUTE") giờ VN"

retries=0
while :; do
	sh "$LB_ROOT/bin/update.sh"
	rc=$?

	if ! clock_ok; then
		log "Đồng hồ máy chưa đúng, thử lại sau 1 giờ"
		wait=3600
	elif [ "$rc" -eq 0 ]; then
		retries=0
		wait=$(secs_to_next_update)
	else
		retries=$(( retries + 1 ))
		if [ "$retries" -le "$MAX_RETRIES" ]; then
			wait=$(( RETRY_MINUTES * 60 ))
			log "Chưa xong (mã $rc), thử lại lần $retries/$MAX_RETRIES sau ${RETRY_MINUTES} phút"
		else
			retries=0
			wait=$(secs_to_next_update)
			log "Hết số lần thử, chờ tới lần cập nhật kế tiếp"
		fi
	fi

	log "Ngủ ${wait}s (~$(( wait / 3600 )) giờ)"
	wait_for "$wait"
done
