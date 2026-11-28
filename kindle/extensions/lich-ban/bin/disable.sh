#!/bin/sh
# Tắt chế độ tự động: dừng scheduler và gỡ job upstart.

LB_ROOT=${LB_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}
. "$LB_ROOT/bin/common.sh"

PIDFILE=${PIDFILE:-/tmp/lich-ban.pid}
log "Tắt chế độ tự động"

if [ -f /etc/upstart/lich-ban.conf ] && have mntroot; then
	stop lich-ban 2>/dev/null
	mntroot rw
	rm -f /etc/upstart/lich-ban.conf
	mntroot ro
	log "Đã gỡ /etc/upstart/lich-ban.conf"
fi

if [ -f "$PIDFILE" ]; then
	pid=$(cat "$PIDFILE" 2>/dev/null)
	[ -n "$pid" ] && kill "$pid" 2>/dev/null
	rm -f "$PIDFILE"
	log "Đã dừng scheduler (pid $pid)"
fi
