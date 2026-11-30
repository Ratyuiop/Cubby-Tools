#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Cubby Tools 桌面版（工具软件，不是浏览器）
================================================
界面只有工具本身：主站格子板 + 每个工具一个独立窗口。
内嵌 Chromium 只当“渲染内核”用，没有地址栏 / 标签栏 / 书签 / 历史这些浏览器东西。

解决的老问题：
• 主站点工具原来靠 window.open + document.write，在浏览器里会被拦成白屏；
  这里由内核接管，直接开成独立工具窗口，满屏显示。
• 工具页不出现任何设置入口，设置只在主站右上角 ⚙。
"""

import os
import re
import sys
import json
import time
import glob
import base64
import shutil
import tempfile
import subprocess
import posixpath
import threading
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

from PyQt5.QtCore import Qt, QUrl, QFile, QIODevice, QObject, QTimer, QStandardPaths, QLockFile, pyqtSlot, pyqtSignal
from PyQt5.QtGui import QIcon, QKeySequence
from PyQt5.QtWidgets import (QApplication, QMainWindow, QShortcut, QStackedWidget, QWidget,
                             QVBoxLayout, QHBoxLayout, QFrame, QLabel, QPushButton, QSystemTrayIcon)
from PyQt5.QtWebEngineWidgets import (
    QWebEngineView, QWebEnginePage, QWebEngineProfile, QWebEngineSettings, QWebEngineScript,
    QWebEngineDownloadItem
)
from PyQt5.QtWebChannel import QWebChannel

# 发布到 GitHub Pages 后，把下面填成你的站点地址，例如：
# UPDATE_BASE = "https://你的用户名.github.io/cubby-tools"
# 留空 = 不联网更新，只用本地内置数据。
UPDATE_BASE = "https://ratyuiop.github.io/Cubby-Tools"
UPDATE_BASE_FALLBACK = "https://raw.githubusercontent.com/Ratyuiop/Cubby-Tools/main"

APP_DIR = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
PAGES_DIR = os.path.join(APP_DIR, "pages")
ICON_PNG = os.path.join(APP_DIR, "assets", "icon.png")


def make_data_dir():
    if sys.platform.startswith("win"):
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
        d = os.path.join(base, "CubbyTools")
    elif sys.platform == "darwin":
        d = os.path.join(os.path.expanduser("~/Library/Application Support"), "CubbyTools")
    else:
        d = os.path.join(os.path.expanduser("~"), ".cubbytools")
    os.makedirs(d, exist_ok=True)
    return d


DATA_DIR = make_data_dir()
USER_DIR = os.path.join(DATA_DIR, "user")
os.makedirs(USER_DIR, exist_ok=True)
CONFIG_FILE = os.path.join(DATA_DIR, "config.json")
COMMUNITY_DIR = os.path.join(USER_DIR, "community")
os.makedirs(COMMUNITY_DIR, exist_ok=True)
COMMUNITY_FILE = os.path.join(USER_DIR, "community.json")


def load_cfg():
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_cfg(cfg):
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def read_text(path):
    for enc in ("utf-8", "utf-8-sig", "gb18030"):
        try:
            with open(path, "r", encoding=enc) as f:
                return f.read()
        except UnicodeDecodeError:
            continue
        except Exception:
            return ""
    try:
        with open(path, "rb") as f:
            return f.read().decode("utf-8", "ignore")
    except Exception:
        return ""


# ---------------------------------------------------------------- 本地页面服务
# 主站加的工具存在浏览器的 IndexedDB 里，而 IndexedDB 按“域名:端口”区分，
# 所以端口必须固定，否则下次启动工具会“消失”。

class LocalHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=PAGES_DIR, **kwargs)

    def translate_path(self, path):
        p = path.split("?", 1)[0].split("#", 1)[0]
        if p.startswith("/data/"):
            rel = posixpath.normpath(p[len("/data/"):]).lstrip("/")
            if rel.startswith(".."):
                rel = ""
            return os.path.join(USER_DIR, *[x for x in rel.split("/") if x])
        return super().translate_path(path)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, *args):
        pass


def start_local_server(cfg=None):
    """端口必须尽量固定：IndexedDB 按“域名:端口”隔离，换端口会让用户工具消失。
    优先复用上次成功保存的端口，再试固定段，最后才交给系统随机分配。"""
    preferred = 0
    if isinstance(cfg, dict):
        try:
            preferred = int(cfg.get("port") or 0)
        except Exception:
            preferred = 0
    candidates = []
    if 1024 < preferred < 65536:
        candidates.append(preferred)
    for p in (46321, 46322, 46323, 46324, 46325):
        if p not in candidates:
            candidates.append(p)

    srv = None
    chosen = 0
    for p in candidates:
        try:
            srv = ThreadingHTTPServer(("127.0.0.1", p), LocalHandler)
            chosen = p
            break
        except OSError:
            continue
    if srv is None:
        srv = ThreadingHTTPServer(("127.0.0.1", 0), LocalHandler)
        chosen = srv.server_address[1]
    if isinstance(cfg, dict) and chosen and cfg.get("port") != chosen:
        cfg["port"] = chosen
        save_cfg(cfg)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, chosen


# ---------------------------------------------------------------- JS 桥
# 只做一件事：把页面的 window.open 接管掉，交给 Python 开工具窗口。

BRIDGE_JS = r"""
(function(){
  /* QtWebEngine 5.15 没有 URL.createObjectURL，这里用假 blob 地址 + data URL 兜底，
     让图片预览、单张下载、全部下载、二维码 PNG、PDF/音频导出都能正常走下载。 */
  try {
    var __blobMap = {}, __blobSeq = 0;
    var __nativeCreate = (typeof URL.createObjectURL === 'function') ? URL.createObjectURL.bind(URL) : null;
    var __fake = 'blob:cubby/';
    function __toData(blob, cb){
      try {
        var fr = new FileReader();
        fr.onload = function(){ cb(String(fr.result || '')); };
        fr.onerror = function(){ cb(''); };
        fr.readAsDataURL(blob);
      } catch(e) { cb(''); }
    }
    function __saveFake(url, name){
      var b = __blobMap[url];
      if (!b) return;
      __toData(b, function(data){
        if (!data) return;
        var a = document.createElement('a');
        a.href = data; a.download = name || 'download';
        document.body.appendChild(a); a.click(); a.remove();
      });
    }
    try {
      Object.defineProperty(URL, 'createObjectURL', {configurable:true, writable:true, value:function(obj){
        if (obj && typeof Blob !== 'undefined' && obj instanceof Blob){
          var u = __fake + (++__blobSeq);
          __blobMap[u] = obj;
          return u;
        }
        return __nativeCreate ? __nativeCreate(obj) : '';
      }});
      Object.defineProperty(URL, 'revokeObjectURL', {configurable:true, writable:true, value:function(u){ delete __blobMap[u]; }});
    } catch(e) {}

    try {
      var __nativeClick = HTMLAnchorElement.prototype.click;
      HTMLAnchorElement.prototype.click = function(){
        var h = this.getAttribute('href') || '';
        if (this.hasAttribute('download') && h.indexOf(__fake) === 0){ __saveFake(h, this.getAttribute('download')); return; }
        return __nativeClick.apply(this, arguments);
      };
      document.addEventListener('click', function(e){
        var a = e.target && e.target.closest ? e.target.closest('a[download]') : null;
        if (!a) return;
        var h = a.getAttribute('href') || '';
        if (h.indexOf(__fake) === 0){ e.preventDefault(); e.stopPropagation(); __saveFake(h, a.getAttribute('download')); }
      }, true);
    } catch(e) {}

    try {
      var __d = Object.getOwnPropertyDescriptor(HTMLImageElement.prototype, 'src');
      if (__d && __d.set){
        Object.defineProperty(HTMLImageElement.prototype, 'src', {
          configurable: true, get: __d.get,
          set: function(v){
            var self = this;
            if (typeof v === 'string' && v.indexOf(__fake) === 0){
              var b = __blobMap[v];
              if (b){ __toData(b, function(data){ if (data) __d.set.call(self, data); }); return; }
            }
            __d.set.call(this, v);
          }
        });
      }
    } catch(e) {}

    try {
      var __ih = Object.getOwnPropertyDescriptor(Element.prototype, 'innerHTML');
      if (__ih && __ih.set){
        Object.defineProperty(Element.prototype, 'innerHTML', {configurable:true, get:__ih.get, set:function(v){
          __ih.set.call(this, v);
          var self = this;
          setTimeout(function(){
            try {
              var ims = self.querySelectorAll ? self.querySelectorAll('img[src^="blob:cubby/"]') : [];
              for (var i=0;i<ims.length;i++){
                var h = ims[i].getAttribute('src') || '', b = __blobMap[h];
                if (b) (function(el, blob){ __toData(blob, function(data){ if (data) el.setAttribute('src', data); }); })(ims[i], b);
              }
            } catch(e) {}
          }, 0);
        }});
      }
    } catch(e) {}

    function __watchImages(){
      try {
        new MutationObserver(function(ms){
          ms.forEach(function(m){
            var el = m.target;
            if (el && el.tagName === 'IMG'){
              var h = el.getAttribute('src') || '';
              if (h.indexOf(__fake) === 0){
                var b = __blobMap[h];
                if (b) __toData(b, function(data){ if (data) el.setAttribute('src', data); });
              }
            }
          });
        }).observe(document.documentElement, {subtree:true, attributes:true, attributeFilter:['src']});
      } catch(e) {}
    }
    if (document.documentElement) __watchImages();
    else document.addEventListener('DOMContentLoaded', __watchImages);
  } catch(e) {}

  try {
    if (!window.__cubbyBridge) {
      window.__cubbyBridge = 1;
      var initChannel = function(){
        try {
          new QWebChannel(qt.webChannelTransport, function(ch){ window.cubby = ch.objects.cubby; });
        } catch(e) {}
      };
      if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', initChannel);
      else initChannel();
    }
  } catch(e) {}

  var LOCAL = (location.hostname === '127.0.0.1' || location.hostname === 'localhost');
  var nativeOpen = window.open ? window.open.bind(window) : null;

  function makeSink(){
    var buf = [], sent = false, docTitle = '';
    var doc = {
      open: function(){}, close: function(){},
      write: function(){ for (var i=0;i<arguments.length;i++) buf.push(String(arguments[i])); },
      writeln: function(){ for (var i=0;i<arguments.length;i++) buf.push(String(arguments[i]) + '\n'); }
    };
    Object.defineProperty(doc, 'title', {
      get: function(){ return docTitle; },
      set: function(v){ docTitle = String(v || ''); }
    });
    var sink = {
      document: doc, closed: false,
      focus: function(){}, blur: function(){}, postMessage: function(){},
      location: { href: 'about:blank', assign: function(){}, replace: function(){}, toString: function(){ return 'about:blank'; } },
      close: function(){ setTimeout(flush, 40); sink.closed = true; }
    };
    function flush(){
      if (sent) return;
      sent = true;
      var html = buf.join('');
      if (!html) return;
      try { if (window.cubby) window.cubby.openHtml(html, docTitle); } catch(e) {}
    }
    setTimeout(function(){ if (buf.length) flush(); }, 500);
    return sink;
  }

  window.open = function(url, name, features){
    if (LOCAL) {
      if (!url || url === 'about:blank') return makeSink();
      if (/^(https?|ftp):\/\//i.test(url || '')) {
        try { if (window.cubby) { window.cubby.openUrl(String(url)); return null; } } catch(e) {}
      }
    }
    return nativeOpen ? nativeOpen(url, name, features) : null;
  };
})();
""".strip()


def build_bridge_source():
    js = ""
    f = QFile(":/qtwebchannel/qwebchannel.js")
    if f.exists() and f.open(QIODevice.ReadOnly):
        js = bytes(f.readAll()).decode("utf-8", "ignore")
        f.close()
    return js + "\n;\n" + BRIDGE_JS + "\n"


def apply_page_settings(page):
    s = page.settings()
    for name, val in (
        ("JavascriptEnabled", True),
        ("JavascriptCanOpenWindows", True),
        ("JavascriptCanAccessClipboard", True),
        ("LocalStorageEnabled", True),
        ("LocalContentCanAccessFileUrls", True),
        ("LocalContentCanAccessRemoteUrls", True),
        ("FullScreenSupportEnabled", True),
        ("ScrollAnimatorEnabled", True),
        ("PluginsEnabled", True),
        ("ErrorPageEnabled", True),
        ("JavascriptCanCloseWindows", True),
    ):
        attr = getattr(QWebEngineSettings, name, None)
        if attr is None:
            continue
        try:
            s.setAttribute(attr, val)
        except Exception:
            pass


# ---------------------------------------------------------------- 内核页面

class Page(QWebEnginePage):
    """所有页面共用：window.open → 新工具窗口；网页全屏 → 窗口全屏。"""

    def __init__(self, profile, parent, app):
        super().__init__(profile, parent)
        self.app = app

    def createWindow(self, wtype):
        # 整个程序只有一个窗口：新窗口请求也塞进同一个工具视图
        st = getattr(self.app, "station", None)
        if st is None:
            return None
        if self is st.page:
            st.enter_tool("正在打开…")
            return st.tool_page
        st.enter_tool("正在打开…")
        tmp = Page(self.profile(), st.tool_view, self.app)
        tmp.urlChanged.connect(lambda u: st.open_tool_url(u.toString(), ""))
        st._tmp_pages.append(tmp)
        return tmp

    def javaScriptConsoleMessage(self, level, message, line, source):
        pass

    def certificateError(self, err):
        # 只放行本机页面；公网证书错误必须拦下，不能无条件忽略。
        try:
            host = err.url().host().lower()
        except Exception:
            host = ""
        return host in ("127.0.0.1", "localhost")


# ---------------------------------------------------------------- 工具窗口

class ToolWindow(QMainWindow):
    """一个工具一个窗口，没有工具栏、没有地址栏，只有内容。"""

    def __init__(self, app, url=None, title="工具"):
        super().__init__()
        self.app = app
        self.key = ""
        self.setAttribute(Qt.WA_DeleteOnClose, True)
        if os.path.exists(ICON_PNG):
            self.setWindowIcon(QIcon(ICON_PNG))

        self.view = QWebEngineView(self)
        self.page = Page(app.profile, self.view, app)
        self.view.setPage(self.page)
        apply_page_settings(self.page)
        ch = QWebChannel(self.page)
        ch.registerObject("cubby", app.host)
        self.page.setWebChannel(ch)
        self.channel = ch
        self.page.fullScreenRequested.connect(self.on_fullscreen)

        self.setCentralWidget(self.view)
        self.named = bool(title)
        self.setWindowTitle(title or "工具")
        self.view.titleChanged.connect(self.on_page_title)
        if url:
            self.view.setUrl(QUrl(url))
        self.resize(1200, 800)

        QShortcut(QKeySequence("Esc"), self, activated=self.on_esc)
        QShortcut(QKeySequence("F11"), self, activated=self.toggle_full)

    def on_page_title(self, t):
        if not self.named and t:
            self.setWindowTitle(t)

    def on_esc(self):
        if self.isFullScreen():
            self.showMaximized()
        else:
            self.close()

    def toggle_full(self):
        if self.isFullScreen():
            self.showMaximized()
        else:
            self.showFullScreen()

    def on_fullscreen(self, req):
        req.accept()
        if req.toggleOn():
            self.showFullScreen()
        else:
            self.showMaximized()


class Downloader(QObject):
    """接管网页里的下载请求：默认存到 Windows 的“下载”文件夹。"""

    def __init__(self, app, profile):
        super().__init__(app)
        self.app = app
        self.downloads = []
        profile.downloadRequested.connect(self.on_request)

    def downloads_dir(self):
        folder = QStandardPaths.writableLocation(QStandardPaths.DownloadLocation)
        if not folder:
            folder = os.path.join(os.path.expanduser("~"), "Downloads")
        try:
            os.makedirs(folder, exist_ok=True)
        except Exception:
            pass
        return folder

    def unique_path(self, folder, name):
        name = re.sub(r'[\\/:*?"<>|\r\n]+', "_", name or "").strip(" .") or "download"
        base, ext = os.path.splitext(name)
        target = os.path.join(folder, name)
        i = 1
        while os.path.exists(target):
            target = os.path.join(folder, "%s (%d)%s" % (base, i, ext))
            i += 1
        return target

    def on_request(self, item):
        try:
            folder = self.downloads_dir()
            name = item.suggestedFileName() or item.url().fileName() or "download"
            target = self.unique_path(folder, name)
            item.setPath(target)
            item.accept()
            self.downloads.append(item)
            try:
                self.app.station.begin_download(name)
                item.downloadProgress.connect(lambda r, t: self.app.station.download_progress(name, r, t))
            except Exception:
                pass
            item.finished.connect(lambda: self.on_finished(item, target))
        except Exception:
            try:
                item.cancel()
            except Exception:
                pass

    def on_finished(self, item, path):
        try:
            ok = item.state() == QWebEngineDownloadItem.DownloadCompleted
        except Exception:
            ok = os.path.exists(path)
        try:
            if self.app.station:
                if ok:
                    self.app.station.notify_download(path)
                else:
                    self.app.station.download_failed(os.path.basename(path))
        except Exception:
            pass
        try:
            tray = getattr(self.app, "tray", None)
            if tray:
                tray.showMessage("下载完成", os.path.basename(path) + "\n已保存到下载文件夹", QSystemTrayIcon.Information, 4000)
        except Exception:
            pass


class StationWindow(QMainWindow):
    """主站窗口：整个程序只有这一个窗口，点工具就切换到工具视图。"""

    def __init__(self, app):
        super().__init__()
        self.app = app
        self.setAcceptDrops(True)
        if os.path.exists(ICON_PNG):
            self.setWindowIcon(QIcon(ICON_PNG))

        # 主站视图
        self.view = QWebEngineView(self)
        self.page = Page(app.profile, self.view, app)
        self.view.setPage(self.page)
        apply_page_settings(self.page)
        ch = QWebChannel(self.page)
        ch.registerObject("cubby", app.host)
        self.page.setWebChannel(ch)
        self.channel = ch
        self.page.fullScreenRequested.connect(lambda r: r.accept())

        # 工具视图（同一个窗口里的第二页）
        self.tool_view = QWebEngineView(self)
        self.tool_page = Page(app.profile, self.tool_view, app)
        self.tool_view.setPage(self.tool_page)
        apply_page_settings(self.tool_page)
        tch = QWebChannel(self.tool_page)
        tch.registerObject("cubby", app.host)
        self.tool_page.setWebChannel(tch)
        self.tool_channel = tch
        self.tool_page.fullScreenRequested.connect(self.on_fullscreen)
        self.tool_view.titleChanged.connect(self.on_tool_title)
        self._tmp_pages = []

        # 顶部返回条：只在看工具时出现
        self.toolbar = QFrame()
        self.toolbar.setObjectName("toolbar")
        self.toolbar.setFixedHeight(46)
        self.toolbar.setStyleSheet(
            "QFrame#toolbar{background:#ffffff;border-bottom:1px solid #e6e8ec}"
            "QPushButton{border:0;background:#eef3ff;color:#1a4fd0;font-weight:600;"
            "font-size:13px;padding:7px 14px;border-radius:9px}"
            "QPushButton:hover{background:#dfe9ff}"
            "QLabel#ttl{color:#3a4250;font-size:13px;font-weight:600}"
        )
        bl = QHBoxLayout(self.toolbar)
        bl.setContentsMargins(12, 0, 14, 0)
        bl.setSpacing(12)
        self.back_btn = QPushButton("← 返回工具集")
        self.back_btn.setCursor(Qt.PointingHandCursor)
        self.back_btn.clicked.connect(self.back_to_station)
        self.tool_title = QLabel("")
        self.tool_title.setObjectName("ttl")
        self.dl_label = QLabel("")
        self.dl_label.setStyleSheet("color:#1f9d63;font-size:12px;")
        bl.addWidget(self.back_btn)
        bl.addWidget(self.tool_title)
        bl.addWidget(self.dl_label)
        bl.addStretch(1)
        self.toolbar.hide()

        self.stack = QStackedWidget()
        self.stack.addWidget(self.view)
        self.stack.addWidget(self.tool_view)

        self.dlbar = QFrame()
        self.dlbar.setFixedHeight(30)
        self.dlbar.setStyleSheet("QFrame{background:#eef6ff;border-top:1px solid #d8e6fa}"
                                 "QLabel{color:#1a4fd0;font-size:12px}")
        dlay = QHBoxLayout(self.dlbar)
        dlay.setContentsMargins(14, 0, 14, 0)
        self.dl_text = QLabel("")
        dlay.addWidget(self.dl_text)
        dlay.addStretch(1)
        self.dlbar.hide()

        central = QWidget()
        lay = QVBoxLayout(central)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(self.toolbar)
        lay.addWidget(self.stack, 1)
        lay.addWidget(self.dlbar)
        self.setCentralWidget(central)

        self.setWindowTitle("Cubby Tools · 工具集")
        self.resize(1280, 820)
        self.setMinimumSize(760, 520)
        geo = app.cfg.get("station_geometry")
        if geo:
            try:
                self.restoreGeometry(bytes.fromhex(geo))
            except Exception:
                pass
        self.view.loadFinished.connect(self._loaded)
        self.view.setUrl(QUrl(app.station_url))
        QShortcut(QKeySequence("Esc"), self, activated=self.on_esc)
        QShortcut(QKeySequence("F11"), self, activated=self.toggle_full)

    # ---- 单窗口切换
    def enter_tool(self, title=""):
        if title:
            self.tool_title.setText(title)
        self.toolbar.show()
        self.stack.setCurrentWidget(self.tool_view)

    def open_tool_url(self, url, title=""):
        if not url or url == "about:blank":
            return
        self.enter_tool(title or "工具")
        self.tool_view.setUrl(QUrl(url))

    def open_html(self, html, title=""):
        if not html:
            return
        m = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
        name = (title or "").strip() or (m.group(1).strip() if m else "") or "工具"
        name = re.sub(r"\s+", " ", name)[:60]
        fn = os.path.join(USER_DIR, "tool_%d.html" % int(time.time() * 1000))
        try:
            with open(fn, "w", encoding="utf-8") as f:
                f.write(html)
        except Exception:
            return
        self.open_tool_url(self.app.base + "/data/" + os.path.basename(fn), name)

    def back_to_station(self):
        try:
            self.tool_view.stop()
        except Exception:
            pass
        self.tool_view.setUrl(QUrl("about:blank"))
        self.stack.setCurrentWidget(self.view)
        self.toolbar.hide()
        self.tool_title.setText("")
        self.view.setFocus()

    def on_esc(self):
        if self.isFullScreen():
            self.showMaximized()
        elif self.stack.currentWidget() is self.tool_view:
            self.back_to_station()

    def toggle_full(self):
        if self.isFullScreen():
            self.showMaximized()
        else:
            self.showFullScreen()

    def begin_download(self, name):
        self.dl_text.setText("开始下载：" + name)
        self.dlbar.show()

    def download_progress(self, name, received, total):
        if total > 0:
            pct = int(received * 100 / total)
            self.dl_text.setText("下载中 %d%% · %s" % (pct, name))
        else:
            self.dl_text.setText("下载中 · %s（%d KB）" % (name, received // 1024))
        self.dlbar.show()

    def download_failed(self, name):
        self.dl_text.setText("下载失败：" + name)
        QTimer.singleShot(6000, self.dlbar.hide)

    def notify_download(self, path):
        self.dl_label.setText("已下载：" + os.path.basename(path))
        self.dl_label.setToolTip("保存位置：" + path)
        self.dl_text.setText("已保存到下载文件夹：" + os.path.basename(path))
        self.dlbar.show()
        QTimer.singleShot(8000, lambda: self.dl_label.setText(""))
        QTimer.singleShot(8000, self.dlbar.hide)

    def on_tool_title(self, t):
        if self.stack.currentWidget() is self.tool_view and t and t != "about:blank":
            self.tool_title.setText(t[:60])

    def on_fullscreen(self, req):
        req.accept()
        if req.toggleOn():
            self.showFullScreen()
        else:
            self.showMaximized()

    def _loaded(self, ok):
        if ok:
            QTimer.singleShot(300, self.app.inject_community)

    # 把 .html 丢到窗口上也能加进主站（丢在网页上时由主站自己处理）
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            for u in e.mimeData().urls():
                if u.toLocalFile().lower().endswith((".html", ".htm")):
                    e.acceptProposedAction()
                    return
        super().dragEnterEvent(e)

    def dropEvent(self, e):
        for u in e.mimeData().urls():
            p = u.toLocalFile()
            if p.lower().endswith((".html", ".htm")):
                self.app.add_tool_file(p)
        e.acceptProposedAction()

    def closeEvent(self, e):
        try:
            self.app.cfg["station_geometry"] = bytes(self.saveGeometry()).hex()
            save_cfg(self.app.cfg)
        except Exception:
            pass
        super().closeEvent(e)


# ---------------------------------------------------------------- 应用内核

def _ffmpeg_exe():
    """优先用打包进来的 imageio-ffmpeg，其次用系统 PATH 里的 ffmpeg。"""
    try:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and os.path.exists(exe):
            return exe
    except Exception:
        pass
    return shutil.which("ffmpeg") or ""


class Host(QObject):
    def __init__(self, app):
        super().__init__(app)
        self.app = app

    @pyqtSlot(str)
    def openUrl(self, url):
        self.app.new_window(url, title="", maximized=True)

    @pyqtSlot(str, str)
    def openHtml(self, html, title):
        self.app.open_html(html, title)

    @pyqtSlot(str, str, str, str, result=str)
    def convertVideo(self, name, b64, fmt, crf):
        """桌面版本机 FFmpeg 转码；返回 JSON（b64 结果），不经过任何服务器。"""
        fmt = (fmt or "mp4").lower()
        if fmt not in ("mp4", "webm", "gif", "mp3"):
            return json.dumps({"ok": False, "error": "不支持的输出格式"}, ensure_ascii=False)
        try:
            crf = max(14, min(32, int(crf or 23)))
        except Exception:
            crf = 23
        try:
            raw = base64.b64decode((b64 or "").split(",")[-1])
            if len(raw) > 400 * 1024 * 1024:
                return json.dumps({"ok": False, "error": "视频超过 400MB，先裁短一点再转"}, ensure_ascii=False)
            suffix = os.path.splitext(name or "")[1].lower()
            if suffix not in (".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v", ".flv", ".wmv"):
                suffix = ".mp4"
            tmpdir = os.path.join(USER_DIR, "video_tmp")
            os.makedirs(tmpdir, exist_ok=True)
            fd, inp = tempfile.mkstemp(prefix="in_", suffix=suffix, dir=tmpdir)
            with os.fdopen(fd, "wb") as f:
                f.write(raw)
            out = tempfile.mktemp(prefix="out_", suffix="." + fmt, dir=tmpdir)
            exe = _ffmpeg_exe()
            if not exe:
                return json.dumps({"ok": False, "error": "电脑版没找到 FFmpeg，请重新安装最新版"}, ensure_ascii=False)
            cmd = [exe, "-y", "-hide_banner", "-loglevel", "error", "-i", inp]
            if fmt == "mp4":
                cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", str(crf),
                        "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart"]
            elif fmt == "webm":
                cmd += ["-c:v", "libvpx-vp9", "-crf", str(crf), "-b:v", "0",
                        "-c:a", "libopus", "-b:a", "96k"]
            elif fmt == "gif":
                cmd += ["-vf", "fps=12,scale=640:-1:flags=lanczos", "-an", "-loop", "0"]
            else:
                cmd += ["-vn", "-c:a", "libmp3lame", "-b:a", "192k"]
            cmd += [out]
            r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=1800)
            if r.returncode != 0 or not os.path.exists(out) or os.path.getsize(out) == 0:
                err = (r.stderr or b"").decode("utf-8", "ignore")[-600:]
                return json.dumps({"ok": False, "error": "FFmpeg 转换失败：" + (err or "未知错误")}, ensure_ascii=False)
            size = os.path.getsize(out)
            if size > 300 * 1024 * 1024:
                return json.dumps({"ok": False, "error": "转换结果超过 300MB，换小体积画质或裁短再转"}, ensure_ascii=False)
            with open(out, "rb") as f:
                data = base64.b64encode(f.read()).decode("ascii")
            mime = {"mp4": "video/mp4", "webm": "video/webm", "gif": "image/gif", "mp3": "audio/mpeg"}[fmt]
            base = os.path.splitext(os.path.basename(name or "video"))[0] or "video"
            return json.dumps({"ok": True, "b64": data, "mime": mime,
                               "name": base + "." + fmt, "size": size}, ensure_ascii=False)
        except subprocess.TimeoutExpired:
            return json.dumps({"ok": False, "error": "转换超过 30 分钟，已停止"}, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False)
        finally:
            try:
                if 'inp' in locals() and os.path.exists(inp):
                    os.remove(inp)
                if 'out' in locals() and os.path.exists(out):
                    os.remove(out)
            except Exception:
                pass


class CubbyApp(QObject):
    sitesUpdated = pyqtSignal()

    def __init__(self, port, profile, cfg):
        super().__init__()
        self.port = port
        self.base = "http://127.0.0.1:%d" % port
        self.profile = profile
        self.cfg = cfg
        self.host = Host(self)
        self.windows = {}
        self.station = None
        self.sitesUpdated.connect(self.reload_sites)
        self.community_synced = 0

    @property
    def station_url(self):
        """优先用自动更新下来的主站，没有就用包里自带的。"""
        # 始终用安装包里自带的轻量主站：
        # 工具页按需从 /tools/ 读取，远程整页主站放在 /data/ 下会导致相对路径全失效。
        return self.base + "/station.html"

    def reload_sites(self):
        if self.station:
            self.station.page.runJavaScript("window.__reloadSites&&window.__reloadSites()")

    # ---- 联网更新：只拉数据/主站文件，不弹浏览器
    def start_update_check(self):
        base = (self.cfg.get("update_url") or UPDATE_BASE or "").rstrip("/")
        if not base:
            return
        threading.Thread(target=self._update_worker, args=(base,), daemon=True).start()

    # ---- 社区工具：下载到本地目录，再交给主站渲染成卡片
    def inject_community(self):
        try:
            with open(COMMUNITY_FILE, "r", encoding="utf-8") as f:
                man = json.load(f)
        except Exception:
            return
        items = []
        for t in (man.get("tools") or [])[:60]:
            try:
                fn = os.path.join(COMMUNITY_DIR, str(t.get("id")) + ".html")
                with open(fn, "r", encoding="utf-8") as f:
                    html = f.read()
            except Exception:
                continue
            if html:
                items.append({"id": "c_" + str(t.get("id")), "name": t.get("name") or "社区工具",
                              "emoji": t.get("emoji") or "🧩", "html": html})
        if not items or not self.station:
            return
        js = ("window.__cubby && window.__cubby.addRemoteAll(%s)" %
              json.dumps(items, ensure_ascii=False))
        self.station.page.runJavaScript(js)
        self.community_synced = len(items)

    def _update_worker(self, base):
        import urllib.request
        import hashlib

        def fetch(path):
            sep = "&" if "?" in path else "?"
            last = None
            for b in (base, UPDATE_BASE_FALLBACK):
                if not b:
                    continue
                try:
                    req = urllib.request.Request(b.rstrip("/") + "/" + path + sep + "t=%d" % int(time.time()),
                                                 headers={"User-Agent": "CubbyTools/1.0"})
                    with urllib.request.urlopen(req, timeout=8) as r:
                        return r.read()
                except Exception as e:
                    last = e
            raise last or RuntimeError("update fetch failed")

        try:
            meta = json.loads(fetch("version.json").decode("utf-8"))
        except Exception:
            return
        ver = str(meta.get("version") or "")
        if not ver:
            return

        # 网站名录：改完 data/sites.json 后，所有客户端下次启动自动换
        try:
            if meta.get("sites") and meta.get("sites_sha1") and ver != str(self.cfg.get("sites_version") or ""):
                blob = fetch(str(meta["sites"]))
                if len(blob) > 20000 and hashlib.sha1(blob).hexdigest() == meta["sites_sha1"]:
                    with open(os.path.join(USER_DIR, "sites.json"), "wb") as f:
                        f.write(blob)
                    self.cfg["sites_version"] = ver
                    save_cfg(self.cfg)
                    self.sitesUpdated.emit()
        except Exception:
            pass

        # 社区工具清单：别人把 HTML 提交到仓库后，客户端自动下载并加进工具栏
        try:
            cv = str(meta.get("community_version") or "")
            if meta.get("community") and cv and cv != str(self.cfg.get("community_version") or ""):
                mblob = fetch(str(meta["community"]))
                man = json.loads(mblob.decode("utf-8"))
                okcount = 0
                for t in (man.get("tools") or []):
                    tid = str(t.get("id") or "").strip()
                    if not tid or not t.get("file"):
                        continue
                    blob = fetch(str(t["file"]))
                    sha = str(t.get("sha1") or "")
                    if sha and hashlib.sha1(blob).hexdigest() != sha:
                        continue
                    with open(os.path.join(COMMUNITY_DIR, tid + ".html"), "wb") as f:
                        f.write(blob)
                    okcount += 1
                with open(COMMUNITY_FILE, "w", encoding="utf-8") as f:
                    json.dump(man, f, ensure_ascii=False)
                self.cfg["community_version"] = cv
                save_cfg(self.cfg)
                if okcount:
                    QTimer.singleShot(0, self.inject_community)
        except Exception:
            pass

        # 主站（工具代码改了才需要，整页下载，下次启动生效）
        try:
            if meta.get("station") and meta.get("station_sha1") and ver != str(self.cfg.get("station_version") or ""):
                blob = fetch(str(meta["station"]))
                if len(blob) > 1000000 and hashlib.sha1(blob).hexdigest() == meta["station_sha1"]:
                    with open(os.path.join(USER_DIR, "station.html"), "wb") as f:
                        f.write(blob)
                    self.cfg["station_version"] = ver
                    save_cfg(self.cfg)
        except Exception:
            pass

    # ---- 打开工具：全部塞进同一个窗口的工具视图
    def open_html(self, html, title=""):
        if self.station:
            self.station.open_html(html, title)

    def open_url(self, url, title=""):
        if self.station:
            self.station.open_tool_url(url, title)

    def new_window(self, url, title="", maximized=True, key=""):
        if self.station:
            self.station.open_tool_url(url, title)
        return self.station

    # ---- 把本地 .html 加进主站（写进主站的数据，不是开个网页）
    def add_tool_file(self, path):
        html = read_text(path)
        if not html:
            return
        name = os.path.splitext(os.path.basename(path))[0]
        page = self.station.page if self.station else None
        if page is None:
            return
        js = ("(function(){try{if(!window.__cubby)return 'noapi';"
              "window.__cubby.addText(%s,%s,'🧩');return 'ok';}catch(e){return 'err:'+e.message}})()"
              % (json.dumps(name, ensure_ascii=False), json.dumps(html, ensure_ascii=False)))
        page.runJavaScript(js, lambda r: None)

    def cleanup(self):
        for fn in glob.glob(os.path.join(USER_DIR, "tool_*.html")):
            try:
                if time.time() - os.path.getmtime(fn) > 7 * 86400:
                    os.remove(fn)
            except Exception:
                pass


# ---------------------------------------------------------------- 入口

def main():
    flags = os.environ.get("QTWEBENGINE_CHROMIUM_FLAGS", "")
    if "--disable-gpu" in sys.argv and "disable-gpu" not in flags:
        flags += " --disable-gpu"
    os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = flags.strip()

    QApplication.setAttribute(Qt.AA_ShareOpenGLContexts, True)
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    app = QApplication(sys.argv)
    app.setApplicationName("Cubby Tools")
    app.setOrganizationName("CubbyTools")
    if os.path.exists(ICON_PNG):
        app.setWindowIcon(QIcon(ICON_PNG))

    cfg = load_cfg()

    # 单实例：两个进程会抢端口，第二个进程的 IndexedDB 就是另一个 origin，
    # 用户会看到“我自己加的工具全没了”。这里直接拦住第二个实例。
    lock = QLockFile(os.path.join(DATA_DIR, "app.lock"))
    lock.setStaleLockTime(30000)
    if not lock.tryLock(200):
        try:
            from PyQt5.QtWidgets import QMessageBox
            QMessageBox.information(None, "Cubby Tools", "Cubby Tools 已经在运行了。\n请切到已打开的窗口，不要重复启动。")
        except Exception:
            pass
        return
    app._cubby_lock = lock

    srv, port = start_local_server(cfg)

    profile = QWebEngineProfile("cubby", app)
    profile.setPersistentStoragePath(os.path.join(DATA_DIR, "storage"))
    profile.setCachePath(os.path.join(DATA_DIR, "cache"))
    profile.setHttpCacheType(QWebEngineProfile.DiskHttpCache)
    profile.setPersistentCookiesPolicy(QWebEngineProfile.ForcePersistentCookies)

    script = QWebEngineScript()
    script.setName("cubby-bridge")
    script.setSourceCode(build_bridge_source())
    script.setInjectionPoint(QWebEngineScript.DocumentCreation)
    script.setWorldId(QWebEngineScript.MainWorld)
    script.setRunsOnSubFrames(False)
    profile.scripts().insert(script)

    core = CubbyApp(port, profile, cfg)
    core.downloader = Downloader(core, profile)
    core.tray = None
    if QSystemTrayIcon.isSystemTrayAvailable() and os.path.exists(ICON_PNG):
        try:
            core.tray = QSystemTrayIcon(QIcon(ICON_PNG), app)
            core.tray.show()
        except Exception:
            core.tray = None
    core.cleanup()
    station = StationWindow(core)
    core.station = station
    station.show()
    core.start_update_check()

    app.aboutToQuit.connect(srv.shutdown)
    code = app.exec_()
    save_cfg(cfg)
    sys.exit(code)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        traceback.print_exc()
        input("出错了，按回车关闭…")
