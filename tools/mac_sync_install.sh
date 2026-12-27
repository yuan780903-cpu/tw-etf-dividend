#!/bin/bash
# 安裝或移除「會員資料自動部署」:bash tools/mac_sync_install.sh [remove]
L=com.bafeiyuan.datasync; B="$HOME/Library/Application Support/bfy-sync"; F="$HOME/Library/LaunchAgents/$L.plist"; R="$(cd "$(dirname "$0")/.." && pwd)"
launchctl bootout "gui/$(id -u)/$L" 2>/dev/null
[ "$1" = remove ] && { rm -f "$F"; echo "已移除排程(私有庫與已部署的資料都保留)"; exit 0; }
mkdir -p "$B" "$HOME/Library/LaunchAgents"; cp "$R/tools/mac_sync.sh" "$B/sync.sh"
# RunAtLoad=開機登入就跑;WatchPaths=連上或切換網路時跑;StartInterval=醒著時每小時檢查;ThrottleInterval=兩次至少隔 5 分鐘
cat > "$F" <<P
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>Label</key><string>$L</string>
<key>ProgramArguments</key><array><string>/usr/bin/caffeinate</string><string>-i</string><string>/bin/bash</string><string>$B/sync.sh</string></array>
<key>RunAtLoad</key><true/>
<key>WatchPaths</key><array><string>/private/var/run/resolv.conf</string></array>
<key>StartInterval</key><integer>3600</integer>
<key>ThrottleInterval</key><integer>300</integer>
<key>ProcessType</key><string>Background</string>
</dict></plist>
P
sleep 1; plutil -lint "$F" && launchctl bootstrap "gui/$(id -u)" "$F" && echo "已安裝:開機登入、連上網路就跑,之後每小時檢查一次"
