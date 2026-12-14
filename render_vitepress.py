# -*- coding: utf-8 -*-
"""生成一个 VitePress 风格的单文件 HTML（不改动原版 02_完整教材.html）。

特性：
  - VitePress 外观：顶栏 + 左侧可折叠侧边栏 + 正文 + 右侧页内目录 + 上/下篇翻页 + 搜索 + 浅/深主题
  - 代码块：语法高亮 + 行号 + 一键复制 + "运行"按钮
  - 右下角浮动 Python 编辑器（REPL）：
      * Brython（BSD，纯 JS）内联，file:// 双击即可离线运行
      * Pyodide（MPL-2.0）联网可选，真 CPython
用法：python render_vitepress.py
"""
import os, sys, re, html
import build_full as bf

OUT = bf.OUT
RES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_临时文件", "replres")

# ---------------------------------------------------------------- REPL 资源
REPL_DIR = "_repl"          # 相对 OUT 的目录，存放 Brython 引擎文件（外链，file:// 也可用）


def prepare_repl():
    """把 Brython 引擎文件复制到教材目录的 _repl/，供 HTML 外链引用。"""
    import shutil
    dst = os.path.join(OUT, REPL_DIR)
    os.makedirs(dst, exist_ok=True)
    copied = []
    for name in ("brython.min.js", "brython_stdlib.js"):
        src = os.path.join(RES, name)
        if os.path.exists(src):
            shutil.copyfile(src, os.path.join(dst, name))
            copied.append(name)
    return copied


# ---------------------------------------------------------------- Python 代码高亮
PY_KW = {
    "def", "class", "return", "if", "elif", "else", "for", "while", "in", "not",
    "and", "or", "is", "import", "from", "as", "try", "except", "finally",
    "with", "lambda", "yield", "pass", "break", "continue", "global", "nonlocal",
    "assert", "del", "raise", "async", "await", "match", "case",
}
PY_CONST = {"True", "False", "None", "self", "cls"}


def highlight_py(code):
    """轻量 Python 语法高亮：注释 / 字符串 / 关键字 / 常量 / 数字。输入为原文，输出为已转义 HTML。"""
    out_lines = []
    for line in code.split("\n"):
        res, j, n = [], 0, len(line)
        while j < n:
            ch = line[j]
            if ch == "#":
                res.append('<span class="tok-com">' + html.escape(line[j:]) + "</span>")
                break
            if ch in "\"'":
                delim = line[j:j + 3] if line[j:j + 3] == ch * 3 else ch
                k, end = j + len(delim), -1
                while k < n:
                    if line[k] == "\\":
                        k += 2
                        continue
                    if line.startswith(delim, k):
                        end = k + len(delim)
                        break
                    k += 1
                if end < 0:
                    end = n
                res.append('<span class="tok-str">' + html.escape(line[j:end]) + "</span>")
                j = end
                continue
            if ch.isalpha() or ch == "_":
                k = j + 1
                while k < n and (line[k].isalnum() or line[k] == "_"):
                    k += 1
                word = line[j:k]
                if word in PY_KW:
                    res.append('<span class="tok-kw">' + html.escape(word) + "</span>")
                elif word in PY_CONST:
                    res.append('<span class="tok-con">' + html.escape(word) + "</span>")
                else:
                    res.append(html.escape(word))
                j = k
                continue
            if ch.isdigit():
                k = j + 1
                while k < n and (line[k].isdigit() or line[k] == "."):
                    k += 1
                res.append('<span class="tok-num">' + html.escape(line[j:k]) + "</span>")
                j = k
                continue
            res.append(html.escape(ch))
            j += 1
        out_lines.append("".join(res))
    return "\n".join(out_lines)


# 正文语义徽章：把「错误：/正确：/注意：/提示：」渲染成不同颜色的小标签
SEM_WORDS = {
    "错误：": "bad", "正确：": "ok", "注意：": "warn", "提示：": "info",
}


def inline_html(text):
    s = html.escape(text)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2" target="_blank" rel="noopener">\1</a>', s)
    for w, cls in SEM_WORDS.items():
        s = s.replace(w, f'<span class="sem sem-{cls}">{w}</span>')
    return s


# 引用块按内容语义分类为不同颜色的 VitePress 风格提示框
QUOTE_RULES = [
    (("自测",), "selftest", "自测"),
    (("危险", "警告", "千万别", "避免", "踩坑", "不要", "坑"), "danger", "警告"),
    (("结论", "总结", "一句话收尾", "收尾"), "success", "结论"),
    (("重要", "关键", "必须", "核心"), "important", "重要"),
    (("注意", "建议", "当心", "提醒", "切记"), "warning", "注意"),
    (("提示", "推荐", "技巧", "小结"), "tip", "提示"),
]


def quote_kind(text):
    for words, kind, label in QUOTE_RULES:
        if any(w in text for w in words):
            return kind, label
    return "note", "说明"


# ---------------------------------------------------------------- 组装内容
def build_content():
    blocks = bf.get_blocks()
    parts, sections = [], []
    cur = None

    def flush():
        nonlocal cur
        if cur is not None:
            parts.append(cur)
            cur = None

    for b in blocks:
        ty = b["type"]
        anc = b.get("anchor", "")
        if ty == "h":
            lv = b["level"]
            txt = b["text"]
            if lv == 1:
                flush()
                parts.append(("part", anc, txt))
            elif lv == 2:
                flush()
                cur = {"kind": "sec", "anchor": anc, "title": txt, "body": []}
                sections.append((anc, txt))
            else:
                if cur is None:
                    cur = {"kind": "sec", "anchor": anc, "title": "引言", "body": [], "no_toc": True}
                tag = {3: "h3", 4: "h4", 5: "h5", 6: "h6"}.get(lv, "h6")
                cur["body"].append(f'<{tag} id="{anc}" class="heading">{inline_html(txt)}</{tag}>')
        elif cur is not None:
            cur["body"].extend(render_block(b))
    flush()

    # 为每篇加 上/下篇 翻页
    rendered = []
    for idx, item in enumerate(parts):
        if isinstance(item, tuple):
            _, anc, txt = item
            rendered.append(f'<div class="part-banner" id="{anc}"><span class="part-badge">PART</span>{html.escape(txt)}</div>')
            continue
        pager_prev = ""
        pager_next = ""
        sidx = next((k for k, (a, _) in enumerate(sections) if a == item["anchor"]), -1)
        if sidx > 0:
            pa, pt = sections[sidx - 1]
            pager_prev = f'<a class="pager-link prev" href="#{pa}"><span>← 上一篇</span><b>{html.escape(pt)}</b></a>'
        if sidx >= 0 and sidx < len(sections) - 1:
            na, nt = sections[sidx + 1]
            pager_next = f'<a class="pager-link next" href="#{na}"><span>下一篇 →</span><b>{html.escape(nt)}</b></a>'
        pager = f'<div class="pager">{pager_prev}{pager_next}</div>' if (pager_prev or pager_next) else ""
        rendered.append(
            f'<article class="vp-doc" id="{item["anchor"]}">'
            f'<h2 class="doc-title">{inline_html(item["title"])}</h2>'
            + "".join(item["body"]) + pager + "</article>"
        )
    return "\n".join(rendered), sections, blocks


