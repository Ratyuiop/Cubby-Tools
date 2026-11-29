# Cubby Tools

一个工具集：主站格子板 + 10 个内置工具（全球域名后缀、计算器与单位换算、网站搜索、格式转换器、图片小工具、二维码工坊、文本处理盒、颜色实验室、随机抽签器、时间工具箱）。
同一套东西有两个入口：

- **网页版**：GitHub Pages 直接打开，手机电脑都能用。
- **桌面版**：Python + 内嵌 Chromium 内核，装成软件用；网站名录会自动跟着仓库更新。

## 目录

```
.
├─ index.html             主站（10 个工具都内嵌在里面）
├─ download.html          电脑版下载页（32 位 / 64 位）
├─ community-worker/      访客拖入自动上传的 Cloudflare Worker
├─ tools/                 10 个工具的独立页面（单独分享/调试用）
│  ├─ 01-domain.html
│  ├─ 02-calc.html
│  ├─ 03-search.html      网站搜索（SITES 是内置名录）
│  ├─ 04-convert.html
│  ├─ 05-image.html
│  ├─ 06-qr.html … 10-time.html
│  ├─ manifest.json       社区共享工具清单
│  └─ community/          社区工具 HTML（别人提交的放这里）
├─ data/
│  └─ sites.json          网站搜索的“外部名录”，2400+ 条，更新只改它
├─ scripts/
│  ├─ build_sites.py      从 03-search.html 抽 SITES → data/sites.json
│  ├─ build_station.py    把 tools/ 重新内嵌回 index.html（改了工具页才用）
│  └─ build_release.py    生成 version.json（客户端靠它判断更新）
├─ version.json           版本信息 + 文件 sha1
└─ desktop/               桌面版（Python）
   ├─ main.py             主程序（主站窗口 + 工具窗口 + 自动更新）
   ├─ pages/station.html  桌面版自带的主站（离线兜底）
   ├─ 启动.bat / 打包exe.bat
   └─ 使用说明.md
```

## 一、传到 GitHub，开 Pages

1. 注册 GitHub，右上角 **New repository**，名字比如 `cubby-tools`，选 **Public**（免费账号的 Pages 要公开仓库）。
2. 把本目录里的东西全部上传（网页端 “Add file → Upload files” 可以直接拖整个文件夹；或者用 git）。
3. 仓库 **Settings → Pages**：Source 选 `Deploy from a branch`，Branch 选 `main`，目录选 `/ (root)`，保存。
4. 等 1～2 分钟，访问：`https://你的用户名.github.io/cubby-tools/`

主站就是 `index.html`；单独的工具页地址是 `https://你的用户名.github.io/cubby-tools/tools/03-search.html`。

> 页面里读 `data/sites.json` 用的是相对路径，所以放在仓库根目录、`tools/` 子目录都能正确找到，不用改代码。

## 二、以后加网站，怎么让所有人都更新

核心思路：**名录和页面分开**。名录在 `data/sites.json`，客户端每次打开都会去拉最新的；页面代码没变就不用重下 4MB。

### 加网站（最常见）

1. 编辑 `data/sites.json`，往数组里加一条：

```json
["新网站名", "example.com", "所属公司", "创始人", 2020, "中国", "分类", "一句话介绍", 0, 0, ""]
```

字段依次是：名称、域名、公司、创始人、年份、国家、分类、简介、境外标记(0/1/2)、牛逼标记(0/1)、额外标签。

2. 生成新版本：

```bash
python scripts/build_release.py
```

3. 提交：

```bash
git add data/sites.json version.json
git commit -m "add sites"
git push
```

推送后 Pages 自动更新；**网页版下次刷新、桌面版下次打开**就会拉到新名录。

### 改了工具页面（比如修 03 的样式）

1. 改 `tools/03-search.html`。
2. `python scripts/build_station.py` 重建主站（会同时更新 `index.html` 和 `desktop/pages/station.html`）。
3. `python scripts/build_release.py` 再生成版本号。
4. push。

**不加网站、只改界面时不用动 `data/sites.json`。**

桌面版发现主站文件变了，会在后台下载新的 `index.html` 存到本地，**下次启动生效**（约 4MB，只在代码变更时发生）。

