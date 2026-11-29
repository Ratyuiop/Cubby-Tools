#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
把 tools/03-search.html 里的 SITES 数组抽出来，生成 data/sites.json。
以后要加网站，可以：
  A) 直接编辑 data/sites.json（推荐，改完跑一次 build_release.py）
  B) 改 tools/03-search.html 里的 SITES，再跑本脚本
"""

import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "tools", "03-search.html")
OUT = os.path.join(ROOT, "data", "sites.json")


def main():
    with open(SRC, "r", encoding="utf-8") as f:
        s = f.read()
    i = s.index("const SITES=") + len("const SITES=")
    j = s.index("]];", i) + 2
    data = json.loads(s[i:j])

    # 统一成 11 个字段，缺的补空
    clean = []
    seen = set()
    for x in data:
        if not isinstance(x, list) or len(x) < 8:
            continue
        name = x[0]
        key = (name, x[1] if len(x) > 1 else "")
        if key in seen:
            continue
        seen.add(key)
        row = [x[k] if k < len(x) else "" for k in range(0, 8)]
        row += [x[8] if len(x) > 8 else 0, x[9] if len(x) > 9 else 0, x[10] if len(x) > 10 else ""]
        row[6] = row[6] or "其他软件"
        clean.append(row)

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(clean, f, ensure_ascii=False, separators=(",", ":"))

    print("data/sites.json 已生成：%d 条，%.0f KB" % (len(clean), os.path.getsize(OUT) / 1024))


if __name__ == "__main__":
    main()
