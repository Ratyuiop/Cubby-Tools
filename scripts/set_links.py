#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
一次性把仓库里的占位地址换成你自己的 GitHub 用户名 / 仓库名。

用法：
    python scripts/set_links.py 你的用户名 仓库名
例：
    python scripts/set_links.py xiaoming cubby-tools

它会自动改：
  1. index.html 里“下载电脑版”按钮的直链
  2. desktop/pages/station.html 里同一处
  3. desktop/main.py 顶部的 UPDATE_BASE（桌面版自动更新地址）
"""

import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(1)
    user, repo = sys.argv[1].strip(), sys.argv[2].strip()

    targets = [
        os.path.join(ROOT, "index.html"),
        os.path.join(ROOT, "desktop", "pages", "station.html"),
    ]
    for p in targets:
        if not os.path.exists(p):
            continue
        s = open(p, "r", encoding="utf-8").read()
        s = s.replace("__GITHUB_USER__", user).replace("__GITHUB_REPO__", repo)
        setup = "https://github.com/%s/%s/releases/latest/download/CubbyTools-Setup.exe" % (user, repo)
        s = re.sub(r'href="https://aka\.doubaocdn\.com/s/[^"]+"(\s+id="dlBtn"|\s+target="_blank")', 'href="%s"\\1' % setup, s)
        s = s.replace('id="dlBtn" style="display:inline-flex;align-items:center;text-decoration:none" href="https://aka.doubaocdn.com/s/SE8UO4tCV4"', 'id="dlBtn" style="display:inline-flex;align-items:center;text-decoration:none" href="%s"' % setup)
        open(p, "w", encoding="utf-8").write(s)
        print("已改：%s" % os.path.relpath(p, ROOT))

    dp = os.path.join(ROOT, "download.html")
    if os.path.exists(dp):
        s = open(dp, "r", encoding="utf-8").read()
        s = re.sub(r'(id="dl64"\s+href=")[^"]+(")', r'\g<1>https://github.com/%s/%s/releases/latest/download/CubbyTools-Setup-x64.exe\2' % (user, repo), s)
        s = re.sub(r'(id="dl86"\s+href=")[^"]+(")', r'\g<1>https://github.com/%s/%s/releases/latest/download/CubbyTools-Setup-x86.exe\2' % (user, repo), s)
        open(dp, "w", encoding="utf-8").write(s)
        print("已改：download.html（32/64 位直链）")

    mp = os.path.join(ROOT, "desktop", "main.py")
    if os.path.exists(mp):
        s = open(mp, "r", encoding="utf-8").read()
        url = "https://%s.github.io/%s" % (user, repo)
        s2, n = re.subn(r'(?m)^UPDATE_BASE = ".*?"',
                        'UPDATE_BASE = "%s"' % url, s)
        if n == 0:
            print("警告：desktop/main.py 里没找到 UPDATE_BASE，请手动改")
        else:
            open(mp, "w", encoding="utf-8").write(s2)
            print("已改：desktop/main.py → UPDATE_BASE = %s" % url)

    print("\n别忘了：改完重新跑一次 python scripts/build_release.py")


if __name__ == "__main__":
    main()
