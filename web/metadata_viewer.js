import { app } from "../../scripts/app.js";
import { api } from "../../scripts/api.js";
import {
  readMetadata,
  buildReport,
  fileFacts,
  reportToText,
  tryParseJson,
  collectStrings,
  loraLine,
} from "./metadata_reader.js";

// Metadata Viewer-F
// -----------------
// Drop an image / video on the node (or pick one with the Load button) and its
// embedded metadata is shown on the spot — the graph is NOT executed and the
// file is never uploaded: everything is parsed in the browser (see
// metadata_reader.js).
//
// The optional `image` input covers the other case: when it is wired, a graph
// run makes the backend write a temp PNG carrying what Save Image would embed
// (prompt, workflow) and report it in the `mdv_result` ui payload; onExecuted
// fetches that file and shows it through the very same reader.
//
// The whole UI is one DOM widget so it works under both the Classic and the
// Nodes 2.0 renderer. Nothing is saved in the workflow.

const NODE_NAME = "MetadataViewer_F";
const TREE_PAGE = 200;          // children rendered per "more" step
const RAW_DISPLAY_LIMIT = 300000; // characters shown in a raw <pre>

const UI_TEXT = {
  ja: {
    load: "📂 開く…",
    clear: "クリア",
    hint: "画像 / 動画をここにドロップ\nまたは「開く…」で選択",
    hintSub: "PNG · JPEG · WebP · GIF · MP4 · MOV · WebM · MKV\nドロップしたファイルはアップロードされず、グラフも実行されません\n\nimage 入力をつなぐと、グラフ実行後にその結果へ\n埋め込まれるメタデータを表示します",
    fromGraph: "実行結果",
    metaDisabled: "ComfyUI が --disable-metadata で起動されているため、保存画像にメタデータは埋め込まれません",
    reading: "読み込み中…",
    summary: "概要",
    copy: "コピー",
    copied: "✓",
    copyAll: "全てコピー",
    noReport: "生成情報（プロンプト・設定）は見つかりませんでした",
    noMeta: "埋め込みメタデータはありません",
    source: "形式",
    model: "モデル",
    sampling: "サンプリング",
    lora: "LoRA",
    other: "その他",
    positive: "ポジティブプロンプト",
    negative: "ネガティブプロンプト",
    empty: "(空)",
    metadata: "埋め込みメタデータ",
    tree: "ツリー",
    strings: "テキスト",
    raw: "生データ",
    animated: "アニメーション",
    video: "動画",
    more: "さらに表示",
    noStrings: "長いテキストは含まれていません",
    truncated: "表示は先頭のみです（コピーは全文）",
    copyDecoded: "デコード済みのテキストをコピー",
    copyJson: "整形した JSON をコピー",
    expandJson: "文字列内の JSON を展開",
    failed: "読み込みに失敗しました",
    chars: "文字",
  },
  en: {
    load: "📂 Load…",
    clear: "Clear",
    hint: "Drop an image / video here\nor pick one with “Load…”",
    hintSub: "PNG · JPEG · WebP · GIF · MP4 · MOV · WebM · MKV\nA dropped file is not uploaded and the graph is not run\n\nWire the image input to see, after a run,\nthe metadata embedded in that result",
    fromGraph: "Run result",
    metaDisabled: "ComfyUI was started with --disable-metadata, so saved images carry no metadata",
    reading: "Reading…",
    summary: "Summary",
    copy: "Copy",
    copied: "✓",
    copyAll: "Copy all",
    noReport: "No generation info (prompt / settings) was found",
    noMeta: "No embedded metadata",
    source: "Format",
    model: "Model",
    sampling: "Sampling",
    lora: "LoRA",
    other: "Other",
    positive: "Positive prompt",
    negative: "Negative prompt",
    empty: "(empty)",
    metadata: "Embedded metadata",
    tree: "Tree",
    strings: "Texts",
    raw: "Raw",
    animated: "Animated",
    video: "Video",
    more: "Show more",
    noStrings: "No long text inside",
    truncated: "Only the beginning is shown (copy gives the full text)",
    copyDecoded: "Copy the decoded text",
    copyJson: "Copy as formatted JSON",
    expandJson: "Expand the JSON inside this string",
    failed: "Could not read the file",
    chars: "chars",
  },
};

function uiLang() {
  let loc;
  try {
    loc = app.extensionManager?.setting?.get?.("Comfy.Locale");
  } catch (e) {
    loc = undefined;
  }
  if (!loc) {
    try {
      loc = app.ui?.settings?.getSettingValue?.("Comfy.Locale");
    } catch (e) {
      loc = undefined;
    }
  }
  if (!loc) loc = (typeof navigator !== "undefined" && navigator.language) || "en";
  return String(loc).toLowerCase().startsWith("ja") ? "ja" : "en";
}

