#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
把 tools/ 里的 10 个工具重新塞回主站 index.html（主站是“内嵌”结构，改了工具页不重建主站，
网页版打开的还是旧工具）。

用法：
    python scripts/build_station.py      # 重建 index.html + desktop/pages/station.html
    python scripts/build_release.py      # 再生成版本号
"""

import json
import os
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INDEX = os.path.join(ROOT, "index.html")
DESKTOP_STATION = os.path.join(ROOT, "desktop", "pages", "station.html")

FILES = {
    "b1": ("01-domain.html", "01 全球域名后缀", "🌐"),
    "b2": ("02-calc.html", "02 计算器与单位换算", "🧮"),
    "b3": ("03-search.html", "03 网站搜索", "🔎"),
    "b4": ("04-convert.html", "04 格式转换器", "🔄"),
    "b5": ("05-image.html", "05 图片小工具", "🖼️"),
    "b6": ("06-qr.html", "06 二维码工坊", "🔗"),
    "b7": ("07-text.html", "07 文本处理盒", "📝"),
    "b8": ("08-color.html", "08 颜色实验室", "🎨"),
    "b9": ("09-random.html", "09 随机抽签器", "🎲"),
    "b10": ("10-time.html", "10 时间工具箱", "⏰"),
    "b11": ("11-weather.html", "11 天气 · 中国气象局实况", "🌤️"),
}


def read(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def main():
    s = read(INDEX)
    a = s.index("const BUILTIN = ") + len("const BUILTIN = ")
    b = s.index(";\n</script>", a)
    old = {it.get("id"): it for it in json.loads(s[a:b])}

    items = []
    for tid, (fname, name, emoji) in FILES.items():
        path = os.path.join(ROOT, "tools", fname)
        if not os.path.exists(path):
            print("跳过（缺文件）：", fname)
            continue
        it = old.get(tid) or {"id": tid, "builtin": True}
        it.pop("html", None)
        it["file"] = "tools/" + fname
        it["name"] = name
        it["emoji"] = emoji
        it["builtin"] = True
        items.append(it)
        print("已登记：%s -> %s（%.0f KB）" % (name, it["file"], os.path.getsize(path) / 1024))

    raw = json.dumps(items, ensure_ascii=False)
    raw = raw.replace("</script", "<\\/script").replace("</SCRIPT", "<\\/SCRIPT")
    new = s[:a] + raw + s[b:]

    with open(INDEX, "w", encoding="utf-8") as f:
        f.write(new)
    print("已写入 index.html：%.2f MB" % (len(new) / 1048576))

    if os.path.isdir(os.path.dirname(DESKTOP_STATION)):
        with open(DESKTOP_STATION, "w", encoding="utf-8") as f:
            f.write(new)
        print("已同步 desktop/pages/station.html")

        # 桌面版按需加载 tools/ 和 data/，随安装包一起带上
        dst_tools = os.path.join(ROOT, "desktop", "pages", "tools")
        if os.path.isdir(dst_tools):
            shutil.rmtree(dst_tools)
        shutil.copytree(os.path.join(ROOT, "tools"), dst_tools)
        dst_data = os.path.join(ROOT, "desktop", "pages", "data")
        if os.path.isdir(os.path.join(ROOT, "data")):
            if os.path.isdir(dst_data):
                shutil.rmtree(dst_data)
            shutil.copytree(os.path.join(ROOT, "data"), dst_data)
        print("已同步 desktop/pages/tools 与 data")


if __name__ == "__main__":
    main()
