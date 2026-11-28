#!/bin/sh
# Bật chế độ tự động: cài job upstart (tự chạy mỗi lần máy khởi động) và chạy scheduler ngay.

LB_ROOT=${LB_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}
. "$LB_ROOT/bin/common.sh"

PIDFILE=${PIDFILE:-/tmp/lich-ban.pid}
log "Bật chế độ tự động"

started=0
if [ -d /etc/upstart ] && have mntroot; then
	mntroot rw
	cp "$LB_ROOT/lich-ban.conf" /etc/upstart/lich-ban.conf
	rc=$?
	mntroot ro
	if [ "$rc" -eq 0 ]; then
		log "Đã cài /etc/upstart/lich-ban.conf (tự chạy khi khởi động máy)"
		# Nếu job đã chạy rồi thì lệnh này báo lỗi; không sao.
		start lich-ban 2>/dev/null && started=1
		# job vừa khởi động chạy nền trong pre-start; chờ pid xuất hiện
		[ "$started" -eq 1 ] && sleep 2
	else
		log "Không ghi được vào /etc/upstart (mã $rc), chuyển sang chạy nền thủ công"
	fi
fi

if [ ! -f "$PIDFILE" ] || ! kill -0 "$(cat "$PIDFILE" 2>/dev/null)" 2>/dev/null; then
	nohup /bin/sh "$LB_ROOT/bin/scheduler.sh" >/dev/null 2>&1 &
	log "Đã chạy scheduler nền"
fi