function t(key) {
  return UI_TEXT[uiLang()][key] ?? UI_TEXT.en[key] ?? key;
}

// ---------------------------------------------------------------------------
// CSS
// ---------------------------------------------------------------------------

const CSS = `
.mdv-host { position:relative; width:100%; height:100%; min-height:220px; }
.mdv-root { position:absolute; inset:0; display:flex; flex-direction:column; box-sizing:border-box;
  font-size:12px; line-height:1.45; color:var(--input-text,#ddd); background:var(--comfy-input-bg,#222);
  border:1px solid var(--border-color,#4e4e4e); border-radius:6px; overflow:hidden; }
.mdv-root.mdv-over { outline:2px dashed #6aa9ff; outline-offset:-3px; }
.mdv-bar { display:flex; align-items:center; gap:6px; padding:4px 6px; flex:0 0 auto;
  border-bottom:1px solid var(--border-color,#4e4e4e); background:var(--comfy-menu-bg,#2a2a2a); }
.mdv-name { flex:1 1 auto; min-width:0; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;
  color:var(--descrip-text,#999); }
.mdv-btn { flex:0 0 auto; font:inherit; font-size:11px; padding:2px 8px; cursor:pointer; border-radius:4px;
  color:var(--input-text,#ddd); background:var(--comfy-input-bg,#333); border:1px solid var(--border-color,#555); }
.mdv-btn:hover { filter:brightness(1.25); }
.mdv-btn.mdv-on { background:#3b5b86; border-color:#5d86bd; color:#fff; }
.mdv-btn.mdv-mini { padding:0 5px; font-size:10px; line-height:16px; }
.mdv-body { flex:1 1 auto; min-height:0; overflow-y:auto; overflow-x:hidden; padding:6px; outline:none;
  user-select:text; -webkit-user-select:text; cursor:auto; }
.mdv-hint { height:100%; min-height:120px; display:flex; flex-direction:column; align-items:center;
  justify-content:center; gap:8px; text-align:center; white-space:pre-line; color:var(--descrip-text,#999);
  user-select:none; }
.mdv-hint-main { font-size:13px; color:var(--input-text,#ddd); }
.mdv-hint-sub { font-size:11px; opacity:.8; }
.mdv-head { display:flex; gap:8px; align-items:flex-start; margin-bottom:6px; }
.mdv-thumb { flex:0 0 auto; max-width:40%; position:relative; cursor:zoom-in; line-height:0; }
.mdv-thumb img { max-width:100%; max-height:150px; border-radius:4px; background:
  repeating-conic-gradient(#3a3a3a 0% 25%, #2c2c2c 0% 50%) 50% / 14px 14px; }
.mdv-head.mdv-zoom { flex-direction:column; }
.mdv-head.mdv-zoom .mdv-thumb { max-width:100%; cursor:zoom-out; }
.mdv-head.mdv-zoom .mdv-thumb img { max-height:none; }
.mdv-noimg { width:96px; height:72px; display:flex; align-items:center; justify-content:center; font-size:30px;
  border-radius:4px; background:#2c2c2c; line-height:1; }
.mdv-badge { position:absolute; left:3px; top:3px; padding:1px 5px; border-radius:3px; font-size:10px;
  line-height:14px; font-weight:bold; color:#fff; background:rgba(200,90,30,.92); pointer-events:none; }
.mdv-facts { flex:1 1 auto; min-width:0; display:grid; grid-template-columns:auto 1fr; column-gap:8px; row-gap:1px; }
.mdv-k { color:var(--descrip-text,#999); white-space:nowrap; }
.mdv-v { min-width:0; overflow-wrap:anywhere; }
.mdv-sec { border:1px solid var(--border-color,#4e4e4e); border-radius:5px; margin-bottom:6px; }
.mdv-sec > summary { display:flex; align-items:center; gap:6px; padding:3px 6px; cursor:pointer; list-style:none;
  background:var(--comfy-menu-bg,#2a2a2a); border-radius:5px; user-select:none; }
.mdv-sec > summary::-webkit-details-marker { display:none; }
.mdv-sec > summary::before { content:"▸"; flex:0 0 auto; width:10px; color:var(--descrip-text,#999); }
.mdv-sec[open] > summary::before { content:"▾"; }
.mdv-sec[open] > summary { border-radius:5px 5px 0 0; border-bottom:1px solid var(--border-color,#4e4e4e); }
.mdv-title { font-weight:bold; min-width:0; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.mdv-tag { flex:0 1 auto; min-width:0; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;
  font-size:10px; color:var(--descrip-text,#999); }
.mdv-grow { flex:1 1 auto; }
.mdv-secbody { padding:6px; }
.mdv-sub { margin:8px 0 2px; display:flex; align-items:center; gap:6px; font-weight:bold;
  color:var(--descrip-text,#aaa); }
.mdv-sub:first-child { margin-top:0; }
.mdv-grid { display:grid; grid-template-columns:auto 1fr; column-gap:8px; row-gap:1px; }
.mdv-text { margin:0; padding:5px 6px; white-space:pre-wrap; overflow-wrap:anywhere; font:inherit;
  font-family:ui-monospace,Consolas,Menlo,monospace; font-size:11.5px; border-radius:4px;
  background:rgba(0,0,0,.25); max-height:220px; overflow-y:auto; }
.mdv-text.mdv-prose { font-family:inherit; font-size:12px; }
.mdv-note { color:var(--descrip-text,#999); font-style:italic; }
.mdv-warn { color:#e0a040; }
.mdv-modes { display:flex; gap:4px; margin-bottom:6px; align-items:center; }
.mdv-tree { font-family:ui-monospace,Consolas,Menlo,monospace; font-size:11.5px; }
.mdv-node { margin-left:12px; }
.mdv-tree > .mdv-node { margin-left:0; }
.mdv-row { display:flex; align-items:flex-start; gap:4px; padding:0 2px; border-radius:3px; }
.mdv-row:hover { background:rgba(255,255,255,.06); }
.mdv-row:hover > .mdv-acts { visibility:visible; }
.mdv-tw { flex:0 0 10px; width:10px; cursor:pointer; color:var(--descrip-text,#999); user-select:none; }
.mdv-key { flex:0 0 auto; color:#8fb8e8; max-width:45%; overflow-wrap:anywhere; }
.mdv-val { flex:1 1 auto; min-width:0; white-space:pre-wrap; overflow-wrap:anywhere; }
.mdv-val.mdv-s { color:#b8d89a; max-height:180px; overflow-y:auto; }
.mdv-val.mdv-n { color:#e0b070; }
.mdv-val.mdv-b { color:#c79be0; }
.mdv-val.mdv-z { color:var(--descrip-text,#999); cursor:pointer; }
.mdv-acts { flex:0 0 auto; display:flex; gap:3px; visibility:hidden; }
.mdv-str { margin-bottom:6px; }
.mdv-path { display:flex; align-items:center; gap:6px; font-family:ui-monospace,Consolas,Menlo,monospace;
  font-size:10.5px; color:#8fb8e8; overflow-wrap:anywhere; margin-bottom:1px; }
`;

