/**
 * Cubby Tools 社区上传网关（Cloudflare Worker）
 * ------------------------------------------------------------
 * 作用：让访客在网页上把 HTML 拖进来，就能提交到 GitHub 仓库，
 *      不需要访客登录 GitHub，也不需要把 GitHub Token 放进网页。
 *
 * 环境变量 / Secret：
 *   GITHUB_REPO     例如 Ratyuiop/Cubby-Tools
 *   GITHUB_TOKEN    Fine-grained PAT，权限只要 Contents: Read and write
 *   BRANCH          默认 main
 *   ALLOW_ORIGIN    允许的网站，例如 https://ratyuiop.github.io（* 表示不限制）
 *   AUTO_APPROVE    "1"（默认，按你要求）= 直接发布；"0" = 先放进 pending 等站长审核
 *   MAX_BYTES       单个 HTML 上限，默认 300KB
 *   RATE            （可选）绑定 KV 命名空间做每日每 IP 次数限制
 */

const JSON_HEADERS = { "Content-Type": "application/json; charset=utf-8" };


// 服务端安全审核：客户端审核可以被绕过，所以服务端再拦一次高风险 HTML。
function auditHtml(html) {
  const src = String(html || "");
  const B = [], W = [];
  const b = x => { if (!B.includes(x)) B.push(x); };
  const w = x => { if (!W.includes(x)) W.push(x); };
  let m;
  const scriptRe = /<script\b[^>]*\bsrc\s*=\s*["']([^"']+)["'][^>]*>/gi;
  while ((m = scriptRe.exec(src))) {
    const u = String(m[1] || "").trim();
    if (/^(https?:)?\/\//i.test(u) || /^data:/i.test(u)) b("引用了外部或内嵌脚本：" + u.slice(0, 80));
  }
  if (/\bnew\s+Worker\s*\(\s*["']https?:/i.test(src)) b("引用了外部 Worker 脚本");
  if (/\bimport\s*\(\s*["']https?:/i.test(src)) b("动态导入了外部模块");
  if (/javascript\s*:/i.test(src)) b("包含 javascript: 链接");
  if (/\beval\s*\(/.test(src) || /\bnew\s+Function\s*\(/.test(src)) b("包含动态执行代码 eval / new Function");
  if (/(coinhive|cryptonight|cryptoloot|webminer|minero)/i.test(src)) b("包含挖矿脚本特征");
  if (/href\s*=\s*["'][^"']+\.(?:exe|msi|bat|cmd|scr|ps1|vbs|jar|apk)["']/i.test(src)) b("包含可执行文件下载链接");
  if (/type\s*=\s*["']password["']/i.test(src) && /<form[^>]+action\s*=\s*["']https?:/i.test(src)) b("包含向外部提交密码的表单");
  if (/\batob\s*\(/.test(src) && /(eval|new\s+Function|document\.write)/.test(src)) b("包含编码后再执行代码的可疑组合");
  if (/document\.cookie/.test(src)) w("读取了 Cookie");
  if (/\b(fetch|XMLHttpRequest|WebSocket|sendBeacon)\b/.test(src)) w("会发起网络请求");
  if (/document\.cookie/.test(src) && /\b(fetch|XMLHttpRequest|sendBeacon)\b/.test(src)) b("同时读取 Cookie 并向外发送，疑似窃取登录信息");
  if (/<iframe[^>]+src\s*=\s*["']https?:/i.test(src)) w("内嵌了外部网页");
  if (/geolocation|getUserMedia|mediaDevices|clipboard\.(?:read|write)/i.test(src)) w("会请求定位、摄像头、麦克风或剪贴板权限");
  if (/location\.(?:href|assign|replace)\s*[=(]\s*["']https?:/i.test(src) || /window\.open\s*\(\s*["']https?:/i.test(src)) w("会自动跳转或打开外部网址");
  if (/[A-Za-z0-9+\/]{6000,}={0,2}/.test(src)) w("包含大段编码内容，可能被用于隐藏代码");
  if (/<form[^>]+action\s*=\s*["']https?:/i.test(src) && !/type\s*=\s*["']password["']/i.test(src)) w("表单会向外部地址提交数据");
  return { blockers: B, warnings: W };
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const cors = corsHeaders(request, env);
    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: cors || {} });
    }
    if (cors === null) return json({ error: "origin not allowed" }, 403, {});

    if (request.method === "GET" && url.pathname === "/health") {
      return json({ ok: true, service: "cubby-community", auto: (env.AUTO_APPROVE || "1") === "1" }, 200, cors);
    }

    // 天气代理：中国气象局接口只认特定 UA，浏览器直连会 406/403
    if (request.method === "GET" && url.pathname === "/cma") {
      const path = url.searchParams.get("path") || "";
      if (!/^(autocomplete\?|now\/[0-9]|weather\/view\?)/.test(path)) {
        return json({ error: "bad cma path" }, 400, cors);
      }
      try {
        const upstream = await fetch("https://weather.cma.cn/api/" + path, {
          headers: {
            "User-Agent": "CubbyTools/1.0",
            "Referer": "https://weather.cma.cn/",
            "Accept": "application/json"
          },
          cf: { cacheTtl: 60, cacheEverything: true }
        });
        return new Response(await upstream.text(), {
          status: upstream.status,
          headers: Object.assign({}, JSON_HEADERS, cors, { "Cache-Control": "public, max-age=60" })
        });
      } catch (e) {
        return json({ error: "cma proxy failed" }, 502, cors);
      }
    }

    // 区县边界代理：阿里云 DataV 在部分桌面内核里跨域失败
    if (request.method === "GET" && url.pathname === "/area") {
      const code = url.searchParams.get("code") || "";
      if (!/^[0-9]{6}$/.test(code)) return json({ error: "bad area code" }, 400, cors);
      try {
        const upstream = await fetch("https://geo.datav.aliyun.com/areas_v3/bound/" + code + "_full.json", {
          headers: { "User-Agent": "CubbyTools/1.0", "Accept": "application/json" },
          cf: { cacheTtl: 86400, cacheEverything: true }
        });
        return new Response(await upstream.text(), {
          status: upstream.status,
          headers: Object.assign({}, JSON_HEADERS, cors, { "Cache-Control": "public, max-age=86400" })
        });
      } catch (e) {
        return json({ error: "area proxy failed" }, 502, cors);
      }
    }

    if (request.method !== "POST" || url.pathname !== "/upload") {
      return json({ error: "not found" }, 404, cors);
    }

    try {
      if (!env.GITHUB_TOKEN) {
        return json({ error: "服务端还没配置 GitHub Token / 仓库" }, 500, cors);
      }
      const ip = request.headers.get("CF-Connecting-IP") || "unknown";
      if (env.RATE) {
        const key = "rl:" + ip + ":" + new Date().toISOString().slice(0, 10);
        const used = parseInt((await env.RATE.get(key)) || "0", 10);
        if (used >= 20) return json({ error: "今天提交太多了，明天再来" }, 429, cors);
        await env.RATE.put(key, String(used + 1), { expirationTtl: 86400 });
      }

      const body = await request.json().catch(() => null);
      if (!body || typeof body.html !== "string") {
        return json({ error: "请求格式不对" }, 400, cors);
      }
      const html = body.html;
      const bytes = new TextEncoder().encode(html);
      const max = parseInt(env.MAX_BYTES || "1048576", 10);
      if (bytes.length > max) {
        return json({ error: "HTML 太大了，最多 " + Math.round(max / 1024) + " KB" }, 413, cors);
      }
      if (!/<(?:html|body|div|section|main|canvas|svg)[\s>]/i.test(html)) {
        return json({ error: "这不像一个完整的 HTML 工具" }, 400, cors);
      }
      const audit = auditHtml(html);
      if (audit.blockers.length) {
        return json({ error: "安全审核未通过：" + audit.blockers.slice(0, 5).join("；"), blockers: audit.blockers, warnings: audit.warnings }, 422, cors);
      }
      let name = String(body.name || "社区工具").replace(/[<>]/g, "").trim().slice(0, 40) || "社区工具";
      let emoji = String(body.emoji || "🧩").trim().slice(0, 4) || "🧩";

      const slug = "u-" + Date.now().toString(36) + "-" + Math.random().toString(36).slice(2, 6);
      const auto = (env.AUTO_APPROVE || "1") === "1";
      const htmlB64 = base64(bytes);
      const sha1 = await sha1Hex(bytes);

      if (!auto) {
        await putFile(env, "tools/community/pending/" + slug + ".html", htmlB64,
          "pending tool: " + name);
        await putFile(env, "tools/community/pending/" + slug + ".json",
          base64(new TextEncoder().encode(JSON.stringify({
            id: slug, name, emoji, sha1, created: new Date().toISOString()
          }))), "[pending] " + name);
        return json({ ok: true, status: "pending", id: slug, name }, 200, cors);
      }

      // 自动发布：先写 HTML，再把条目追加进清单
      const file = "tools/community/" + slug + ".html";
      await putFile(env, file, htmlB64, "community tool: " + name);
      await appendManifest(env, { id: slug, name, emoji, file, sha1, audit: { warnings: audit.warnings.length } });
      return json({ ok: true, status: "published", id: slug, name, file }, 200, cors);
    } catch (e) {
      return json({ error: "上传失败：" + (e && e.message ? e.message : "未知错误") }, 502, cors);
    }
  }
};

function corsHeaders(request, env) {
  const origin = request.headers.get("Origin") || "";
  const allow = (env.ALLOW_ORIGIN || "*").trim();
  if (allow !== "*") {
    const list = allow.split(",").map(s => s.trim()).filter(Boolean);
    if (origin && !list.includes(origin)) return null;
  }
  return {
    "Access-Control-Allow-Origin": allow === "*" ? "*" : (origin || allow),
    "Access-Control-Allow-Methods": "POST, GET, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type",
    "Access-Control-Max-Age": "86400",
    "Vary": "Origin"
  };
}

function json(obj, status, extra) {
  return new Response(JSON.stringify(obj), { status, headers: Object.assign({}, JSON_HEADERS, extra || {}) });
}

async function gh(env, path, init) {
  const repo = env.GITHUB_REPO || "Ratyuiop/Cubby-Tools";
  const branch = env.BRANCH || "main";
  const headers = {
    "Authorization": "Bearer " + env.GITHUB_TOKEN,
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
    "User-Agent": "CubbyTools-Community-Worker"
  };
  const res = await fetch("https://api.github.com/repos/" + repo + "/contents/" + path, Object.assign({ headers }, init || {}));
  if (!res.ok) {
    let msg = res.status + " " + res.statusText;
    try { const j = await res.json(); if (j && j.message) msg = j.message; } catch (e) {}
    throw new Error(msg);
  }
  return res.json().catch(() => ({}));
}

async function putFile(env, path, contentB64, message) {
  const branch = env.BRANCH || "main";
  let sha;
  try { const old = await gh(env, path + "?ref=" + encodeURIComponent(branch)); sha = old.sha; } catch (e) {}
  const body = { message, content: contentB64, branch };
  if (sha) body.sha = sha;
  await gh(env, path, { method: "PUT", body: JSON.stringify(body) });
}

async function getManifest(env) {
  const branch = env.BRANCH || "main";
  try {
    const data = await gh(env, "tools/manifest.json?ref=" + encodeURIComponent(branch));
    const text = new TextDecoder().decode(base64ToBytes(data.content.replace(/\n/g, "")));
    const man = JSON.parse(text);
    if (!Array.isArray(man.tools)) man.tools = [];
    return { man, sha: data.sha };
  } catch (e) {
    return { man: { version: "worker", tools: [] }, sha: null };
  }
}

async function appendManifest(env, entry) {
  const branch = env.BRANCH || "main";
  for (let i = 0; i < 3; i++) {
    const { man, sha } = await getManifest(env);
    if (man.tools.some(t => t.id === entry.id || t.file === entry.file)) return;
    man.tools.push(entry);
    man.version = new Date().toISOString();
    const body = {
      message: "community: add " + entry.name,
      content: base64(new TextEncoder().encode(JSON.stringify(man, null, 2))),
      branch
    };
    if (sha) body.sha = sha;
    try {
      await gh(env, "tools/manifest.json", { method: "PUT", body: JSON.stringify(body) });
      return;
    } catch (e) {
      if (i === 2) throw e;
      await new Promise(r => setTimeout(r, 150));
    }
  }
}

function base64(bytes) {
  let s = "";
  const CH = 0x8000;
  for (let i = 0; i < bytes.length; i += CH) {
    s += String.fromCharCode.apply(null, bytes.subarray(i, i + CH));
  }
  return btoa(s);
}

function base64ToBytes(str) {
  const bin = atob(str);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}

async function sha1Hex(bytes) {
  const d = await crypto.subtle.digest("SHA-1", bytes);
  return Array.from(new Uint8Array(d)).map(b => b.toString(16).padStart(2, "0")).join("");
}
