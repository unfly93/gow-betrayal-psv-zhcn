#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

export VITASDK="${VITASDK:-/usr/local/vitasdk}"
export PATH="$VITASDK/bin:$PATH"

if [[ ! -f "$VITASDK/share/vita.toolchain.cmake" ]]; then
  echo "ERROR: VitaSDK not found at VITASDK=$VITASDK" >&2
  echo "Install VitaSDK (with libvita2d and zlib) or export VITASDK=/path/to/vitasdk." >&2
  exit 1
fi

BRANCH="$(git rev-parse --abbrev-ref HEAD 2>/dev/null || echo unknown)"
SAFE_BRANCH="${BRANCH//\//-}"

case "$BRANCH" in
  zh-cn)
    VPK_NAME="gow-betrayal-zh-cn.vpk"
    ;;
  zh-cn-psv)
    VPK_NAME="gow-betrayal-zh-cn-psv.vpk"
    ;;
  *)
    VPK_NAME="gow-betrayal-${SAFE_BRANCH}.vpk"
    ;;
esac

BUILD_DIR="$ROOT/build-${SAFE_BRANCH}"
if [[ -d "$ROOT/../out" ]]; then
  OUT_DIR="$ROOT/../out/psv-${SAFE_BRANCH}"
else
  OUT_DIR="$ROOT/dist_vpk/${SAFE_BRANCH}"
fi
OUT_VPK="$OUT_DIR/$VPK_NAME"

echo "==> Branch: $BRANCH"
echo "==> Running Python syntax check..."
python3 -m py_compile \
  tools/gow_psp_patches.py \
  psp/gen_locales.py \
  psp/patch_game_psp.py \
  vita/make_assets.py

echo "==> Running host unit & Chinese locale tests (make test)..."
make test

echo "==> Configuring & building PS Vita VPK in $BUILD_DIR..."
rm -f "$ROOT/psp/locale_strings.inc"
cmake -B "$BUILD_DIR" -G Ninja \
  -DCMAKE_TOOLCHAIN_FILE="$VITASDK/share/vita.toolchain.cmake" \
  -DCMAKE_BUILD_TYPE=Release
cmake --build "$BUILD_DIR"

mkdir -p "$OUT_DIR"
cp -f "$BUILD_DIR/gow_betrayal.vpk" "${OUT_VPK}.tmp"
mv -f "${OUT_VPK}.tmp" "$OUT_VPK"

echo "==> Done! Output VPK:"
ls -lh "$OUT_VPK"