function injectCSS() {
  if (document.getElementById("mdv-f-style")) return;
  const style = document.createElement("style");
  style.id = "mdv-f-style";
  style.textContent = CSS;
  document.head.appendChild(style);
}

// ---------------------------------------------------------------------------
// Small DOM helpers
// ---------------------------------------------------------------------------

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

async function copyToClipboard(text) {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch (e) {
    // Clipboard API unavailable (insecure origin, no permission): old way.
  }
  try {
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.style.cssText = "position:fixed;left:-9999px;top:0;opacity:0;";
    document.body.appendChild(ta);
    ta.select();
    const ok = document.execCommand("copy");
    ta.remove();
    return ok;
  } catch (e) {
    return false;
  }
}

// A button that copies whatever getText() returns at click time.
function copyButton(getText, label, title, mini) {
  const btn = el("button", "mdv-btn" + (mini ? " mdv-mini" : ""), label ?? t("copy"));
  btn.type = "button";
  if (title) btn.title = title;
  btn.addEventListener("click", async (e) => {
    e.preventDefault();
    e.stopPropagation();
    const original = label ?? t("copy");
    const ok = await copyToClipboard(String(getText() ?? ""));
    btn.textContent = ok ? t("copied") : "✗";
    setTimeout(() => { btn.textContent = original; }, 900);
  });
  return btn;
}

// <details> whose body is built the first time it is opened.
function section(title, tag, build, open) {
  const details = el("details", "mdv-sec");
  const summary = el("summary");
  summary.appendChild(el("span", "mdv-title", title));
  if (tag) summary.appendChild(el("span", "mdv-tag", tag));
  summary.appendChild(el("span", "mdv-grow"));
  const body = el("div", "mdv-secbody");
  details.appendChild(summary);
  details.appendChild(body);
  let built = false;
  const ensure = () => {
    if (built || !details.open) return;
    built = true;
    try {
      build(body);
    } catch (e) {
      body.appendChild(el("div", "mdv-warn", String(e && e.message ? e.message : e)));
    }
  };
  details.addEventListener("toggle", ensure);
  if (open) {
    details.open = true;
    ensure();
  }
  return { details, summary };
}

