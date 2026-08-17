#!/bin/sh
# 从 work/spk-src 打包 Synology SPK（noarch，手工打包，不依赖 spksrc Docker）
# DSM 要求：外层 plain tar、POSIX ustar、INFO 为首个条目、路径不带 ./ 前缀
set -eu
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SRC="$ROOT/work/spk-src"
OUT="$ROOT/outputs"
STAGE="$ROOT/work/.spk-build"

eval "$(grep -E '^version=' "$SRC/INFO" | sed 's/version=/SPK_VERSION=/' | tr -d '"')"
SPK_NAME="acmesh-${SPK_VERSION}.spk"

rm -rf "$STAGE"
mkdir -p "$STAGE/spk" "$OUT"

chmod +x "$SRC"/scripts/* "$SRC"/target/acme-daemon.sh "$SRC"/target/acme-run-cron.sh "$SRC"/target/bin/acme "$SRC"/target/bin/acmesh-write-env "$SRC"/target/bin/acmesh-read-env "$SRC"/target/bin/acmesh-ctl "$SRC"/target/bin/acmesh-install-sudoers "$SRC"/target/ui/webapi/*.cgi 2>/dev/null || true
chmod +x "$SRC"/target/acme.sh/acme.sh 2>/dev/null || true

mkdir -p "$SRC/target/ui/images"
cp "$SRC"/target/ui/acmesh_*.png "$SRC/target/ui/images/" 2>/dev/null || true
find "$SRC/target" \( -name '__pycache__' -o -name '*.pyc' -o -name '.DS_Store' \) -exec rm -rf {} + 2>/dev/null || true

# package.tgz -> /var/packages/acmesh/target/
COPYFILE_DISABLE=1 tar --format=ustar --no-xattrs -C "$SRC/target" -czf "$STAGE/package.tgz" .

cp "$SRC/INFO" "$SRC/PACKAGE_ICON.PNG" "$SRC/PACKAGE_ICON_256.PNG" "$STAGE/spk/"
cp -R "$SRC/scripts" "$SRC/conf" "$SRC/WIZARD_UIFILES" "$STAGE/spk/"
if [ -d "$SRC/conf_72" ]; then
    cp -R "$SRC/conf_72" "$STAGE/spk/"
fi
cp "$STAGE/package.tgz" "$STAGE/spk/"

# 外层 SPK：显式列出条目，INFO 必须第一个（不可用 tar -C dir .）
COPYFILE_DISABLE=1 tar --format=ustar --no-xattrs -C "$STAGE/spk" -cf "$STAGE/$SPK_NAME" \
    INFO \
    package.tgz \
    PACKAGE_ICON.PNG \
    PACKAGE_ICON_256.PNG \
    scripts \
    conf \
    conf_72 \
    WIZARD_UIFILES

cp "$STAGE/$SPK_NAME" "$OUT/$SPK_NAME"
cp "$STAGE/$SPK_NAME" "$ROOT/work/$SPK_NAME"
cp "$STAGE/package.tgz" "$ROOT/work/package.tgz"
# macOS 扩展属性可能导致 DSM 拒收
if command -v xattr >/dev/null 2>&1; then
    xattr -cr "$OUT/$SPK_NAME" "$ROOT/work/$SPK_NAME" 2>/dev/null || true
fi

FIRST="$(tar -tf "$OUT/$SPK_NAME" | head -1)"
if [ "$FIRST" != "INFO" ]; then
    echo "ERROR: first tar entry is '$FIRST', expected INFO" >&2
    exit 1
fi
if tar -tf "$OUT/$SPK_NAME" | grep -q '^\./'; then
    echo "ERROR: SPK contains ./ prefixed paths (DSM may reject)" >&2
    exit 1
fi

echo "Built: $OUT/$SPK_NAME"
ls -lh "$OUT/$SPK_NAME"
echo "--- SPK contents (ustar, INFO first) ---"
tar -tvf "$OUT/$SPK_NAME"
