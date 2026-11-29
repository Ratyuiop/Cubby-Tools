#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
审核通过社区待审工具：把 tools/community/pending/ 里的文件移到 tools/community/，
并写进 tools/manifest.json。网页和桌面版下一次检查就会自动同步。

需要环境变量：
    GITHUB_TOKEN   有 Contents: Read/Write 权限的 Fine-grained PAT
    GITHUB_REPO    例如 Ratyuiop/Cubby-Tools

用法：
    python scripts/approve_community.py          # 审核全部
    python scripts/approve_community.py --list   # 只看待审列表
"""
import base64, hashlib, json, os, sys, time, urllib.request, urllib.error

API = "https://api.github.com"
REPO = os.environ.get("GITHUB_REPO", "Ratyuiop/Cubby-Tools")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
BRANCH = os.environ.get("GITHUB_BRANCH", "main")
PENDING = "tools/community/pending"
COMMUNITY = "tools/community"
MANIFEST = "tools/manifest.json"


def gh(path, method="GET", body=None):
    if not TOKEN:
        raise SystemExit("请先设置 GITHUB_TOKEN")
    req = urllib.request.Request(API + "/repos/" + REPO + "/contents/" + path,
        data=json.dumps(body).encode() if body is not None else None,
        method=method,
        headers={
            "Authorization": "Bearer " + TOKEN,
            "Accept": "application/vnd.github+json",
            "User-Agent": "CubbyTools-Approver",
            "Content-Type": "application/json",
        })
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            raw = r.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        msg = e.read().decode("utf-8", "ignore")
        raise SystemExit("GitHub API 出错 %s：%s" % (e.code, msg[:300]))


def get_file(path):
    d = gh(path + "?ref=" + BRANCH)
    content = base64.b64decode(d["content"].replace("\n", "")) if d.get("content") else b""
    return content, d.get("sha")


def put_file(path, data, sha, message):
    body = {"message": message, "content": base64.b64encode(data).decode(), "branch": BRANCH}
    if sha:
        body["sha"] = sha
    return gh(path, "PUT", body)


def delete_file(path, sha, message):
    return gh(path, "DELETE", {"message": message, "sha": sha, "branch": BRANCH})


def main():
    listing = gh(PENDING + "?ref=" + BRANCH)
    items = [x for x in listing if x.get("name", "").endswith(".html")]
    if "--list" in sys.argv:
        for x in items:
            print(x["name"])
        print("共 %d 个待审" % len(items))
        return
    if not items:
        print("没有待审工具")
        return

    manifest_raw, man_sha = get_file(MANIFEST)
    man = json.loads(manifest_raw.decode("utf-8"))
    man.setdefault("tools", [])
    added = 0

    for item in items:
        fname = item["name"]
        slug = fname[:-5]
        html, html_sha = get_file(PENDING + "/" + fname)
        meta = {"name": slug, "emoji": "🧩"}
        try:
            meta_raw, meta_sha = get_file(PENDING + "/" + slug + ".json")
            meta.update(json.loads(meta_raw.decode("utf-8")))
        except SystemExit:
            meta_sha = None
        name = str(meta.get("name") or slug)[:40]
        emoji = str(meta.get("emoji") or "🧩")[:4]
        sha1 = hashlib.sha1(html).hexdigest()
        dest = COMMUNITY + "/" + fname
        put_file(dest, html, None, "approve community tool: " + name)
        if not any(t.get("id") == slug for t in man["tools"]):
            man["tools"].append({"id": slug, "name": name, "emoji": emoji,
                                 "file": dest, "sha1": sha1})
        delete_file(PENDING + "/" + fname, html_sha, "remove pending: " + name)
        if meta_sha:
            try:
                delete_file(PENDING + "/" + slug + ".json", meta_sha, "remove pending meta: " + name)
            except SystemExit:
                pass
        added += 1
        print("已通过：%s" % name)

    if added:
        man["version"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        put_file(MANIFEST, json.dumps(man, ensure_ascii=False, indent=2).encode("utf-8"),
                 man_sha, "社区工具审核通过 %d 个" % added)
        print("清单已更新，共 %d 个社区工具" % len(man["tools"]))
    print("完成。网页刷新、桌面版下次启动即可看到。")


if __name__ == "__main__":
    main()