function gridRows(rows) {
  const grid = el("div", "mdv-grid");
  for (const [k, v] of rows) {
    grid.appendChild(el("span", "mdv-k", k));
    grid.appendChild(el("span", "mdv-v", v));
  }
  return grid;
}

function clipped(text) {
  return text.length > RAW_DISPLAY_LIMIT ? text.slice(0, RAW_DISPLAY_LIMIT) : text;
}

// ---------------------------------------------------------------------------
// JSON tree (children are created when a branch is opened)
// ---------------------------------------------------------------------------

function previewOf(value) {
  if (Array.isArray(value)) return `[ … ] ${value.length}`;
  const keys = Object.keys(value);
  const tag = typeof value.class_type === "string" ? value.class_type
    : (typeof value.type === "string" ? value.type : "");
  return `{ … } ${keys.length}${tag ? "  " + tag : ""}`;
}

function treeNode(key, value, open) {
  const node = el("div", "mdv-node");
  const row = el("div", "mdv-row");
  node.appendChild(row);
  const twisty = el("span", "mdv-tw", "");
  row.appendChild(twisty);
  if (key !== null) row.appendChild(el("span", "mdv-key", `${key}:`));
  const acts = el("span", "mdv-acts");

  if (value !== null && typeof value === "object") {
    const val = el("span", "mdv-val mdv-z", previewOf(value));
    row.appendChild(val);
    acts.appendChild(copyButton(() => JSON.stringify(value, null, 2), "⧉", t("copyJson"), true));
    row.appendChild(acts);
    const kids = el("div");
    kids.style.display = "none";
    node.appendChild(kids);
    let rendered = 0;
    const entries = Array.isArray(value) ? null : Object.keys(value);
    const total = entries ? entries.length : value.length;
    const renderMore = () => {
      const end = Math.min(total, rendered + TREE_PAGE);
      const frag = document.createDocumentFragment();
      for (let i = rendered; i < end; i++) {
        if (entries) frag.appendChild(treeNode(entries[i], value[entries[i]], false));
        else frag.appendChild(treeNode(String(i), value[i], false));
      }
      rendered = end;
      kids.appendChild(frag);
      if (rendered < total) {
        const more = el("button", "mdv-btn mdv-mini", `${t("more")} (${total - rendered})`);
        more.type = "button";
        more.style.marginLeft = "12px";
        more.addEventListener("click", (e) => {
          e.stopPropagation();
          more.remove();
          renderMore();
        });
        kids.appendChild(more);
      }
    };
    const setOpen = (state) => {
      twisty.textContent = state ? "▾" : "▸";
      kids.style.display = state ? "" : "none";
      if (state && rendered === 0 && total > 0) renderMore();
    };
    const toggle = (e) => {
      e.stopPropagation();
      setOpen(kids.style.display === "none");
    };
    twisty.addEventListener("click", toggle);
    val.addEventListener("click", toggle);
    setOpen(!!open && total > 0);
    return node;
  }

  if (typeof value === "string") {
    // Shown decoded: real line breaks and quotes, not \n and \".
    row.appendChild(el("span", "mdv-val mdv-s", value === "" ? '""' : value));
    const inner = tryParseJson(value);
    if (inner !== undefined) {
      const expand = el("button", "mdv-btn mdv-mini", "{ }");
      expand.type = "button";
      expand.title = t("expandJson");
      expand.addEventListener("click", (e) => {
        e.stopPropagation();
        node.replaceWith(treeNode(key, inner, true));
      });
      acts.appendChild(expand);
    }
    acts.appendChild(copyButton(() => value, "⧉", t("copyDecoded"), true));
  } else {
    const cls = typeof value === "number" ? "mdv-n" : "mdv-b";
    row.appendChild(el("span", `mdv-val ${cls}`, String(value)));
    acts.appendChild(copyButton(() => String(value), "⧉", t("copy"), true));
  }
  row.appendChild(acts);
  return node;
}

function renderJsonEntry(body, json) {
  const modes = el("div", "mdv-modes");
  const view = el("div");
  const buttons = {};
  const pretty = () => JSON.stringify(json, null, 2);

  const show = (mode) => {
    for (const k of Object.keys(buttons)) buttons[k].classList.toggle("mdv-on", k === mode);
    view.textContent = "";
    if (mode === "tree") {
      const tree = el("div", "mdv-tree");
      tree.appendChild(treeNode(null, json, true));
      view.appendChild(tree);
    } else if (mode === "strings") {
      const list = collectStrings(json);
      if (!list.length) view.appendChild(el("div", "mdv-note", t("noStrings")));
      for (const item of list) {
        const block = el("div", "mdv-str");
        const path = el("div", "mdv-path");
        path.appendChild(el("span", "", item.path));
        path.appendChild(el("span", "mdv-grow"));
        path.appendChild(copyButton(() => item.value, undefined, t("copyDecoded"), true));
        block.appendChild(path);
        block.appendChild(el("pre", "mdv-text mdv-prose", item.value));
        view.appendChild(block);
      }
    } else {
      const text = pretty();
      if (text.length > RAW_DISPLAY_LIMIT) view.appendChild(el("div", "mdv-note", t("truncated")));
      const pre = el("pre", "mdv-text", clipped(text));
      pre.style.maxHeight = "420px";
      view.appendChild(pre);
    }
  };

  for (const mode of ["tree", "strings", "raw"]) {
    const btn = el("button", "mdv-btn", t(mode));
    btn.type = "button";
    btn.addEventListener("click", () => show(mode));
    buttons[mode] = btn;
    modes.appendChild(btn);
  }
  body.appendChild(modes);
  body.appendChild(view);
  show("tree");
}