def render_block(b):
    ty = b["type"]
    if ty == "p":
        return [f'<p class="para">{inline_html(b["text"])}</p>']
    if ty == "quote":
        kind, label = quote_kind(b["text"])
        return [f'<blockquote class="custom-block {kind}"><span class="cb-label">{label}</span><p>{inline_html(b["text"])}</p></blockquote>']
    if ty == "hr":
        return ['<hr class="doc-hr">']
    if ty == "list":
        items = "".join(f"<li>{inline_html(x)}</li>" for x in b.get("items", []))
        tag = "ol" if b.get("ordered") else "ul"
        return [f'<{tag} class="doc-list">{items}</{tag}>']
    if ty == "img":
        src = html.escape(b["src"], quote=True)
        alt = html.escape(b.get("alt", ""))
        return [f'<figure class="doc-figure"><img loading="lazy" src="{src}" alt="{alt}"><figcaption>{alt}</figcaption></figure>']
    if ty == "table":
        rows = b.get("rows", [])
        if not rows:
            return []
        th = "".join(f"<th>{inline_html(c)}</th>" for c in rows[0])
        trs = "".join("<tr>" + "".join(f"<td>{inline_html(c)}</td>" for c in r) + "</tr>" for r in rows[1:])
        return [f'<div class="table-wrap"><table><thead><tr>{th}</tr></thead><tbody>{trs}</tbody></table></div>']
    if ty == "code":
        lang = b.get("lang", "code") or "code"
        raw = b.get("text", "")
        is_py = "python" in lang.lower() or lang.lower() in ("code", "py", "")
        code_html = highlight_py(raw)
        lines = raw.split("\n")
        nums = "\n".join(str(i + 1) for i in range(len(lines)))
        run_btn = ('<button class="code-btn run" title="在 Python 编辑器中运行">▶ 运行</button>') if is_py else ""
        orig_attr = html.escape(raw, quote=True).replace("\n", "&#10;")
        return [
            '<div class="code-block">'
            f'<div class="code-head"><span class="code-lang">{html.escape(lang)}</span>'
            f'<span class="code-actions">{run_btn}'
            f'<button class="code-btn edit" title="点下方代码即可直接编辑">✎ 可编辑</button>'
            f'<button class="code-btn reset" title="一键复原为书中原始代码" data-orig="{orig_attr}">↺ 复原</button>'
            f'<button class="code-btn copy" title="复制代码">复制</button></span></div>'
            f'<div class="code-body"><pre class="code-lines" aria-hidden="true">{nums}</pre>'
            f'<div class="code-editwrap"><pre class="code-hl" aria-hidden="true"><code>{code_html}</code></pre>'
            f'<textarea class="code-input" spellcheck="false" aria-label="可编辑代码">{html.escape(raw)}</textarea>'
            f'</div></div></div>'
        ]
    return []


# ---------------------------------------------------------------- 侧边栏 / 目录
def build_sidebar(sections, blocks):
    """按一级部分分组，组内置章节（H2）。"""
    groups = []
    cur_name, cur_anchor, items = None, None, []
    for b in blocks:
        if b["type"] == "h" and b["level"] == 1:
            if cur_name is not None:
                groups.append((cur_name, cur_anchor, items))
            cur_name, cur_anchor, items = b["text"], b.get("anchor", ""), []
        elif b["type"] == "h" and b["level"] == 2 and cur_name is not None:
            items.append((b["text"], b.get("anchor", "")))
    if cur_name is not None:
        groups.append((cur_name, cur_anchor, items))
    out = []
    for name, anc, items in groups:
        links = "".join(f'<a class="side-link" href="#{a}" data-text="{html.escape(t, quote=True)}">{html.escape(t)}</a>' for t, a in items)
        out.append(
            f'<div class="side-group"><div class="side-group-title"><a href="#{anc}">{html.escape(name)}</a></div>'
            f'<div class="side-links">{links}</div></div>'
        )
    return "\n".join(out)


def build_toc(sections):
    return "\n".join(f'<a class="toc-link" href="#{a}">{html.escape(t)}</a>' for a, t in sections)