> 每一步的详细操作、验证方法、常见错误，见同目录的 **`更新手册.md`**。
> 上架、下载按钮直链、电脑版打包，见 **`上架与打包.md`**。

## 三、桌面版怎么配自动更新

打开 `desktop/main.py`，把顶部的常量改成你的 Pages 地址：

```python
UPDATE_BASE = "https://你的用户名.github.io/cubby-tools"
```

留空就是纯离线版，只用包里自带的 2406 条。改完再打包：

```bash
cd desktop
启动.bat          # 直接跑
打包exe.bat       # 打包成 exe
```

桌面版逻辑：

- 启动先显示自带的主站（离线也能用）；
- 后台请求 `version.json`，比对本地记录的版本号；
- 名录变了 → 下载 `data/sites.json`（约 350KB）到本地，当前页面立刻热刷新；
- 主站文件变了 → 下载 `index.html` 到本地，下次启动用新的；
- 社区清单变了 → 下载 `tools/manifest.json` 和其中的 HTML，校验 sha1 后加进工具栏；
- 全程不弹浏览器、不打断使用，失败就静默用旧数据。

本地缓存位置：`%APPDATA%\CubbyTools`（`sites.json`、`station.html`、`config.json`）。

## 四、电脑版下载按钮

主站右上角「⬇ 电脑版」会打开 **`download.html`**，里面分 32 位 / 64 位两个安装包：

```
https://github.com/你的用户名/你的仓库/releases/latest/download/CubbyTools-Setup-x64.exe
https://github.com/你的用户名/你的仓库/releases/latest/download/CubbyTools-Setup-x86.exe
```

页面会自动识别系统并推荐对应版本。点下载，双击就装，不需要管理员。装完桌面和开始菜单会有「Cubby Tools」，
数据在 `%APPDATA%\CubbyTools`，卸载在「设置 → 应用」里。

跑一次 `python scripts/set_links.py 你的用户名 你的仓库名` 会自动把按钮直链和桌面版的 `UPDATE_BASE` 都换好。
Release 里的安装包文件名必须是 `CubbyTools-Setup-x64.exe` / `CubbyTools-Setup-x86.exe`（Actions 已按双架构产出）。

## 五、社区共享工具（别人加的 HTML 自动同步）

1. 把 HTML 放进 `tools/community/`；
2. 在 `tools/manifest.json` 里登记 `id / name / emoji / file / sha1`；
3. 提交后，网页版刷新自动多出卡片，桌面版下次启动自动下载到本地并加进工具栏。

详细步骤和注意事项看 **`社区工具说明.md`**。

如果不想让访客碰 GitHub：部署一次 `community-worker/`（Cloudflare Worker），把地址写进主站，
访客拖 HTML 就会自动提交进仓库；默认自动发布，所有人桌面版下次启动自动同步（想审核就把 `AUTO_APPROVE` 设回 `0`）。

注意：访客直接拖进主站的 HTML 只存在他自己的浏览器里，不会自动传给别人；
要让所有人都同步，必须走上面这个清单。

## 六、常见问题

**Pages 打开是 404**：确认 Settings → Pages 的分支是 `main`、目录是 `/ (root)`，并且仓库里 `index.html` 在根目录。

**网页版名录没更新**：Pages 有 CDN 缓存，等一两分钟；代码里已经加了 `?v=时间戳`，正常刷新就能拿到新文件。

**桌面版没更新**：检查 `UPDATE_BASE` 是否填对（末尾不要带 `/`）、仓库是否公开、`version.json` 是否能直接访问。

**想回滚**：`version.json` 里是内容哈希，把旧文件恢复后跑一次 `build_release.py`，版本号会重新生成，客户端会跟着回退。

**32 位安装包怎么来的**：用 Python 3.8 32 位 + PyQt5/QtWebEngine 的 win32 轮子 + NSIS 打出来的，和 64 位是同一份代码。Actions 会同时产两个架构。

**仓库太大**：主要体积是 `index.html`（约 3.7MB，内嵌 10 个工具）和 `desktop/pages/station.html`（同一份）。想瘦身可以让桌面版首次启动直接下 `index.html`，但那样就失去离线能力，按需取舍。
