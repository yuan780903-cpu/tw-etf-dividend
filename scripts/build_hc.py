"""持股每日健檢警示檔:用 node 執行 build_hc.js(規則取自 index.html)-> data/hc_alerts.json"""
import os, subprocess, sys
sys.exit(subprocess.run(["node", os.path.join(os.path.dirname(os.path.abspath(__file__)), "build_hc.js")]).returncode)
