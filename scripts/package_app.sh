#!/bin/zsh
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
DIST_DIR="$ROOT_DIR/dist"
APP_NAME="WhisperASR Live Translate"
APP_DIR="$DIST_DIR/$APP_NAME.app"
CONTENTS_DIR="$APP_DIR/Contents"
MACOS_DIR="$CONTENTS_DIR/MacOS"
RESOURCES_DIR="$CONTENTS_DIR/Resources"
ZIP_PATH="$DIST_DIR/WhisperASR-Live-Translate-macOS.zip"

rm -rf "$DIST_DIR"
mkdir -p "$MACOS_DIR" "$RESOURCES_DIR"

cp "$ROOT_DIR/app-resources/watch_translate.py" "$RESOURCES_DIR/watch_translate.py"
cp "$ROOT_DIR/app-resources/window_list.swift" "$RESOURCES_DIR/window_list.swift"
cp "$ROOT_DIR/app-resources/ocr.swift" "$RESOURCES_DIR/ocr.swift"
chmod +x "$RESOURCES_DIR/watch_translate.py"

cat > "$CONTENTS_DIR/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleDisplayName</key>
  <string>WhisperASR Live Translate</string>
  <key>CFBundleExecutable</key>
  <string>WhisperASR Live Translate</string>
  <key>CFBundleIdentifier</key>
  <string>local.whisperasr-live-translate</string>
  <key>CFBundleName</key>
  <string>WhisperASR Live Translate</string>
  <key>CFBundlePackageType</key>
  <string>APPL</string>
  <key>CFBundleShortVersionString</key>
  <string>0.1.0</string>
  <key>CFBundleVersion</key>
  <string>1</string>
  <key>LSMinimumSystemVersion</key>
  <string>14.0</string>
  <key>NSHumanReadableCopyright</key>
  <string>Copyright 2026</string>
</dict>
</plist>
PLIST

cat > "$MACOS_DIR/$APP_NAME" <<'LAUNCHER'
#!/bin/zsh
set -euo pipefail

RESOURCE_DIR="$(cd "$(dirname "$0")/../Resources" && pwd)"
COMMAND="cd ${(q)RESOURCE_DIR} && ./watch_translate.py --interval 2 --copy"

/usr/bin/osascript <<OSA
tell application "Terminal"
  activate
  do script "$COMMAND"
end tell
OSA
LAUNCHER

chmod +x "$MACOS_DIR/$APP_NAME"

(
  cd "$DIST_DIR"
  COPYFILE_DISABLE=1 /usr/bin/ditto -c -k --norsrc --keepParent "$APP_NAME.app" "$ZIP_PATH"
)

echo "Built:"
echo "  $APP_DIR"
echo "  $ZIP_PATH"
