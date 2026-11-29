#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
生成 version.json（网站和桌面版都靠它判断要不要更新）。

规则：只有 index.html / data/sites.json 内容真的变了才会换版本号；
内容没变就沿用旧版本，避免客户端白下载。

用法：
    python scripts/build_sites.py      # 若改了 03 教具，先把名录抽成 json（可选）
    python scripts/build_release.py    # 生成/刷新 version.json
"""

import hashlib
import json
import os
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATION = os.path.join(ROOT, "index.html")
SITES = os.path.join(ROOT, "data", "sites.json")
VERSION = os.path.join(ROOT, "version.json")
MANIFEST = os.path.join(ROOT, "tools", "manifest.json")


def sha1(path):
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    if not os.path.exists(SITES):
        raise SystemExit("找不到 data/sites.json，先跑 scripts/build_sites.py")
    if not os.path.exists(STATION):
        raise SystemExit("找不到 index.html")

    count = len(json.load(open(SITES, "r", encoding="utf-8")))
    s_sha = sha1(STATION)
    d_sha = sha1(SITES)
    m_sha = sha1(MANIFEST) if os.path.exists(MANIFEST) else ""
    fingerprint = s_sha[:12] + d_sha[:12] + m_sha[:8]

    old = {}
    if os.path.exists(VERSION):
        try:
            old = json.load(open(VERSION, "r", encoding="utf-8"))
        except Exception:
            old = {}

    if old.get("fingerprint") == fingerprint and old.get("version"):
        ver = old["version"]
        print("内容没变，version.json 保持 %s" % ver)
    else:
        ver = time.strftime("%Y.%m.%d-%H%M")
        print("内容有变，新版本号 %s" % ver)

    meta = {
        "version": ver,
        "updated": time.strftime("%Y-%m-%d %H:%M:%S"),
        "count": count,
        "station": "index.html",
        "station_sha1": s_sha,
        "sites": "data/sites.json",
        "sites_sha1": d_sha,
        "fingerprint": fingerprint,
        "community": "tools/manifest.json",
        "community_version": m_sha[:12],
        "community_sha1": m_sha,
    }
    with open(VERSION, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    print("已写入 version.json：%s（%d 条站点）" % (ver, count))


if __name__ == "__main__":
    main()