function renderTextEntry(body, entry) {
  if (entry.value.length > RAW_DISPLAY_LIMIT) body.appendChild(el("div", "mdv-note", t("truncated")));
  const pre = el("pre", "mdv-text", clipped(entry.value));
  pre.style.maxHeight = "420px";
  body.appendChild(pre);
}

// ---------------------------------------------------------------------------
// Thumbnails
// ---------------------------------------------------------------------------

// First frame of a video as a data URL (no playback UI). Resolves to
// { url, width, height, duration } or null.
function videoPoster(objectUrl) {
  return new Promise((resolve) => {
    const video = document.createElement("video");
    let settled = false;
    const finish = (value) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      try {
        video.removeAttribute("src");
        video.load();
      } catch (e) { /* ignore */ }
      resolve(value);
    };
    const timer = setTimeout(() => finish(null), 6000);
    video.muted = true;
    video.preload = "auto";
    video.playsInline = true;
    video.addEventListener("error", () => finish(null));
    video.addEventListener("loadeddata", () => {
      try {
        video.currentTime = Math.min(0.1, (video.duration || 0) / 2);
      } catch (e) {
        finish(null);
      }
    });
    video.addEventListener("seeked", () => {
      try {
        const w = video.videoWidth;
        const h = video.videoHeight;
        if (!w || !h) return finish(null);
        const scale = Math.min(1, 480 / Math.max(w, h));
        const canvas = document.createElement("canvas");
        canvas.width = Math.max(1, Math.round(w * scale));
        canvas.height = Math.max(1, Math.round(h * scale));
        canvas.getContext("2d").drawImage(video, 0, 0, canvas.width, canvas.height);
        finish({ url: canvas.toDataURL("image/jpeg", 0.8), width: w, height: h, duration: video.duration });
      } catch (e) {
        finish(null);
      }
    });
    video.src = objectUrl;
  });
}

// ---------------------------------------------------------------------------
// Per-node setup
// ---------------------------------------------------------------------------

function dragHasFile(dt) {
  if (!dt || !dt.types) return false;
  const types = Array.from(dt.types);
  return types.includes("Files") || types.includes("text/uri-list");
}

async function fileFromDataTransfer(dt) {
  if (!dt) return null;
  if (dt.files && dt.files.length) return dt.files[0];
  // An image dragged out of the page itself (preview, queue…) arrives as a URL.
  const uri = (dt.getData("text/uri-list") || "").split(/\r?\n/).find((l) => l && !l.startsWith("#"));
  if (!uri) return null;
  const response = await fetch(uri);
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  const blob = await response.blob();
  let name = "";
  try {
    const url = new URL(uri, location.href);
    name = url.searchParams.get("filename") || decodeURIComponent(url.pathname.split("/").pop() || "");
  } catch (e) { /* keep empty */ }
  return new File([blob], name || "dropped", { type: blob.type });
}