# ---------------------------------------------------------------- CSS（VitePress 风格）
CSS = r"""
:root{
  --vp-c-bg:#fff;--vp-c-bg-alt:#f6f6f7;--vp-c-bg-soft:#f1f1f2;--vp-c-bg-elv:#fff;
  --vp-c-text-1:#213547;--vp-c-text-2:#476582;--vp-c-text-3:#8b95a5;
  --vp-c-brand:#3451b2;--vp-c-brand-soft:#eef1fb;--vp-c-divider:#e6e8eb;
  --vp-c-code-bg:#f6f8fa;--vp-c-code-border:#e3e7ed;--vp-code-com:#6a9955;--vp-code-kw:#0000ff;--vp-code-str:#a31515;--vp-code-num:#098658;--vp-code-con:#af00db;
  --vp-shadow:0 1px 6px rgba(0,0,0,.06);--vp-nav-h:60px;--vp-side-w:268px;--vp-toc-w:220px;
  /* 彩色提示框 */
  --cb-note:#0284c7;--cb-note-bg:#eef8ff;--cb-note-bd:#7dd3fc;
  --cb-tip:#0d9488;--cb-tip-bg:#effcf9;--cb-tip-bd:#5eead4;
  --cb-important:#7c3aed;--cb-important-bg:#f5f0ff;--cb-important-bd:#c4b5fd;
  --cb-warning:#d97706;--cb-warning-bg:#fff9eb;--cb-warning-bd:#fcd34d;
  --cb-danger:#dc2626;--cb-danger-bg:#fff1f1;--cb-danger-bd:#fca5a5;
  --cb-success:#16a34a;--cb-success-bg:#f0fdf4;--cb-success-bd:#86efac;
  --cb-selftest:#db2777;--cb-selftest-bg:#fff0f7;--cb-selftest-bd:#f9a8d4;
  /* 正文语义徽章 */
  --sem-bad:#dc2626;--sem-bad-bg:#fff1f1;
  --sem-ok:#16a34a;--sem-ok-bg:#f0fdf4;
  --sem-warn:#d97706;--sem-warn-bg:#fff9eb;
  --sem-info:#0284c7;--sem-info-bg:#eff8ff;
}
html[data-theme="dark"]{
  --vp-c-bg:#1b1b1f;--vp-c-bg-alt:#161618;--vp-c-bg-soft:#252529;--vp-c-bg-elv:#222227;
  --vp-c-text-1:#e3e6ea;--vp-c-text-2:#a9b4c2;--vp-c-text-3:#7a8698;
  --vp-c-brand:#a9c0ff;--vp-c-brand-soft:#26305a;--vp-c-divider:#34343a;
  --vp-c-code-bg:#1e1e22;--vp-c-code-border:#33343a;--vp-code-com:#6a9955;--vp-code-kw:#c586c0;--vp-code-str:#ce9178;--vp-code-num:#b5cea8;--vp-code-con:#9cdcfe;
  --vp-shadow:0 2px 12px rgba(0,0,0,.3);
  --cb-note:#7dd3fc;--cb-note-bg:#0d2b3d;--cb-note-bd:#1e4a63;
  --cb-tip:#5eead4;--cb-tip-bg:#0c2e2a;--cb-tip-bd:#1c5a52;
  --cb-important:#c4b5fd;--cb-important-bg:#251e42;--cb-important-bd:#4c3c82;
  --cb-warning:#fcd34d;--cb-warning-bg:#3a2c0d;--cb-warning-bd:#6b501a;
  --cb-danger:#fca5a5;--cb-danger-bg:#3d1a1a;--cb-danger-bd:#7a3030;
  --cb-success:#86efac;--cb-success-bg:#12301f;--cb-success-bd:#2e6b43;
  --cb-selftest:#f9a8d4;--cb-selftest-bg:#3a1528;--cb-selftest-bd:#7d2d57;
  --sem-bad:#fca5a5;--sem-bad-bg:#3d1a1a;
  --sem-ok:#86efac;--sem-ok-bg:#12301f;
  --sem-warn:#fcd34d;--sem-warn-bg:#3a2c0d;
  --sem-info:#7dd3fc;--sem-info-bg:#0d2b3d;
}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{margin:0;background:var(--vp-c-bg);color:var(--vp-c-text-1);
  font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;
  font-size:15px;line-height:1.75;-webkit-font-smoothing:antialiased}
a{color:var(--vp-c-brand);text-decoration:none}
::-webkit-scrollbar{width:9px;height:9px}
::-webkit-scrollbar-thumb{background:var(--vp-c-divider);border-radius:6px}

/* 顶栏 */
.vp-nav{position:sticky;top:0;z-index:50;height:var(--vp-nav-h);display:flex;align-items:center;
  gap:18px;padding:0 24px;background:var(--vp-c-bg-alt);border-bottom:1px solid var(--vp-c-divider);
  backdrop-filter:saturate(180%) blur(12px)}
.vp-brand{display:flex;align-items:center;gap:10px;font-weight:700;font-size:17px;white-space:nowrap;color:var(--vp-c-text-1)}
.vp-brand .logo{width:30px;height:30px;border-radius:8px;background:linear-gradient(135deg,#3451b2,#6ea8fe);
  display:grid;place-items:center;color:#fff;font-size:15px;font-weight:800}
.vp-nav .spacer{flex:1}
.vp-search{position:relative;display:flex;align-items:center;gap:8px;background:var(--vp-c-bg);
  border:1px solid var(--vp-c-divider);border-radius:8px;padding:6px 12px;width:min(320px,32vw);color:var(--vp-c-text-3)}
.vp-search input{border:0;outline:0;background:transparent;color:var(--vp-c-text-1);width:100%;font-size:13px}
.vp-icon-btn{border:1px solid var(--vp-c-divider);background:var(--vp-c-bg);color:var(--vp-c-text-2);
  width:36px;height:36px;border-radius:8px;cursor:pointer;display:grid;place-items:center;font-size:16px;transition:.15s}
.vp-icon-btn:hover{color:var(--vp-c-brand);border-color:var(--vp-c-brand)}
.search-panel{position:absolute;top:calc(100% + 8px);right:0;width:min(420px,80vw);max-height:60vh;overflow:auto;
  background:var(--vp-c-bg-elv);border:1px solid var(--vp-c-divider);border-radius:10px;box-shadow:var(--vp-shadow);
  padding:8px;display:none}
.search-panel.open{display:block}
.search-panel a{display:block;padding:8px 10px;border-radius:6px;color:var(--vp-c-text-2);font-size:13px}
.search-panel a:hover{background:var(--vp-c-brand-soft);color:var(--vp-c-brand)}

/* 三栏布局 */
.vp-layout{display:flex;max-width:1480px;margin:0 auto;align-items:flex-start}
.vp-sidebar{position:sticky;top:var(--vp-nav-h);width:var(--vp-side-w);flex:0 0 var(--vp-side-w);
  height:calc(100vh - var(--vp-nav-h));overflow-y:auto;padding:22px 14px 60px;border-right:1px solid var(--vp-c-divider)}
.side-group{margin-bottom:18px}
.side-group-title a{display:block;font-size:12px;font-weight:700;letter-spacing:.04em;color:var(--vp-c-text-1);
  padding:6px 10px;border-radius:6px;text-transform:uppercase}
.side-group-title a:hover{background:var(--vp-c-bg-soft)}
.side-links{border-left:1px solid var(--vp-c-divider);margin-left:10px;padding-left:8px}
.side-link{display:block;font-size:13px;color:var(--vp-c-text-2);padding:5px 10px;border-radius:6px;line-height:1.5}
.side-link:hover{color:var(--vp-c-brand)}
.side-link.active{color:var(--vp-c-brand);background:var(--vp-c-brand-soft);font-weight:600}

.vp-main{flex:1;min-width:0;padding:26px 44px 90px;max-width:900px}
.vp-toc{position:sticky;top:var(--vp-nav-h);width:var(--vp-toc-w);flex:0 0 var(--vp-toc-w);
  height:calc(100vh - var(--vp-nav-h));overflow-y:auto;padding:34px 12px 60px}
.toc-title{font-size:12px;font-weight:700;color:var(--vp-c-text-1);margin-bottom:10px;text-transform:uppercase;letter-spacing:.04em}
.toc-link{display:block;font-size:12.5px;color:var(--vp-c-text-3);padding:4px 0 4px 12px;border-left:2px solid var(--vp-c-divider);line-height:1.5}
.toc-link:hover,.toc-link.active{color:var(--vp-c-brand);border-left-color:var(--vp-c-brand)}

/* 正文 */
.part-banner{margin:34px 0 6px;padding:16px 20px;border-radius:12px;background:linear-gradient(120deg,var(--vp-c-brand-soft),transparent);
  border:1px solid var(--vp-c-divider);font-size:19px;font-weight:700;scroll-margin-top:calc(var(--vp-nav-h) + 14px)}
.part-badge{display:inline-block;background:var(--vp-c-brand);color:#fff;font-size:11px;letter-spacing:.1em;
  padding:2px 9px;border-radius:6px;margin-right:12px;vertical-align:2px}
.vp-doc{margin-bottom:26px}
.doc-title{font-size:26px;line-height:1.4;margin:8px 0 20px;padding-bottom:12px;border-bottom:1px solid var(--vp-c-divider);
  scroll-margin-top:calc(var(--vp-nav-h) + 14px)}
.heading{scroll-margin-top:calc(var(--vp-nav-h) + 14px);line-height:1.4}
h3.heading{font-size:19px;margin:28px 0 10px;color:var(--vp-c-text-1)}
h4.heading{font-size:16px;margin:22px 0 8px;color:var(--vp-c-text-2)}
h5.heading,h6.heading{font-size:14px;margin:18px 0 6px;color:var(--vp-c-text-2)}
.para{margin:12px 0}
.para code,.doc-list code,.table-wrap code{background:var(--vp-c-bg-soft);border:1px solid var(--vp-c-divider);
  border-radius:5px;padding:1px 6px;font-family:"Cascadia Code",Consolas,monospace;font-size:.88em;color:var(--vp-code-str)}
.para strong{color:var(--vp-c-text-1);font-weight:700}
/* 正文语义徽章 */
.sem{display:inline-block;font-weight:700;font-size:.9em;padding:0 6px;border-radius:5px;margin-right:2px;line-height:1.7}
.sem-bad{color:var(--sem-bad);background:var(--sem-bad-bg)}
.sem-ok{color:var(--sem-ok);background:var(--sem-ok-bg)}
.sem-warn{color:var(--sem-warn);background:var(--sem-warn-bg)}
.sem-info{color:var(--sem-info);background:var(--sem-info-bg)}
/* 彩色提示框：左侧色条 + 顶部彩色标签 + 淡色背景 */
.custom-block{position:relative;border:1px solid var(--cb-bd);border-left:4px solid var(--cb);border-radius:0 8px 8px 0;
  padding:14px 18px 12px;margin:16px 0;background:var(--cb-bg);color:var(--vp-c-text-2)}
.custom-block p{margin:0}
.custom-block .cb-label{display:inline-block;font-size:11px;font-weight:700;letter-spacing:.06em;
  color:#fff;background:var(--cb);padding:1px 9px;border-radius:5px;margin:-2px 8px 4px 0;vertical-align:1px}
.custom-block.note{--cb:var(--cb-note);--cb-bg:var(--cb-note-bg);--cb-bd:var(--cb-note-bd)}
.custom-block.tip{--cb:var(--cb-tip);--cb-bg:var(--cb-tip-bg);--cb-bd:var(--cb-tip-bd)}
.custom-block.important{--cb:var(--cb-important);--cb-bg:var(--cb-important-bg);--cb-bd:var(--cb-important-bd)}
.custom-block.warning{--cb:var(--cb-warning);--cb-bg:var(--cb-warning-bg);--cb-bd:var(--cb-warning-bd)}
.custom-block.danger{--cb:var(--cb-danger);--cb-bg:var(--cb-danger-bg);--cb-bd:var(--cb-danger-bd)}
.custom-block.success{--cb:var(--cb-success);--cb-bg:var(--cb-success-bg);--cb-bd:var(--cb-success-bd)}
.custom-block.selftest{--cb:var(--cb-selftest);--cb-bg:var(--cb-selftest-bg);--cb-bd:var(--cb-selftest-bd)}
.doc-list{margin:12px 0;padding-left:26px}
.doc-list li{margin:5px 0}
.doc-hr{border:0;border-top:1px solid var(--vp-c-divider);margin:26px 0}
.doc-figure{margin:20px 0;text-align:center}
.doc-figure img{max-width:100%;border:1px solid var(--vp-c-divider);border-radius:10px;background:#fff}
.doc-figure figcaption{font-size:12px;color:var(--vp-c-text-3);margin-top:8px}

/* 表格 */
.table-wrap{overflow-x:auto;margin:18px 0;border:1px solid var(--vp-c-divider);border-radius:10px}
.table-wrap table{border-collapse:collapse;width:100%;font-size:14px}
.table-wrap th,.table-wrap td{border-bottom:1px solid var(--vp-c-divider);border-right:1px solid var(--vp-c-divider);
  padding:9px 13px;text-align:left;vertical-align:top}
.table-wrap th{background:var(--vp-c-bg-alt);font-weight:700;color:var(--vp-c-text-1)}
.table-wrap tr:last-child td{border-bottom:0}
.table-wrap td:last-child,.table-wrap th:last-child{border-right:0}

/* 代码块 */
.code-block{margin:18px 0;border:1px solid var(--vp-c-code-border);border-radius:10px;overflow:hidden;background:var(--vp-c-code-bg)}
.code-head{display:flex;align-items:center;justify-content:space-between;padding:7px 14px;background:var(--vp-c-bg-alt);border-bottom:1px solid var(--vp-c-code-border)}
.code-lang{font-size:11.5px;color:var(--vp-c-text-3);letter-spacing:.05em;font-family:Consolas,monospace}
.code-actions{display:flex;gap:8px}
.code-btn{border:1px solid var(--vp-c-divider);background:var(--vp-c-bg);color:var(--vp-c-text-2);
  font-size:11.5px;padding:3px 10px;border-radius:6px;cursor:pointer;transition:.15s}
.code-btn:hover{color:var(--vp-c-brand);border-color:var(--vp-c-brand)}
.code-btn.run{color:#fff;background:var(--vp-c-brand);border-color:var(--vp-c-brand)}
.code-btn.run:hover{filter:brightness(1.1);color:#fff}
.code-btn.reset{color:var(--cb-warning);border-color:var(--cb-warning-bd)}
.code-btn.reset:hover{background:var(--cb-warning-bg);border-color:var(--cb-warning)}
.code-btn.edit{color:var(--vp-c-text-3)}
.code-body{display:flex;overflow-x:auto;font-family:"Cascadia Code",Consolas,"Courier New",monospace;font-size:12.8px;line-height:1.7}
.code-lines{margin:0;padding:14px 12px 14px 16px;text-align:right;color:var(--vp-c-text-3);
  background:var(--vp-c-bg-alt);border-right:1px solid var(--vp-c-code-border);user-select:none;min-width:44px;flex:none}
/* 代码块可编辑：底层高亮 pre + 上层透明 textarea，行号独立同步 */
.code-editwrap{position:relative;flex:1;min-width:0;min-height:1.7em}
.code-editwrap .code-hl,.code-editwrap textarea{
  margin:0;width:100%;padding:14px 18px;border:0;outline:0;resize:none;
  font-family:inherit;font-size:inherit;line-height:1.7;tab-size:4;letter-spacing:0;white-space:pre}
.code-editwrap .code-hl{display:block;color:var(--vp-c-text-1);pointer-events:none;overflow:hidden}
.code-editwrap textarea{position:absolute;inset:0;height:100%;background:transparent;
  color:transparent;-webkit-text-fill-color:transparent;caret-color:var(--vp-c-brand);overflow:auto}
.code-editwrap textarea::selection{background:rgba(52,81,178,.28);-webkit-text-fill-color:transparent}
.tok-com{color:var(--vp-code-com)}.tok-kw{color:var(--vp-code-kw);font-weight:600}
.tok-str{color:var(--vp-code-str)}.tok-num{color:var(--vp-code-num)}.tok-con{color:var(--vp-code-con)}

/* 翻页 */
.pager{display:flex;gap:14px;margin:44px 0 8px;flex-wrap:wrap}
.pager-link{flex:1;min-width:180px;display:flex;flex-direction:column;gap:2px;padding:12px 16px;
  border:1px solid var(--vp-c-divider);border-radius:10px;transition:.15s}
.pager-link:hover{border-color:var(--vp-c-brand);background:var(--vp-c-brand-soft)}
.pager-link span{font-size:12px;color:var(--vp-c-text-3)}
.pager-link b{font-size:13px;color:var(--vp-c-text-1);font-weight:600}
.pager-link.next{text-align:right;align-items:flex-end}

/* 首页 hero */
.hero{padding:8px 0 22px;margin-bottom:8px}
.hero h1{margin:0 0 8px;font-size:38px;line-height:1.25;letter-spacing:-.02em}
.hero p{color:var(--vp-c-text-2);margin:6px 0;font-size:15px}
.hero-stats{display:flex;gap:26px;flex-wrap:wrap;margin-top:20px}
.hero-stats b{font-size:22px;color:var(--vp-c-brand)}
.hero-stats span{display:block;font-size:12px;color:var(--vp-c-text-3)}

/* 浮动编辑器 */
.repl-fab{position:fixed;right:22px;bottom:22px;z-index:80;display:flex;align-items:center;gap:8px;
  background:var(--vp-c-brand);color:#fff;border:0;border-radius:28px;padding:12px 20px;font-size:14px;font-weight:600;
  cursor:pointer;box-shadow:0 6px 20px rgba(52,81,178,.35)}
.repl-fab:hover{filter:brightness(1.08)}
.repl-fab .dot{width:8px;height:8px;border-radius:50%;background:#7ee787;box-shadow:0 0 0 3px rgba(126,231,135,.25)}
.repl-panel{position:fixed;right:22px;bottom:80px;z-index:81;width:min(620px,94vw);height:min(560px,78vh);
  display:none;flex-direction:column;background:var(--vp-c-bg-elv);border:1px solid var(--vp-c-divider);
  border-radius:14px;box-shadow:0 18px 50px rgba(0,0,0,.22);overflow:hidden}
.repl-panel.open{display:flex}
.repl-head{display:flex;align-items:center;gap:10px;padding:10px 14px;background:var(--vp-c-bg-alt);border-bottom:1px solid var(--vp-c-divider)}
.repl-head .title{font-weight:700;font-size:14px}
.repl-head .engine{font-size:11px;color:var(--vp-c-text-3);background:var(--vp-c-bg-soft);padding:2px 8px;border-radius:10px}
.repl-head .spacer{flex:1}
.repl-head button{border:1px solid var(--vp-c-divider);background:var(--vp-c-bg);color:var(--vp-c-text-2);
  font-size:12px;padding:4px 10px;border-radius:6px;cursor:pointer}
.repl-head button:hover{color:var(--vp-c-brand);border-color:var(--vp-c-brand)}
.repl-bar{display:flex;align-items:center;gap:8px;padding:8px 12px;border-bottom:1px solid var(--vp-c-divider)}
.repl-bar select,.repl-bar button{border:1px solid var(--vp-c-divider);background:var(--vp-c-bg);color:var(--vp-c-text-2);
  font-size:12px;padding:5px 10px;border-radius:6px;cursor:pointer;white-space:nowrap;flex-shrink:0}
.repl-bar .run{background:var(--vp-c-brand);color:#fff;border-color:var(--vp-c-brand);font-weight:600}
.repl-bar .spacer{flex:1}
.repl-bar .hint{font-size:11px;color:var(--vp-c-text-3)}
.repl-editor{flex:1;min-height:0;display:flex;flex-direction:column}
/* 编辑区：底层 pre 显示语法高亮，上层 textarea 透明文字 + 可见光标 */
.repl-codewrap{position:relative;flex:1;min-height:0;overflow:hidden;background:var(--vp-c-code-bg)}
.repl-codewrap .repl-hl,.repl-codewrap textarea{
  position:absolute;inset:0;margin:0;width:100%;height:100%;resize:none;border:0;outline:0;
  padding:14px 16px;background:transparent;font-family:"Cascadia Code",Consolas,monospace;
  font-size:13px;line-height:1.65;tab-size:4;letter-spacing:0;white-space:pre;overflow:auto}
.repl-codewrap .repl-hl{pointer-events:none;color:var(--vp-c-text-1);z-index:1}
.repl-codewrap textarea{color:transparent;-webkit-text-fill-color:transparent;caret-color:var(--vp-c-brand);z-index:2}
.repl-codewrap textarea::selection{background:rgba(52,81,178,.28);-webkit-text-fill-color:transparent}
.repl-codewrap textarea::-webkit-scrollbar,.repl-hl::-webkit-scrollbar{width:9px;height:9px}
.repl-codewrap textarea::-webkit-scrollbar-thumb,.repl-hl::-webkit-scrollbar-thumb{background:transparent}
.repl-codewrap .repl-hl::-webkit-scrollbar{display:none}
.repl-out{flex:1;min-height:120px;overflow:auto;margin:0;padding:12px 16px;border-top:1px solid var(--vp-c-divider);
  background:var(--vp-c-bg-soft);color:var(--vp-c-text-1);font-family:"Cascadia Code",Consolas,monospace;font-size:12.5px;line-height:1.6;white-space:pre-wrap;word-break:break-word}
.repl-out .err{color:#e5484d;font-weight:600}
.repl-out .warn{color:#d97706;font-weight:600}
.repl-out .ok{color:#16a34a;font-weight:600}
.repl-out .info{color:var(--vp-c-text-3)}
.repl-out .prompt{color:var(--vp-c-brand);font-weight:700}
.repl-status{padding:6px 14px;border-top:1px solid var(--vp-c-divider);font-size:11px;color:var(--vp-c-text-3)}

.toast{position:fixed;left:50%;bottom:30px;transform:translateX(-50%) translateY(20px);z-index:99;
  background:var(--vp-c-text-1);color:var(--vp-c-bg);padding:9px 18px;border-radius:8px;font-size:13px;
  opacity:0;pointer-events:none;transition:.25s}
.toast.show{opacity:1;transform:translateX(-50%) translateY(0)}

@media(max-width:700px){.repl-bar .hint{display:none}}
@media(max-width:1100px){.vp-toc{display:none}}
@media(max-width:820px){
  .vp-sidebar{position:fixed;left:0;top:var(--vp-nav-h);z-index:45;transform:translateX(-100%);transition:.2s;background:var(--vp-c-bg)}
  .vp-sidebar.open{transform:translateX(0)}
  .vp-main{padding:20px 18px 80px}
  .vp-search{width:42vw}
  .hero h1{font-size:28px}
}
.menu-btn{display:none}
@media(max-width:820px){.menu-btn{display:grid}}
"""

