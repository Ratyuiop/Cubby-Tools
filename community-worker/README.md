# 社区上传网关（Cloudflare Worker）

让访客在工具站主页把 HTML 拖进来，就直接提交到 GitHub 仓库——访客不需要 GitHub 账号，网页里也不会出现 Token。

## 为什么必须有一个网关

网页是公开的，任何人都能看到源码。如果把 GitHub Token 写在网页里，等于把仓库的写权限送给所有人。所以写操作放在 Worker 里，Token 只存在 Cloudflare 的 Secret 中。

## 一次性部署（约 5 分钟）

### 1. 建 GitHub Token

GitHub → Settings → Developer settings → **Fine-grained tokens** → Generate new token：

- Repository access：只选 `Cubby-Tools` 这一个仓库；
- Permissions：**Contents → Read and write**，其它都不要给。

复制生成的 Token（只显示一次）。

### 2. 建 Worker

Cloudflare 控制台 → Workers & Pages → Create → Worker，名字比如 `cubby-community`。

把 `worker.js` 的内容整个粘进去，然后：

- Settings → Variables：
  - `GITHUB_REPO` = `你的用户名/Cubby-Tools`
  - `ALLOW_ORIGIN` = `https://你的用户名.github.io`（测试阶段可以先填 `*`）
  - `AUTO_APPROVE` = `1`（直接发布，默认）；想先审核再改成 `0`
- Settings → Secrets → 添加 `GITHUB_TOKEN`，值就是第 1 步的 Token。

点 Deploy，记下地址，类似：

```
https://cubby-community.你的子域.workers.dev
```

也可以用命令行：

```bash
cd community-worker
npx wrangler login
npx wrangler secret put GITHUB_TOKEN
npx wrangler deploy
```

### 3. 把地址写进主站

```bash
python scripts/set_community_url.py https://cubby-community.你的子域.workers.dev
python scripts/build_release.py
```

重新上传 `index.html`、`desktop/pages/station.html` 到仓库。

## 访客看到什么

- 拖 HTML 到主站：先加到本地，然后自动 POST 到 Worker；
- `AUTO_APPROVE=0`：提示「已提交社区，站长审核后自动同步」；
- `AUTO_APPROVE=1`：提示「已上传社区，大家下次启动自动同步」；
- 断网/网关挂了：本地照常可用，只提示上传失败。

## 审核

默认 `AUTO_APPROVE=1`：拖进来直接写进清单，所有人下一次检查就同步。改成 `0` 才会进待审区。

审核有两种方式：

1. GitHub → Actions → **Approve Community Tools** → Run workflow（推荐，手机也能点）；
2. 本地：`GITHUB_TOKEN=... GITHUB_REPO=... python scripts/approve_community.py`。

通过后清单更新，网页刷新、桌面版下次启动自动同步。

## AUTO_APPROVE=1 的风险

现在默认就是 1：**任何人拖进来的 HTML 会立刻在所有人电脑上运行**，包括桌面版。这等于让陌生人往你用户电脑上装脚本，可能偷改本地工具数据、弹窗、外链。

至少在公开前做到：

- 只在小范围朋友群使用；
- 保留 Worker 的每日 20 次/IP 限制（绑定 KV）；
- 定期看 `tools/community/` 里多了什么。

## 限制

- 单个 HTML 默认 300KB，可改 `MAX_BYTES`；
- 每个 IP 每天最多 20 次（需绑定 KV 命名空间 `RATE`）；
- Worker 免费额度足够一个小工具站用。