function setupViewer(node) {
  if (!node.addDOMWidget || node._mdv) return;
  injectCSS();

  const state = { token: 0, objectUrl: null };

  // The host takes whatever height the node gives it; the viewer is laid out
  // absolutely inside, so long content scrolls instead of stretching the node
  // (the Nodes 2.0 renderer sizes a node from its widgets' content height).
  const host = el("div", "mdv-host");
  const root = el("div", "mdv-root");
  host.appendChild(root);
  const bar = el("div", "mdv-bar");
  const loadBtn = el("button", "mdv-btn", t("load"));
  loadBtn.type = "button";
  const nameEl = el("span", "mdv-name", "");
  const clearBtn = el("button", "mdv-btn", t("clear"));
  clearBtn.type = "button";
  clearBtn.style.display = "none";
  bar.appendChild(loadBtn);
  bar.appendChild(nameEl);
  bar.appendChild(clearBtn);

  const body = el("div", "mdv-body");
  body.tabIndex = -1;
  root.appendChild(bar);
  root.appendChild(body);

  const picker = document.createElement("input");
  picker.type = "file";
  picker.accept = "image/*,video/*,.png,.jpg,.jpeg,.webp,.gif,.avif,.mp4,.mov,.m4v,.webm,.mkv";
  picker.style.display = "none";
  root.appendChild(picker);

  const releaseUrl = () => {
    if (state.objectUrl) {
      try { URL.revokeObjectURL(state.objectUrl); } catch (e) { /* ignore */ }
      state.objectUrl = null;
    }
  };

  const showHint = (message, isError) => {
    body.textContent = "";
    const hint = el("div", "mdv-hint");
    hint.appendChild(el("div", "mdv-hint-main" + (isError ? " mdv-warn" : ""), message ?? t("hint")));
    if (!message) hint.appendChild(el("div", "mdv-hint-sub", t("hintSub")));
    body.appendChild(hint);
  };

  const clear = () => {
    state.token++;
    releaseUrl();
    nameEl.textContent = "";
    nameEl.title = "";
    clearBtn.style.display = "none";
    showHint();
  };

  const render = (file, meta, report) => {
    body.textContent = "";
    body.scrollTop = 0;

    // --- thumbnail + file facts ---
    const head = el("div", "mdv-head");
    const thumb = el("div", "mdv-thumb");
    const facts = el("div", "mdv-facts");
    const fillFacts = () => {
      facts.textContent = "";
      for (const [k, v] of fileFacts(meta, file)) {
        facts.appendChild(el("span", "mdv-k", k));
        facts.appendChild(el("span", "mdv-v", v));
      }
    };
    fillFacts();
    const placeholder = (icon) => {
      thumb.textContent = "";
      thumb.appendChild(el("div", "mdv-noimg", icon));
      thumb.style.cursor = "default";
    };
    const addBadge = (text) => thumb.appendChild(el("span", "mdv-badge", text));
    const token = state.token;

    if (meta.kind === "video") {
      placeholder("🎞️");
      addBadge(`▶ ${t("video")}`);
      videoPoster(state.objectUrl).then((poster) => {
        if (token !== state.token || !poster) return;
        thumb.textContent = "";
        thumb.style.cursor = "";
        const img = el("img");
        img.src = poster.url;
        img.draggable = false;
        thumb.appendChild(img);
        addBadge(`▶ ${t("video")}`);
        if (!meta.width) { meta.width = poster.width; meta.height = poster.height; }
        if (!meta.duration && isFinite(poster.duration)) meta.duration = poster.duration;
        fillFacts();
      });
    } else {
      const img = el("img");
      img.draggable = false;
      img.addEventListener("load", () => {
        if (token !== state.token) return;
        if (!meta.width && img.naturalWidth) {
          meta.width = img.naturalWidth;
          meta.height = img.naturalHeight;
          fillFacts();
        }
      });
      img.addEventListener("error", () => {
        if (token === state.token) placeholder("🖼️");
      });
      img.src = state.objectUrl;
      thumb.appendChild(img);
      if (meta.animated) {
        addBadge(`▶ ${t("animated")}${meta.frames ? ` · ${meta.frames}f` : ""}`);
      }
    }
    thumb.addEventListener("click", () => {
      if (thumb.querySelector("img")) head.classList.toggle("mdv-zoom");
    });
    head.appendChild(thumb);
    head.appendChild(facts);
    body.appendChild(head);

    for (const w of meta.warnings) body.appendChild(el("div", "mdv-warn", `⚠ ${w}`));

    // --- summary ---
    const summary = section(t("summary"), report ? report.source : "", (box) => {
      if (!report) {
        box.appendChild(el("div", "mdv-note", meta.entries.length ? t("noReport") : t("noMeta")));
        return;
      }
      const sub = (title, copyGetter) => {
        const h = el("div", "mdv-sub");
        h.appendChild(el("span", "", title));
        if (copyGetter) h.appendChild(copyButton(copyGetter, undefined, undefined, true));
        box.appendChild(h);
      };
      if (report.model.length) { sub(t("model")); box.appendChild(gridRows(report.model)); }
      if (report.sampling.length) { sub(t("sampling")); box.appendChild(gridRows(report.sampling)); }
      if (report.loras.length) {
        const lines = report.loras.map(loraLine);
        sub(t("lora"), () => lines.join("\n"));
        box.appendChild(el("pre", "mdv-text mdv-prose", lines.join("\n")));
      }
      sub(t("positive"), () => report.positive);
      box.appendChild(el("pre", "mdv-text mdv-prose", report.positive || t("empty")));
      sub(t("negative"), () => report.negative);
      box.appendChild(el("pre", "mdv-text mdv-prose", report.negative || t("empty")));
      if (report.other.length) { sub(t("other")); box.appendChild(gridRows(report.other)); }
    }, true);
    summary.summary.appendChild(copyButton(() => reportToText(meta, file, report), t("copyAll"), undefined, true));
    body.appendChild(summary.details);

    // --- raw entries ---
    if (meta.entries.length) {
      const title = el("div", "mdv-sub", `${t("metadata")} (${meta.entries.length})`);
      body.appendChild(title);
    }
    const openFirst = !report && meta.entries.length === 1;
    for (const entry of meta.entries) {
      const json = tryParseJson(entry.value);
      const tag = `${entry.source} · ${json !== undefined ? "JSON · " : ""}${entry.value.length.toLocaleString()} ${t("chars")}`;
      const sec = section(entry.key, tag, (box) => {
        if (json !== undefined) renderJsonEntry(box, json);
        else renderTextEntry(box, entry);
      }, openFirst);
      sec.summary.appendChild(copyButton(
        () => (json !== undefined ? JSON.stringify(json, null, 2) : entry.value),
        undefined, json !== undefined ? t("copyJson") : undefined, true));
      body.appendChild(sec.details);
    }
  };

  // opts.label replaces the file name in the bar; opts.warnings are shown
  // above the summary (both used for a graph-run result).
  const load = async (file, opts) => {
    if (!file) return;
    const token = ++state.token;
    releaseUrl();
    const label = (opts && opts.label) || file.name || "";
    nameEl.textContent = label;
    nameEl.title = label;
    clearBtn.style.display = "";
    showHint(t("reading"));
    try {
      const meta = await readMetadata(file);
      if (token !== state.token) return;
      if (opts && opts.warnings) meta.warnings.push(...opts.warnings);
      const report = buildReport(meta);
      state.objectUrl = URL.createObjectURL(file);
      render(file, meta, report);
    } catch (e) {
      if (token !== state.token) return;
      console.error("[MetadataViewer_F]", e);
      showHint(`${t("failed")}\n${e && e.message ? e.message : e}`, true);
    }
  };

  // A graph run finished: fetch the temp PNG the backend wrote and show it.
  // `info` is one entry of the node's `mdv_result` ui payload.
  const loadResult = async (info) => {
    if (!info || !info.filename) return;
    const token = ++state.token;
    try {
      const query = new URLSearchParams({
        filename: info.filename,
        subfolder: info.subfolder || "",
        type: info.type || "temp",
      });
      const response = await api.fetchApi(`/view?${query}`, { cache: "no-store" });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const blob = await response.blob();
      if (token !== state.token) return; // something newer was loaded meanwhile
      const file = new File([blob], info.filename, { type: blob.type || "image/png" });
      const batch = Number(info.batch) > 1 ? ` [1/${info.batch}]` : "";
      await load(file, {
        label: `⚡ ${t("fromGraph")}${batch} · ${info.filename}`,
        warnings: info.metadata_disabled ? [t("metaDisabled")] : null,
      });
    } catch (e) {
      if (token !== state.token) return;
      console.error("[MetadataViewer_F]", e);
      showHint(`${t("failed")}\n${e && e.message ? e.message : e}`, true);
    }
  };

  const loadFromDataTransfer = async (dt) => {
    try {
      await load(await fileFromDataTransfer(dt));
    } catch (e) {
      console.error("[MetadataViewer_F]", e);
      showHint(`${t("failed")}\n${e && e.message ? e.message : e}`, true);
    }
  };

  // --- events ---
  loadBtn.addEventListener("click", () => {
    loadBtn.textContent = t("load");
    picker.value = "";
    picker.click();
  });
  picker.addEventListener("change", () => {
    if (picker.files && picker.files[0]) load(picker.files[0]);
  });
  clearBtn.addEventListener("click", clear);

  // Dropping on the widget: handled here and kept away from ComfyUI's own
  // "load the workflow from this file" drop handler.
  root.addEventListener("dragover", (e) => {
    if (!dragHasFile(e.dataTransfer)) return;
    e.preventDefault();
    e.stopPropagation();
    try { e.dataTransfer.dropEffect = "copy"; } catch (err) { /* ignore */ }
    root.classList.add("mdv-over");
  });
  root.addEventListener("dragleave", (e) => {
    if (!root.contains(e.relatedTarget)) root.classList.remove("mdv-over");
  });
  root.addEventListener("drop", (e) => {
    root.classList.remove("mdv-over");
    if (!dragHasFile(e.dataTransfer)) return;
    e.preventDefault();
    e.stopPropagation();
    loadFromDataTransfer(e.dataTransfer);
  });

  // Let text be selected / copied instead of dragging the node or opening the
  // canvas menu.
  for (const type of ["pointerdown", "mousedown", "contextmenu", "dblclick"]) {
    body.addEventListener(type, (e) => e.stopPropagation());
  }
  body.addEventListener("keydown", (e) => {
    if (!(e.ctrlKey || e.metaKey)) return;
    const key = e.key.toLowerCase();
    if (key === "a") {
      e.preventDefault();
      e.stopPropagation();
      const range = document.createRange();
      range.selectNodeContents(body);
      const sel = window.getSelection();
      sel.removeAllRanges();
      sel.addRange(range);
    } else if (key === "c") {
      e.stopPropagation();
    }
  });
  body.addEventListener("copy", (e) => e.stopPropagation());

  const widget = node.addDOMWidget("metadata_viewer", "mdv_viewer", host, {
    serialize: false,
    hideOnZoom: false,
    getMinHeight: () => 220,
    getValue: () => "",
    setValue: () => {},
  });
  widget.serialize = false;

  node._mdv = {
    load,
    loadResult,
    loadFromDataTransfer,
    clear,
    cleanup() {
      state.token++;
      releaseUrl();
      body.textContent = "";
    },
  };

  showHint();
  const w = Math.max(node.size?.[0] || 0, 420);
  const h = Math.max(node.size?.[1] || 0, 520);
  node.setSize?.([w, h]);
}

