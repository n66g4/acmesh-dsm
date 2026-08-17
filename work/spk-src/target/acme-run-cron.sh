#!/bin/sh
# 续期：由 root 守护进程直接调用，不再 sudo
CTL="${SYNOPKG_PKGDEST:-/var/packages/acmesh/target}/bin/acmesh-ctl"
exec "$CTL" cron "${1:-scheduled}"
