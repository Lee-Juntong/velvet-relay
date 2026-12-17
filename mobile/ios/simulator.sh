#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
app="$(mktemp -d)/VelvetRelay.app"
mkdir "$app"
sdk="$(xcrun --sdk iphonesimulator --show-sdk-path)"
xcrun swiftc -parse-as-library -sdk "$sdk" -target "$(uname -m)-apple-ios17.0-simulator" Relay.swift -o "$app/VelvetRelay"
cat > "$app/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<plist version="1.0"><dict>
<key>CFBundleExecutable</key><string>VelvetRelay</string>
<key>CFBundleIdentifier</key><string>dev.velvet.relay</string>
<key>CFBundleName</key><string>Velvet Relay</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleShortVersionString</key><string>0.2</string>
<key>CFBundleVersion</key><string>2</string>
<key>MinimumOSVersion</key><string>17.0</string>
<key>UILaunchScreen</key><dict/>
<key>UIDeviceFamily</key><array><integer>1</integer></array>
</dict></plist>
PLIST
codesign --force --sign - "$app"
id=$(xcrun simctl list devices available -j | python3 -c 'import json,sys;print(next(d["udid"] for items in json.load(sys.stdin)["devices"].values() for d in items if "iPhone" in d["name"]))')
xcrun simctl bootstatus "$id" -b
xcrun simctl install "$id" "$app"
xcrun simctl launch "$id" dev.velvet.relay
sleep 4
xcrun simctl spawn "$id" launchctl list | grep dev.velvet.relay