// ---------------------------------------------------------------------------
// Wheel: scroll the viewer instead of zooming the canvas
// ---------------------------------------------------------------------------

// ComfyUI decides between "zoom the canvas" and "leave it alone" before the
// event reaches an HTML overlay, so the scroll is done here, in the capture
// phase, for whichever scrollable box under the cursor can still move.
function installWheelHook() {
  if (window.__mdvWheelHooked) return;
  window.__mdvWheelHooked = true;
  document.addEventListener("wheel", (event) => {
    const target = event.target;
    if (!target || !target.closest) return;
    const bodyEl = target.closest(".mdv-body");
    if (!bodyEl || event.ctrlKey || event.metaKey) return;
    let dy = event.deltaY || 0;
    if (event.deltaMode === 1) dy *= 16;
    else if (event.deltaMode === 2) dy *= bodyEl.clientHeight;
    let cur = target;
    while (cur && cur !== bodyEl.parentElement) {
      if (cur.scrollHeight > cur.clientHeight + 1
        && (cur === bodyEl || cur.classList.contains("mdv-text") || cur.classList.contains("mdv-s"))) {
        const canMove = dy < 0 ? cur.scrollTop > 0 : cur.scrollTop + cur.clientHeight < cur.scrollHeight - 1;
        if (canMove) {
          cur.scrollTop += dy;
          break;
        }
      }
      cur = cur.parentElement;
    }
    event.preventDefault();
    event.stopPropagation();
    if (event.stopImmediatePropagation) event.stopImmediatePropagation();
  }, { capture: true, passive: false });
}

