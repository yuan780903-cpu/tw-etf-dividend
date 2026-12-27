#!/bin/bash
# 🔐 會員資料自動部署(Mac 版,2026-12-27 本人同意:開機登入、連上網路就觸發,醒著時每小時再檢查;雲端金鑰設好就移除,避免重複部署)
# 抓公開專案最新資料 → 同步私有庫 tw-etf-private → 部署 etf-data。沒有新資料就結束。只用這台 Mac 既有的 gh / wrangler 授權,不含任何金鑰。
# 安裝/移除:tools/mac_sync_install.sh [remove]   紀錄:~/Library/Logs/bfy-sync.log
export PATH="$HOME/.nodejs/bin:$HOME/bin:/usr/bin:/bin:/usr/sbin:/sbin" LANG=zh_TW.UTF-8 GIT_TERMINAL_PROMPT=0 CI=1
B="$HOME/Library/Application Support/bfy-sync"; SRC="$B/src"; P="$HOME/repos/tw-etf-private"; LOG="$HOME/Library/Logs/bfy-sync.log"; LOCK="$B/lock"
mkdir -p "$B"; [ -f "$LOG" ] && [ "$(stat -f %z "$LOG")" -gt 500000 ] && tail -300 "$LOG" > "$LOG.t" && mv "$LOG.t" "$LOG"
say(){ echo "[$(date '+%F %T')] $*" >> "$LOG"; }
# 逾時就把整組程式結束(秒數 指令…)
lim(){ perl -e '$t=shift;$p=fork;if(!$p){setpgrp(0,0);exec @ARGV or exit 127}$SIG{ALRM}=sub{kill "TERM",-$p;sleep 3;kill "KILL",-$p;exit 124};alarm $t;waitpid $p,0;exit($?>>8||($?&127?1:0))' "$@"; }
find "$LOCK" -maxdepth 0 -mmin +90 -exec rmdir {} \; 2>/dev/null
mkdir "$LOCK" 2>/dev/null || { say "上一次還在跑,這次略過"; exit 0; }
trap 'rmdir "$LOCK" 2>/dev/null' EXIT
fail(){ say "❌ $1"; exit 1; }
for i in $(seq 1 12); do curl -sfm 8 -o /dev/null https://github.com && break; [ "$i" = 12 ] && fail "沒有網路,連上後會自動再跑"; sleep 10; done

if [ -d "$SRC/.git" ]; then
  rm -f "$SRC/.git/index.lock" "$SRC/.git/shallow.lock"
  lim 300 git -C "$SRC" fetch -q --depth 1 origin main >> "$LOG" 2>&1 && git -C "$SRC" reset -q --hard FETCH_HEAD || fail "抓最新資料失敗"
else
  rm -rf "$SRC"
  lim 600 git clone -q --depth 1 https://github.com/yuan780903-cpu/tw-etf-dividend.git "$SRC" >> "$LOG" 2>&1 || fail "第一次下載失敗"
fi
V=$(git -C "$SRC" rev-parse HEAD:data HEAD:scripts HEAD:dataserver | tr '\n' ' ')
[ "$1" != "--force" ] && [ "$V" = "$(cat "$B/done" 2>/dev/null)" ] && { say "沒有新資料"; exit 0; }
N=$(find "$SRC/data" -name '*.json' | wc -l | tr -d ' ')
[ "$N" -gt 3000 ] && python3 -c 'import json,sys; assert len(json.load(open(sys.argv[1]))["etfs"])>200' "$SRC/data/summary.json" 2>>"$LOG" || fail "資料不完整($N 檔),不部署"

if [ "$V" != "$(cat "$B/priv" 2>/dev/null)" ]; then
  rsync -a --delete --exclude 'breadth/raw' --exclude 'fundamentals.json' --exclude '*_log.txt' "$SRC/data/" "$P/data/" \
    && rsync -a --delete --exclude '__pycache__' "$SRC/scripts/" "$P/scripts/" \
    && rsync -a --exclude '.wrangler' "$SRC/dataserver/" "$P/dataserver/" || fail "複製到私有庫失敗"
  cd "$P" || fail "找不到私有庫"
  git add -A data scripts dataserver
  git diff --cached --quiet || git commit -qm "資料同步 $(date '+%F %H:%M')" >> "$LOG" 2>&1
  lim 600 git -c http.postBuffer=52428800 push -q origin main >> "$LOG" 2>&1 && echo "$V" > "$B/priv" || say "⚠️ 私有庫推送失敗,下次再試(不影響部署)"
fi

cd "$P/dataserver" || fail "找不到 dataserver"
for i in 1 2; do
  if lim 1200 npx -y wrangler@4 deploy > "$B/deploy.log" 2>&1 < /dev/null; then
    echo "$V" > "$B/done"; say "✅ 部署完成($N 檔) $(grep -o 'Uploaded [0-9]* files.*' "$B/deploy.log")"; exit 0
  fi
  say "部署第 $i 次沒成功:$(grep -iE 'error|failed' "$B/deploy.log" | tail -1 | cut -c1-200)"; sleep 20
done
fail "部署失敗,下次觸發再試"