# ---------------------------------------------------------------- 编辑器 JS
EDITOR_JS = r"""
(function(){
  var panel=document.getElementById('replPanel');
  var fab=document.getElementById('replFab');
  var editor=document.getElementById('replCode');
  var hl=document.getElementById('replHl');
  var out=document.getElementById('replOut');
  var status=document.getElementById('replStatus');

  // ---- 编辑器内实时 Python 语法高亮（与正文代码块同一套 token 配色） ----
  var PY_KW={def:1,class:1,return:1,if:1,elif:1,else:1,for:1,while:1,in:1,not:1,
    and:1,or:1,is:1,import:1,from:1,as:1,try:1,except:1,finally:1,with:1,lambda:1,
    yield:1,pass:1,break:1,continue:1,global:1,nonlocal:1,assert:1,del:1,raise:1,
    async:1,await:1,match:1,case:1};
  var PY_CON={True:1,False:1,None:1,self:1,cls:1};
  function escHtml(s){return s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;')}
  function isAlpha(c){return /[A-Za-z_\u4e00-\u9fff]/.test(c)}
  function isAlnum(c){return /[A-Za-z0-9_\u4e00-\u9fff]/.test(c)}
  function highlightLines(code){
    var outLines=[];
    code.split('\n').forEach(function(line){
      var res='',j=0,n=line.length;
      while(j<n){
        var ch=line[j];
        if(ch==='#'){res+='<span class="tok-com">'+escHtml(line.slice(j))+'</span>';break}
        if(ch==='"'||ch==="'"){
          var delim=(line.substr(j,3)===ch+ch+ch)?ch+ch+ch:ch;
          var k=j+delim.length,end=-1;
          while(k<n){
            if(line[k]==='\\'){k+=2;continue}
            if(line.substr(k,delim.length)===delim){end=k+delim.length;break}
            k++;
          }
          if(end<0)end=n;
          res+='<span class="tok-str">'+escHtml(line.slice(j,end))+'</span>';j=end;continue;
        }
        if(isAlpha(ch)){
          var k=j+1;while(k<n&&isAlnum(line[k]))k++;
          var w=line.slice(j,k);
          if(PY_KW[w])res+='<span class="tok-kw">'+escHtml(w)+'</span>';
          else if(PY_CON[w])res+='<span class="tok-con">'+escHtml(w)+'</span>';
          else res+=escHtml(w);
          j=k;continue;
        }
        if(/[0-9]/.test(ch)){
          var k=j+1;while(k<n&&/[0-9.]/.test(line[k]))k++;
          res+='<span class="tok-num">'+escHtml(line.slice(j,k))+'</span>';j=k;continue;
        }
        res+=escHtml(ch);j++;
      }
      outLines.push(res);
    });
    return outLines.join('\n')+'\n';
  }
  function refreshHl(){
    hl.innerHTML=highlightLines(editor.value);
    hl.scrollTop=editor.scrollTop;hl.scrollLeft=editor.scrollLeft;
  }
  editor.addEventListener('input',refreshHl);
  editor.addEventListener('scroll',function(){hl.scrollTop=editor.scrollTop;hl.scrollLeft=editor.scrollLeft});
  var engineSel=document.getElementById('replEngine');
  var toastEl=document.getElementById('toast');

  function toast(msg){toastEl.textContent=msg;toastEl.classList.add('show');
    clearTimeout(toast._t);toast._t=setTimeout(function(){toastEl.classList.remove('show')},1600)}

  function openPanel(){panel.classList.add('open');fab.style.display='none';setTimeout(function(){editor.focus()},80)}
  function closePanel(){panel.classList.remove('open');fab.style.display='flex'}
  fab.addEventListener('click',openPanel);
  document.getElementById('replClose').addEventListener('click',closePanel);
  document.addEventListener('keydown',function(e){if(e.key==='Escape'&&panel.classList.contains('open'))closePanel()});

  function autoCls(text){
    if(/Traceback|Error|Exception|错误|失败|not defined|SyntaxError/.test(text))return 'err';
    if(/Warning|警告|DeprecationWarning|RuntimeWarning/.test(text))return 'warn';
    if(/成功|完成|就绪|✓|OK|已运行/.test(text))return 'ok';
    return '';
  }
  function write(text,cls){
    if(!cls)cls=autoCls(text);
    var span=document.createElement('span');if(cls)span.className=cls;span.textContent=text;
    out.appendChild(span);out.scrollTop=out.scrollHeight}
  function writeRun(msg){write('▶ '+msg+'\n','prompt')}
  function clearOut(){out.innerHTML=''}

  // ---- Brython（外链引擎，离线可用） ----
  var bryReady=false,pyodideReady=false,pyodide=null;
  window.vpOut=function(text){write(text)};
  window.vpErr=function(text){write(text,'err')};
  window.vpWarn=function(text){write(text,'warn')};
  window.vpDone=function(){write('\n✓ 运行完成\n','ok')};
  function initBrython(){
    try{
      if(window.__BRYTHON__ && typeof window.__BRYTHON__.runPythonSource==='function'){
        bryReady=true;setStatus('Brython 就绪（离线可用）');
      }else{
        setStatus('Brython 引擎加载中…');
        window.addEventListener('load',function(){
          if(window.__BRYTHON__ && typeof window.__BRYTHON__.runPythonSource==='function'){
            bryReady=true;setStatus('Brython 就绪（离线可用）');
          }
        });
      }
    }catch(e){setStatus('Brython 初始化失败：'+e.message)}
  }
  // 用 Brython 的 runPythonSource 直接执行；输出通过 sys.stdout 桥接到页面。
  // 用户代码作为 JSON 字符串字面量嵌入，避免缩进被破坏。
  function runBrython(code){
    if(!bryReady){write('Brython 引擎尚未就绪，请稍候再试','err');return}
    var jsStr=JSON.stringify(code);
    var src=[
      'import sys',
      'from browser import window as _win',
      'class _O:',
      '    def write(self, s):',
      '        if s: _win.vpOut(str(s))',
      '    def flush(self): pass',
      'sys.stdout = _O()',
      'sys.stderr = _O()',
      '_code = ' + jsStr,
      'try:',
      '    exec(_code)',
      '    _win.vpDone()',
      'except BaseException as _e:',
      '    _win.vpErr(type(_e).__name__ + ": " + str(_e) + "\\n")'
    ].join('\n');
    try{
      window.__BRYTHON__.runPythonSource(src);
    }catch(e){
      write((e.args && e.args[0]) ? e.args[0] : String(e.message||e), 'err');
    }
  }

  // ---- Pyodide（联网，真 CPython；加载失败自动回退 Brython） ----
  function withTimeout(promise, ms, msg){
    return Promise.race([promise, new Promise(function(_,rej){
      setTimeout(function(){rej(new Error(msg))}, ms)
    })])
  }
  function loadPyodideJS(){
    return new Promise(function(res,rej){
      if(window.loadPyodide)return res();
      var s=document.createElement('script');
      s.src='https://fastly.jsdelivr.net/pyodide/v0.27.7/full/pyodide.js';
      s.onload=res;s.onerror=function(){rej(new Error('无法加载 Pyodide（需联网）'))};
      document.head.appendChild(s)
    })
  }
  function ensurePyodide(){
    if(pyodideReady)return Promise.resolve(pyodide);
    if(window.__pyodideFailed)return Promise.reject(new Error('Pyodide 不可用'));
    setStatus('正在加载 Pyodide（首次需联网，约 10MB，最多等待 30 秒）…');
    return withTimeout(loadPyodideJS(), 20000, 'Pyodide 脚本加载超时').then(function(){
      return withTimeout(window.loadPyodide({indexURL:'https://fastly.jsdelivr.net/pyodide/v0.27.7/full/'}), 60000, 'Pyodide 运行时加载超时')
    }).then(function(py){pyodide=py;pyodideReady=true;setStatus('Pyodide 就绪（Python '+py.version+'，真 CPython）');return py})
      .catch(function(e){
        window.__pyodideFailed=true;
        engineSel.value='brython';
        setStatus('Pyodide 加载失败（'+(e.message||e)+'），已切回 Brython 离线引擎');
        throw e;
      })
  }
  function runPyodide(code){
    ensurePyodide().then(function(py){
      py.setStdout({batched:function(s){write(s)}});
      py.setStderr({batched:function(s){
        if(/Warning/i.test(s))write(s,'warn');else write(s,'err')
      }});
      return py.runPythonAsync(code)
    }).then(function(){write('\n✓ 运行完成\n','ok')})
      .catch(function(e){write('Pyodide 不可用，请用 Brython 引擎。详情：'+String(e.message||e),'err')})
  }

  function setStatus(s){status.textContent=s}

  function runCode(){
    var code=editor.value;
    if(!code.trim())return;
    refreshHl();
    if(out.textContent.indexOf('输出会显示在这里')>=0)out.innerHTML='';
    var eng=engineSel.value;
    writeRun(eng==='pyodide'?'运行（Pyodide·真CPython）':'运行（Brython·离线）');
    if(eng==='pyodide')runPyodide(code);
    else runBrython(code)
  }

  document.getElementById('replRun').addEventListener('click',runCode);
  document.getElementById('replClear').addEventListener('click',function(){clearOut()});
  editor.addEventListener('keydown',function(e){
    if(e.key==='Tab'){e.preventDefault();var s=this.selectionStart,t=this.selectionEnd;
      this.value=this.value.slice(0,s)+'    '+this.value.slice(t);this.selectionStart=this.selectionEnd=s+4;refreshHl()}
    if(e.key==='Enter'&&(e.ctrlKey||e.metaKey)){e.preventDefault();runCode()}
  });
  document.getElementById('replExample').addEventListener('change',function(){
    var ex=this.value;if(!ex)return;
    var samples={
      hello:'print("你好，Python！")\nname = input("你的名字：") if False else "兄弟"\nprint("欢迎，" + name)',
      fib:'def fib(n):\n    a, b = 0, 1\n    for _ in range(n):\n        a, b = b, a + b\n    return a\n\nfor i in range(10):\n    print(fib(i), end=" ")\nprint()',
      sort:'nums = [5, 2, 9, 1, 5, 6]\nprint("原数组:", nums)\nprint("排序后:", sorted(nums))\n\n# 冒泡排序\na = nums[:]\nfor i in range(len(a)):\n    for j in range(len(a)-1-i):\n        if a[j] > a[j+1]:\n            a[j], a[j+1] = a[j+1], a[j]\nprint("冒泡:", a)',
      str:'s = "是兄弟就来学Python"\nprint(len(s))\nprint(s[0], s[-1])\nprint(s.replace("兄弟", "朋友"))\nprint(list(enumerate(s[:4])))'
    };
    if(samples[ex]){editor.value=samples[ex];this.value='';refreshHl();toast('已载入示例')}
  });

  // ---- 每个代码块：可编辑 + 实时高亮 + 行号同步 + 一键复原 ----
  function syncBlock(block){
    var ta=block.querySelector('.code-input'),hlc=block.querySelector('.code-hl'),ln=block.querySelector('.code-lines');
    if(!ta||!hlc||!ln)return;
    hlc.innerHTML=highlightLines(ta.value);
    var n=ta.value.split('\n').length,arr=[];for(var i=1;i<=n;i++)arr.push(i);
    ln.textContent=arr.join('\n');
  }
  document.querySelectorAll('.code-block').forEach(function(block){
    syncBlock(block);
    var ta=block.querySelector('.code-input'),hlc=block.querySelector('.code-hl');
    ta.addEventListener('input',function(){syncBlock(block)});
    ta.addEventListener('scroll',function(){hlc.scrollTop=ta.scrollTop;hlc.scrollLeft=ta.scrollLeft});
    ta.addEventListener('keydown',function(e){
      if(e.key==='Tab'){e.preventDefault();var s=this.selectionStart,t=this.selectionEnd;
        this.value=this.value.slice(0,s)+'    '+this.value.slice(t);this.selectionStart=this.selectionEnd=s+4;syncBlock(block)}
    });
    var editBtn=block.querySelector('.code-btn.edit');
    if(editBtn)editBtn.addEventListener('click',function(){ta.focus();toast('代码可直接编辑')});
    var resetBtn=block.querySelector('.code-btn.reset');
    if(resetBtn)resetBtn.addEventListener('click',function(){
      ta.value=this.getAttribute('data-orig');syncBlock(block);ta.scrollTop=0;toast('已复原为书中原始代码')
    });
  });
  // 代码块 "运行" 按钮：把（可能已编辑的）代码送入编辑器并运行
  document.addEventListener('click',function(e){
    var btn=e.target.closest('.code-btn.run');if(!btn)return;
    var block=btn.closest('.code-block');var code=block.querySelector('.code-input').value;
    editor.value=code;refreshHl();engineSel.value='brython';openPanel();runCode();toast('已送入编辑器运行')
  });
  // 复制按钮
  document.addEventListener('click',function(e){
    var btn=e.target.closest('.code-btn.copy');if(!btn)return;
    var block=btn.closest('.code-block');var code=block.querySelector('.code-input').value;
    if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(code).then(function(){toast('已复制')})}
    else{var ta=document.createElement('textarea');ta.value=code;document.body.appendChild(ta);ta.select();
      document.execCommand('copy');ta.remove();toast('已复制')}
  });

  // ---- 搜索 ----
  var search=document.getElementById('vpSearch'),sp=document.getElementById('searchPanel');
  var links=Array.prototype.slice.call(document.querySelectorAll('.side-link'));
  function doSearch(){
    var q=search.value.trim().toLowerCase();
    if(!q){sp.classList.remove('open');sp.innerHTML='';return}
    var hits=links.filter(function(a){return a.getAttribute('data-text').toLowerCase().indexOf(q)>=0}).slice(0,30);
    sp.innerHTML=hits.length?hits.map(function(a){return '<a href="'+a.getAttribute('href')+'">'+a.textContent+'</a>'}).join(''):'<a href="#">无匹配结果</a>';
    sp.classList.add('open')
  }
  search.addEventListener('input',doSearch);
  search.addEventListener('keydown',function(e){if(e.key==='Escape'){sp.classList.remove('open');search.blur()}});
  document.addEventListener('click',function(e){if(!e.target.closest('.vp-search'))sp.classList.remove('open')});
  sp.addEventListener('click',function(e){if(e.target.tagName==='A'){sp.classList.remove('open');search.value=''}});

  // ---- 主题切换 ----
  var themeBtn=document.getElementById('themeBtn');
  var saved=localStorage.getItem('vp-theme')||'light';
  document.documentElement.setAttribute('data-theme',saved);
  themeBtn.addEventListener('click',function(){
    var cur=document.documentElement.getAttribute('data-theme');
    var next=cur==='dark'?'light':'dark';
    document.documentElement.setAttribute('data-theme',next);localStorage.setItem('vp-theme',next);
    themeBtn.textContent=next==='dark'?'☀':'☾'
  });
  themeBtn.textContent=saved==='dark'?'☀':'☾';

  // ---- 侧边栏移动版 ----
  var menuBtn=document.getElementById('menuBtn'),sidebar=document.getElementById('sidebar');
  menuBtn.addEventListener('click',function(){sidebar.classList.toggle('open')});
  sidebar.addEventListener('click',function(e){if(e.target.closest('a'))sidebar.classList.remove('open')});

  // ---- 滚动高亮当前章节 ----
  var secLinks=Array.prototype.slice.call(document.querySelectorAll('.side-link'));
  var tocLinks=Array.prototype.slice.call(document.querySelectorAll('.toc-link'));
  var allH=Array.prototype.slice.call(document.querySelectorAll('.vp-doc[id], .part-banner[id], .heading[id]'));
  function onScroll(){
    var y=window.scrollY+120,cur='';
    for(var i=0;i<allH.length;i++){if(allH[i].offsetTop<=y)cur=allH[i].id;else break}
    if(!cur&&allH.length)cur=allH[0].id;
    secLinks.forEach(function(a){a.classList.toggle('active',a.getAttribute('href')==='#'+cur)});
    tocLinks.forEach(function(a){a.classList.toggle('active',a.getAttribute('href')==='#'+cur)})
  }
  window.addEventListener('scroll',onScroll,{passive:true});onScroll();

  initBrython();
  refreshHl();
  setStatus('Brython 就绪（离线可用）　｜　运行：按钮或 Ctrl+Enter');
})();
"""