// ---------------------------------------------------------------------------
// Extension
// ---------------------------------------------------------------------------

app.registerExtension({
  name: "idfa.MetadataViewerF",

  setup() {
    installWheelHook();
  },

  async beforeRegisterNodeDef(nodeType, nodeData) {
    if (nodeData.name !== NODE_NAME) return;

    const onNodeCreated = nodeType.prototype.onNodeCreated;
    nodeType.prototype.onNodeCreated = function () {
      const result = onNodeCreated?.apply(this, arguments);
      try {
        installWheelHook();
        setupViewer(this);
      } catch (e) {
        console.error("[MetadataViewer_F] setup failed:", e);
      }
      return result;
    };

    // Drops that land on the node outside the widget (title bar, margins).
    nodeType.prototype.onDragOver = function (e) {
      return dragHasFile(e?.dataTransfer);
    };
    nodeType.prototype.onDragDrop = function (e) {
      if (!this._mdv || !dragHasFile(e?.dataTransfer)) return false;
      this._mdv.loadFromDataTransfer(e.dataTransfer);
      return true;
    };

    // Graph run with the image input wired (an unwired run reports nothing).
    const onExecuted = nodeType.prototype.onExecuted;
    nodeType.prototype.onExecuted = function (message) {
      const result = onExecuted?.apply(this, arguments);
      try {
        const list = message?.mdv_result;
        const info = Array.isArray(list) ? list[0] : null;
        if (info) this._mdv?.loadResult?.(info);
      } catch (e) {
        console.error("[MetadataViewer_F] onExecuted failed:", e);
      }
      return result;
    };

    const onRemoved = nodeType.prototype.onRemoved;
    nodeType.prototype.onRemoved = function () {
      try {
        this._mdv?.cleanup?.();
      } catch (e) {
        /* ignore */
      }
      return onRemoved?.apply(this, arguments);
    };
  },
});
