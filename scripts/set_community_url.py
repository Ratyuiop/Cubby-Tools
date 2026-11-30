#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
把主站里的社区上传网关地址改成你的 Worker 地址。

用法：
    python scripts/set_community_url.py https://cubby-community.xxx.workers.dev
"""
import os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PARENT = os.path.dirname(ROOT)

def main():
    if len(sys.argv) < 2:
        print(__doc__); sys.exit(1)
    url = sys.argv[1].strip().rstrip("/")
    if not re.match(r"^https?://", url):
        raise SystemExit("地址要以 http:// 或 https:// 开头")
    targets = [
        os.path.join(ROOT, "index.html"),
        os.path.join(ROOT, "desktop", "pages", "station.html"),
        os.path.join(PARENT, "CubbyTools 主站.html"),
        os.path.join(PARENT, "CubbyTools.html"),
        os.path.join(PARENT, "CubbyTools 桌面版", "pages", "station.html"),
    ]
    for p in targets:
        if not os.path.exists(p):
            continue
        s = open(p, "r", encoding="utf-8").read()
        s2, n = re.subn(r'window\.CUBBY_UPLOAD_URL\s*=\s*"[^"]*"',
                        'window.CUBBY_UPLOAD_URL = "%s"' % url, s)
        if n == 0:
            print("警告：%s 里没找到 CUBBY_UPLOAD_URL" % os.path.relpath(p, ROOT))
        else:
            open(p, "w", encoding="utf-8").write(s2)
            print("已改：%s" % os.path.relpath(p, ROOT))
    print("改完重新跑 build_release.py，并重新上传 index.html。")

if __name__ == "__main__":
    main()