# ---------------------------------------------------------------- 生成
def generate():
    content, sections, blocks = build_content()
    sidebar = build_sidebar(sections, blocks)
    toc = build_toc(sections)
    n_h = sum(1 for b in blocks if b["type"] == "h")
    n_img = sum(1 for b in blocks if b["type"] == "img")
    n_code = sum(1 for b in blocks if b["type"] == "code")

    copied = prepare_repl()
    if len(copied) < 2:
        print("警告：Brython 引擎文件缺失，编辑器离线功能不可用；联网时仍可用 Pyodide")

    doc = f'''<!DOCTYPE html>
<html lang="zh-CN" data-theme="light"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="generator" content="VitePress-style render for 是兄弟就来学Python!">
<title>是兄弟就来学Python! · VitePress 版</title>
<style>{CSS}</style></head><body>

<header class="vp-nav">
  <button class="vp-icon-btn menu-btn" id="menuBtn" title="目录">☰</button>
  <div class="vp-brand"><span class="logo">Py</span><span>是兄弟就来学Python!</span></div>
  <div class="spacer"></div>
  <div class="vp-search">
    <span>⌕</span><input id="vpSearch" type="text" placeholder="搜索章节标题…" autocomplete="off">
    <div class="search-panel" id="searchPanel"></div>
  </div>
  <button class="vp-icon-btn" id="themeBtn" title="切换深浅主题">☾</button>
  <a class="vp-icon-btn" href="https://github.com/520maodizhang/-Python-" target="_blank" rel="noopener" title="GitHub 仓库">◉</a>
</header>

<div class="vp-layout">
  <aside class="vp-sidebar" id="sidebar">{sidebar}</aside>
  <main class="vp-main">
    <div class="hero">
      <h1>是兄弟就来学Python!</h1>
      <p>一整本连续合订：完全指南（全 17 章）→ 衔接桥 → 竞赛篇 → 闭环练习册。VitePress 风格网页版，右下角随时打开 Python 编辑器。（原版网页保持不变）</p>
      <div class="hero-stats">
        <div><b>4</b><span>部分</span></div>
        <div><b>{n_h}</b><span>章节标题</span></div>
        <div><b>{n_img}</b><span>配图</span></div>
        <div><b>{n_code}</b><span>代码示例</span></div>
      </div>
    </div>
    {content}
  </main>
  <aside class="vp-toc"><div class="toc-title">本页目录</div>{toc}</aside>
</div>

<button class="repl-fab" id="replFab"><span class="dot"></span> Python 编辑器</button>
<div class="repl-panel" id="replPanel">
  <div class="repl-head">
    <span class="title">Python 编辑器</span><span class="engine">REPL</span>
    <div class="spacer"></div>
    <button id="replClose" title="关闭">✕</button>
  </div>
  <div class="repl-bar">
    <select id="replEngine" title="选择运行引擎">
      <option value="brython">Brython（离线·纯JS）</option>
      <option value="pyodide">Pyodide（联网·真CPython）</option>
    </select>
    <select id="replExample" title="载入示例">
      <option value="">载入示例…</option>
      <option value="hello">Hello World</option>
      <option value="fib">斐波那契数列</option>
      <option value="sort">列表与冒泡排序</option>
      <option value="str">字符串操作</option>
    </select>
    <button class="run" id="replRun">▶ 运行</button>
    <button id="replClear">清空输出</button>
    <div class="spacer"></div>
    <span class="hint">Ctrl+Enter 运行 · Tab 缩进</span>
  </div>
  <div class="repl-editor">
    <div class="repl-codewrap">
      <pre class="repl-hl" id="replHl" aria-hidden="true"></pre>
      <textarea id="replCode" spellcheck="false"># 在这里写 Python 代码，点“运行”或按 Ctrl+Enter
print("你好，Python！")
print(2 + 3 * 4)
</textarea>
    </div>
    <pre class="repl-out" id="replOut">输出会显示在这里…</pre>
  </div>
  <div class="repl-status" id="replStatus">正在初始化…</div>
</div>

<div class="toast" id="toast"></div>

<script src="{REPL_DIR}/brython.min.js"></script>
<script src="{REPL_DIR}/brython_stdlib.js"></script>
<script>{EDITOR_JS}</script>
</body></html>'''
    p = os.path.join(OUT, "07_完整教材_VitePress版.html")
    open(p, "w", encoding="utf-8").write(doc)
    print("生成:", p, f"({os.path.getsize(p)//1048576}MB / {len(doc)//1024}KB)")
    print(f"  侧边栏分组/章节: {len(sections)} 篇 | 目录条目: {len(sections)}")
    return p


if __name__ == "__main__":
    generate()
