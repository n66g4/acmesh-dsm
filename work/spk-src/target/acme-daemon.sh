#!/bin/sh
# acme.sh 守护进程（root）：处理配置页签发请求 + 按周期续期
VAR="${SYNOPKG_PKGVAR:-/var/packages/acmesh/var}"
DEST="${SYNOPKG_PKGDEST:-/var/packages/acmesh/target}"
CTL="$DEST/bin/acmesh-ctl"
REQ="$VAR/issue.req"
export HOME="$VAR"

normalize_interval() {
    _iv="${ACME_CRON_INTERVAL_SECONDS:-2592000}"
    case "$_iv" in
        1296000|2592000|7776000) echo "$_iv" ;;
        *) echo 2592000 ;;
    esac
}

last_cron=0
while true; do
    if [ -f "$VAR/acme.env" ]; then
        set -a
        # shellcheck disable=SC1091
        . "$VAR/acme.env"
        set +a
    fi
    INTERVAL="$(normalize_interval)"
    now=$(date +%s)

    if [ -f "$REQ" ]; then
        domain=$(head -n 1 "$REQ" | tr -d '\r')
        if [ -n "$domain" ] && [ -x "$CTL" ]; then
            ACMESH_FORCE_ISSUE=1 "$CTL" issue "$domain"
            rc=$?
            if [ "$rc" -eq 0 ] || [ "$rc" -eq 2 ] || [ "$rc" -eq 4 ]; then
                rm -f "$REQ"
            fi
        else
            rm -f "$REQ"
        fi
    fi

    if [ "$last_cron" -eq 0 ] || [ $((now - last_cron)) -ge "$INTERVAL" ]; then
        if [ -x "$CTL" ]; then
            "$CTL" cron scheduled
        elif [ -x "$VAR/acme.sh/acme.sh" ]; then
            "$VAR/acme.sh/acme.sh" --cron --home "$VAR" >> "$VAR/acme.log" 2>&1
        fi
        last_cron="$now"
    fi
    sleep 3
done
