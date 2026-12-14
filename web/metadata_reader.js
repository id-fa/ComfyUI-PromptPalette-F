// Metadata Viewer-F — file parsing + report building (pure logic, no DOM, no
// ComfyUI imports). Used by metadata_viewer.js; kept separate so it can be run
// under plain Node for testing.
//
// Everything is read in the browser from the dropped File: nothing is uploaded
// and the graph is never executed.
//
// Supported containers
//   images: PNG / APNG (tEXt, zTXt, iTXt, eXIf), JPEG (EXIF, XMP, COM),
//           WebP (EXIF, XMP, animation), GIF (comments, frames)
//   video : MP4 / MOV (iTunes-style and mdta key/value metadata),
//           WebM / MKV (Info, Tracks, Tags)

const MAX_IMAGE_BYTES = 256 * 1024 * 1024;
const MAX_BOX_BYTES = 128 * 1024 * 1024;

// ---------------------------------------------------------------------------
// Byte helpers
// ---------------------------------------------------------------------------

async function readRange(file, start, length) {
  const end = Math.min(file.size, start + length);
  if (start >= end) return new Uint8Array(0);
  return new Uint8Array(await file.slice(start, end).arrayBuffer());
}

function latin1(u8, start = 0, end = u8.length) {
  let out = "";
  for (let i = start; i < end; i += 8192) {
    out += String.fromCharCode.apply(null, u8.subarray(i, Math.min(end, i + 8192)));
  }
  return out;
}

// Strict UTF-8 first (most tools write UTF-8 even where the spec says Latin-1),
// Latin-1 when the bytes are not valid UTF-8.
function decodeText(u8) {
  try {
    return new TextDecoder("utf-8", { fatal: true }).decode(u8);
  } catch (e) {
    return latin1(u8);
  }
}

function stripNul(s) {
  return s.replace(/\u0000+$/g, "");
}

function u16be(u8, o) { return (u8[o] << 8) | u8[o + 1]; }
function u32be(u8, o) { return u8[o] * 16777216 + (u8[o + 1] << 16) + (u8[o + 2] << 8) + u8[o + 3]; }
function u16le(u8, o) { return u8[o] | (u8[o + 1] << 8); }
function u24le(u8, o) { return u8[o] | (u8[o + 1] << 8) | (u8[o + 2] << 16); }
function u32le(u8, o) { return u8[o] + (u8[o + 1] << 8) + (u8[o + 2] << 16) + u8[o + 3] * 16777216; }
function u64be(u8, o) { return u32be(u8, o) * 4294967296 + u32be(u8, o + 4); }

function indexOfByte(u8, value, from, to = u8.length) {
  for (let i = from; i < to; i++) if (u8[i] === value) return i;
  return -1;
}

function startsWithAscii(u8, offset, text) {
  if (offset + text.length > u8.length) return false;
  for (let i = 0; i < text.length; i++) {
    if (u8[offset + i] !== text.charCodeAt(i)) return false;
  }
  return true;
}

async function inflate(u8) {
  if (typeof DecompressionStream === "undefined") {
    throw new Error("DecompressionStream is not available");
  }
  const stream = new Blob([u8]).stream().pipeThrough(new DecompressionStream("deflate"));
  return new Uint8Array(await new Response(stream).arrayBuffer());
}

export function formatBytes(n) {
  if (!(n >= 0)) return "";
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  if (n < 1024 * 1024 * 1024) return `${(n / 1024 / 1024).toFixed(2)} MB`;
  return `${(n / 1024 / 1024 / 1024).toFixed(2)} GB`;
}

export function formatDuration(sec) {
  if (!(sec >= 0) || !isFinite(sec)) return "";
  if (sec < 60) return `${trimNum(sec, 2)} s`;
  const h = Math.floor(sec / 3600);
  const m = Math.floor((sec % 3600) / 60);
  const s = sec - h * 3600 - m * 60;
  const ss = (s < 10 ? "0" : "") + s.toFixed(1);
  return h > 0 ? `${h}:${String(m).padStart(2, "0")}:${ss}` : `${m}:${ss}`;
}

function trimNum(n, digits = 3) {
  if (typeof n !== "number" || !isFinite(n)) return String(n);
  return String(parseFloat(n.toFixed(digits)));
}

// ---------------------------------------------------------------------------
// Result container
// ---------------------------------------------------------------------------

function newResult() {
  return {
    kind: "unknown",   // "image" | "video" | "unknown"
    format: "",
    width: 0,
    height: 0,
    animated: false,
    frames: 0,
    duration: 0,       // seconds (video / animation), 0 = unknown
    info: [],          // [label, value] facts about the file itself
    entries: [],       // { source, key, value } raw metadata texts
    warnings: [],
  };
}

function addEntry(result, source, key, value) {
  if (value === undefined || value === null) return;
  const text = typeof value === "string" ? stripNul(value) : String(value);
  if (text.trim() === "") return;
  result.entries.push({ source, key: String(key), value: text });
}

// ---------------------------------------------------------------------------
// TIFF / EXIF
// ---------------------------------------------------------------------------

const TIFF_TAGS = {
  0x010d: "DocumentName",
  0x010e: "ImageDescription",
  0x010f: "Make",
  0x0110: "Model",
  0x0131: "Software",
  0x0132: "DateTime",
  0x013b: "Artist",
  0x8298: "Copyright",
  0x9c9b: "XPTitle",
  0x9c9c: "XPComment",
  0x9c9d: "XPAuthor",
  0x9c9e: "XPKeywords",
  0x9c9f: "XPSubject",
};
const EXIF_TAGS = {
  0x829a: "ExposureTime",
  0x829d: "FNumber",
  0x8827: "ISO",
  0x9003: "DateTimeOriginal",
  0x9004: "DateTimeDigitized",
  0x920a: "FocalLength",
  0x9286: "UserComment",
  0xa433: "LensMake",
  0xa434: "LensModel",
};
const TIFF_TYPE_SIZE = { 1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 6: 1, 7: 1, 8: 2, 9: 4, 10: 8, 11: 4, 12: 8 };

function decodeUtf16(u8, littleEndian) {
  try {
    return new TextDecoder(littleEndian ? "utf-16le" : "utf-16be").decode(u8);
  } catch (e) {
    let out = "";
    for (let i = 0; i + 1 < u8.length; i += 2) {
      out += String.fromCharCode(littleEndian ? u16le(u8, i) : u16be(u8, i));
    }
    return out;
  }
}

// EXIF UserComment: 8-byte character-code header, then the text.
export function decodeUserComment(u8, tiffLittleEndian) {
  if (u8.length < 8) return decodeText(u8);
  const code = latin1(u8, 0, 8);
  const body = u8.subarray(8);
  if (code.startsWith("UNICODE")) {
    // The byte order is not reliable in practice (piexif always writes
    // big-endian, others follow the TIFF order), so look at where the zero
    // bytes of ASCII-range characters sit.
    let evenZero = 0;
    let oddZero = 0;
    for (let i = 0; i + 1 < body.length; i += 2) {
      if (body[i] === 0) evenZero++;
      if (body[i + 1] === 0) oddZero++;
    }
    const pairs = Math.max(1, body.length >> 1);
    if (evenZero + oddZero < pairs * 0.05) {
      // Hardly any zero bytes: some writers put UTF-8 after the header.
      try {
        return stripNul(new TextDecoder("utf-8", { fatal: true }).decode(body));
      } catch (e) { /* fall through to UTF-16 */ }
    }
    let little;
    if (evenZero !== oddZero) little = oddZero > evenZero;
    else little = !!tiffLittleEndian && evenZero > 0 ? tiffLittleEndian : false;
    return stripNul(decodeUtf16(body, little));
  }
  if (code.startsWith("ASCII")) return stripNul(decodeText(body));
  if (code.startsWith("JIS")) {
    try {
      return stripNul(new TextDecoder("shift_jis").decode(body));
    } catch (e) {
      return stripNul(decodeText(body));
    }
  }
  // Undefined code (8 NULs) or no header at all.
  const allZero = u8.subarray(0, 8).every((b) => b === 0);
  return stripNul(decodeText(allZero ? body : u8));
}

function parseTiff(u8, result, source) {
  if (u8.length < 8) return;
  const little = u8[0] === 0x49 && u8[1] === 0x49;
  const big = u8[0] === 0x4d && u8[1] === 0x4d;
  if (!little && !big) return;
  const r16 = (o) => (little ? u16le(u8, o) : u16be(u8, o));
  const r32 = (o) => (little ? u32le(u8, o) : u32be(u8, o));
  if (r16(2) !== 42) return;

  const seen = new Set();
  const readIfd = (offset, names, isExif) => {
    if (!offset || seen.has(offset) || offset + 2 > u8.length) return;
    seen.add(offset);
    const count = r16(offset);
    for (let i = 0; i < count; i++) {
      const e = offset + 2 + i * 12;
      if (e + 12 > u8.length) return;
      const tag = r16(e);
      const type = r16(e + 2);
      const n = r32(e + 4);
      const size = (TIFF_TYPE_SIZE[type] || 1) * n;
      const at = size <= 4 ? e + 8 : r32(e + 8);
      if (at + size > u8.length) continue;

      if (tag === 0x8769) { readIfd(r32(e + 8), EXIF_TAGS, true); continue; }
      if (tag === 0x8825 || tag === 0xa005) continue; // GPS / interop: not shown

      const name = names[tag];
      const data = u8.subarray(at, at + size);
      if (tag === 0x9286) {
        addEntry(result, source, "UserComment", decodeUserComment(data, little));
      } else if (tag >= 0x9c9b && tag <= 0x9c9f && !isExif) {
        addEntry(result, source, name, stripNul(decodeUtf16(data, true)));
      } else if (type === 2) {
        // Every ASCII tag of IFD0 is shown: ComfyUI stores "prompt:{…}" /
        // "workflow:{…}" in Model / Make and counts down from there.
        if (name || !isExif) {
          addEntry(result, source, name || `Tag 0x${tag.toString(16).padStart(4, "0")}`,
            stripNul(decodeText(data)));
        }
      } else if (name && (type === 5 || type === 10) && n >= 1) {
        const num = r32(at);
        const den = r32(at + 4);
        if (den) {
          const v = num / den;
          let text = trimNum(v, 4);
          if (tag === 0x829a && v > 0 && v < 1) text = `1/${Math.round(1 / v)} s`;
          else if (tag === 0x829d) text = `f/${trimNum(v, 1)}`;
          else if (tag === 0x920a) text = `${trimNum(v, 1)} mm`;
          addEntry(result, source, name, text);
        }
      } else if (name && (type === 3 || type === 4) && n >= 1) {
        addEntry(result, source, name, String(type === 3 ? r16(at) : r32(at)));
      }
    }
  };
  readIfd(r32(4), TIFF_TAGS, false);
}

// ---------------------------------------------------------------------------
// PNG
// ---------------------------------------------------------------------------

const PNG_COLOR_TYPES = { 0: "Grayscale", 2: "RGB", 3: "Indexed", 4: "Grayscale + alpha", 6: "RGBA" };

async function parsePng(u8, result) {
  result.kind = "image";
  result.format = "PNG";
  let o = 8;
  while (o + 8 <= u8.length) {
    const len = u32be(u8, o);
    const type = latin1(u8, o + 4, o + 8);
    const start = o + 8;
    const end = start + len;
    if (end > u8.length) {
      result.warnings.push(`PNG chunk "${type}" is truncated`);
      break;
    }
    const data = u8.subarray(start, end);
    if (type === "IHDR" && len >= 13) {
      result.width = u32be(data, 0);
      result.height = u32be(data, 4);
      const ct = PNG_COLOR_TYPES[data[9]] || `type ${data[9]}`;
      result.info.push(["Color", `${ct}, ${data[8]}-bit`]);
    } else if (type === "acTL" && len >= 8) {
      result.animated = true;
      result.format = "APNG";
      result.frames = u32be(data, 0);
      const plays = u32be(data, 4);
      result.info.push(["Loop", plays === 0 ? "infinite" : String(plays)]);
    } else if (type === "tEXt") {
      const z = indexOfByte(data, 0, 0);
      if (z > 0) addEntry(result, "PNG tEXt", latin1(data, 0, z), decodeText(data.subarray(z + 1)));
    } else if (type === "zTXt") {
      const z = indexOfByte(data, 0, 0);
      if (z > 0) {
        const key = latin1(data, 0, z);
        try {
          addEntry(result, "PNG zTXt", key, decodeText(await inflate(data.subarray(z + 2))));
        } catch (e) {
          result.warnings.push(`zTXt "${key}": ${e.message || e}`);
        }
      }
    } else if (type === "iTXt") {
      const z = indexOfByte(data, 0, 0);
      if (z > 0 && z + 3 <= data.length) {
        const key = latin1(data, 0, z);
        const compressed = data[z + 1] === 1;
        const langEnd = indexOfByte(data, 0, z + 3);
        const transEnd = langEnd < 0 ? -1 : indexOfByte(data, 0, langEnd + 1);
        if (transEnd >= 0) {
          let body = data.subarray(transEnd + 1);
          try {
            if (compressed) body = await inflate(body);
            addEntry(result, "PNG iTXt", key, decodeText(body));
          } catch (e) {
            result.warnings.push(`iTXt "${key}": ${e.message || e}`);
          }
        }
      }
    } else if (type === "eXIf") {
      parseTiff(data, result, "EXIF");
    } else if (type === "IEND") {
      break;
    }
    o = end + 4; // skip CRC
  }
}

// ---------------------------------------------------------------------------
// JPEG
// ---------------------------------------------------------------------------

const XMP_HEADER = "http://ns.adobe.com/xap/1.0/\u0000";

function parseJpeg(u8, result) {
  result.kind = "image";
  result.format = "JPEG";
  let o = 2;
  while (o + 4 <= u8.length) {
    if (u8[o] !== 0xff) { o++; continue; }
    let marker = u8[o + 1];
    while (marker === 0xff && o + 2 < u8.length) { o++; marker = u8[o + 1]; }
    o += 2;
    if (marker === 0xd8 || marker === 0x01 || (marker >= 0xd0 && marker <= 0xd7)) continue;
    if (marker === 0xd9 || marker === 0xda) break; // EOI / start of scan
    if (o + 2 > u8.length) break;
    const len = u16be(u8, o);
    const start = o + 2;
    const end = o + len;
    if (len < 2 || end > u8.length) break;
    const data = u8.subarray(start, end);
    if (marker === 0xe1) {
      if (startsWithAscii(data, 0, "Exif\u0000\u0000")) parseTiff(data.subarray(6), result, "EXIF");
      else if (startsWithAscii(data, 0, XMP_HEADER)) {
        addEntry(result, "XMP", "XMP", decodeText(data.subarray(XMP_HEADER.length)));
      }
    } else if (marker === 0xfe) {
      addEntry(result, "JPEG COM", "Comment", decodeText(data));
    } else if (marker >= 0xc0 && marker <= 0xcf && marker !== 0xc4 && marker !== 0xc8 && marker !== 0xcc) {
      if (data.length >= 5) {
        result.height = u16be(data, 1);
        result.width = u16be(data, 3);
        if (marker === 0xc2) result.info.push(["Encoding", "Progressive"]);
      }
    }
    o = end;
  }
}

// ---------------------------------------------------------------------------
// WebP
// ---------------------------------------------------------------------------

function parseWebp(u8, result) {
  result.kind = "image";
  result.format = "WebP";
  let o = 12;
  let frames = 0;
  let durationMs = 0;
  while (o + 8 <= u8.length) {
    const id = latin1(u8, o, o + 4);
    const len = u32le(u8, o + 4);
    const start = o + 8;
    const end = Math.min(u8.length, start + len);
    const data = u8.subarray(start, end);
    if (id === "VP8X" && data.length >= 10) {
      if (data[0] & 0x02) result.animated = true;
      result.width = 1 + u24le(data, 4);
      result.height = 1 + u24le(data, 7);
    } else if (id === "VP8 " && data.length >= 10 && !result.width) {
      result.width = u16le(data, 6) & 0x3fff;
      result.height = u16le(data, 8) & 0x3fff;
      result.info.push(["Encoding", "Lossy"]);
    } else if (id === "VP8L" && data.length >= 5 && !result.width) {
      const bits = u32le(data, 1);
      result.width = 1 + (bits & 0x3fff);
      result.height = 1 + ((bits >>> 14) & 0x3fff);
      result.info.push(["Encoding", "Lossless"]);
    } else if (id === "ANIM" && data.length >= 6) {
      const loops = u16le(data, 4);
      result.info.push(["Loop", loops === 0 ? "infinite" : String(loops)]);
    } else if (id === "ANMF" && data.length >= 16) {
      frames++;
      durationMs += u24le(data, 12);
    } else if (id === "EXIF") {
      const body = startsWithAscii(data, 0, "Exif\u0000\u0000") ? data.subarray(6) : data;
      parseTiff(body, result, "EXIF");
    } else if (id === "XMP ") {
      addEntry(result, "XMP", "XMP", decodeText(data));
    }
    o = start + len + (len & 1);
  }
  if (frames > 0) {
    result.animated = true;
    result.frames = frames;
    result.duration = durationMs / 1000;
  }
}

// ---------------------------------------------------------------------------
// GIF
// ---------------------------------------------------------------------------

function parseGif(u8, result) {
  result.kind = "image";
  result.format = "GIF";
  if (u8.length < 13) return;
  result.width = u16le(u8, 6);
  result.height = u16le(u8, 8);
  let o = 13;
  if (u8[10] & 0x80) o += 3 * (1 << ((u8[10] & 7) + 1));
  let frames = 0;
  let delay = 0;
  const skipSubBlocks = (at) => {
    while (at < u8.length && u8[at] !== 0) at += u8[at] + 1;
    return at + 1;
  };
  const readSubBlocks = (at) => {
    const parts = [];
    while (at < u8.length && u8[at] !== 0) {
      parts.push(u8.subarray(at + 1, Math.min(u8.length, at + 1 + u8[at])));
      at += u8[at] + 1;
    }
    let total = 0;
    for (const p of parts) total += p.length;
    const out = new Uint8Array(total);
    let w = 0;
    for (const p of parts) { out.set(p, w); w += p.length; }
    return { bytes: out, next: at + 1 };
  };
  while (o < u8.length) {
    const b = u8[o];
    if (b === 0x3b) break;
    if (b === 0x2c) {
      frames++;
      if (o + 10 > u8.length) break;
      const packed = u8[o + 9];
      o += 10;
      if (packed & 0x80) o += 3 * (1 << ((packed & 7) + 1));
      o = skipSubBlocks(o + 1); // LZW minimum code size, then image data
    } else if (b === 0x21) {
      const label = u8[o + 1];
      if (label === 0xf9 && o + 6 < u8.length) {
        delay += u16le(u8, o + 4);
        o = skipSubBlocks(o + 2);
      } else if (label === 0xfe) {
        const r = readSubBlocks(o + 2);
        addEntry(result, "GIF comment", "Comment", decodeText(r.bytes));
        o = r.next;
      } else if (label === 0xff && o + 14 <= u8.length) {
        const app = latin1(u8, o + 3, o + 14);
        const r = readSubBlocks(o + 14);
        if (app.startsWith("NETSCAPE") && r.bytes.length >= 3) {
          const loops = u16le(r.bytes, 1);
          result.info.push(["Loop", loops === 0 ? "infinite" : String(loops)]);
        }
        o = r.next;
      } else {
        o = skipSubBlocks(o + 2);
      }
    } else {
      break; // not a block we know: stop instead of guessing
    }
  }
  result.frames = frames;
  if (frames > 1) {
    result.animated = true;
    result.duration = delay / 100;
  }
}

// ---------------------------------------------------------------------------
// MP4 / MOV (ISO base media)
// ---------------------------------------------------------------------------

const ILST_NAMES = {
  "©nam": "title", "©cmt": "comment", "©too": "encoder", "©ART": "artist",
  "©day": "date", "©des": "description", "©gen": "genre", "©alb": "album",
  "©wrt": "composer", "©swr": "software", "©inf": "information",
  desc: "description", ldes: "long description", cprt: "copyright", aART: "album artist",
};
const MP4_CONTAINERS = new Set(["trak", "mdia", "minf", "stbl", "udta", "edts"]);

function* isoBoxes(u8, start, end) {
  let o = start;
  while (o + 8 <= end) {
    let size = u32be(u8, o);
    const type = latin1(u8, o + 4, o + 8);
    let header = 8;
    if (size === 1) {
      if (o + 16 > end) return;
      size = u64be(u8, o + 8);
      header = 16;
    } else if (size === 0) {
      size = end - o;
    }
    if (size < header || o + size > end) return;
    yield { type, start: o + header, end: o + size };
    o += size;
  }
}

function ilstValue(u8, start, end) {
  for (const box of isoBoxes(u8, start, end)) {
    if (box.type !== "data" || box.end - box.start < 8) continue;
    const kind = u32be(u8, box.start) & 0xffffff;
    const body = u8.subarray(box.start + 8, box.end);
    if (kind === 1 || kind === 0) return decodeText(body);
    if (kind === 2) return decodeUtf16(body, false);
    if (kind === 21 || kind === 22) {
      let v = 0;
      for (const b of body) v = v * 256 + b;
      return String(v);
    }
    return `(binary, ${body.length} bytes)`;
  }
  return undefined;
}

function parseIsoMeta(u8, start, end, result) {
  // "meta" is a full box (4 bytes of version/flags) in ISO files but a plain
  // container in QuickTime files — look at what follows to tell.
  let s = start;
  if (s + 8 <= end) {
    const t = latin1(u8, s + 4, s + 8);
    if (!/^[A-Za-z0-9© ]{4}$/.test(t) || u32be(u8, s) === 0) s += 4;
  }
  const keys = [];
  let ilst = null;
  for (const box of isoBoxes(u8, s, end)) {
    if (box.type === "keys") {
      let o = box.start + 8;
      const count = u32be(u8, box.start + 4);
      for (let i = 0; i < count && o + 8 <= box.end; i++) {
        const size = u32be(u8, o);
        if (size < 8 || o + size > box.end) break;
        keys.push(decodeText(u8.subarray(o + 8, o + size)));
        o += size;
      }
    } else if (box.type === "ilst") {
      ilst = box;
    }
  }
  if (!ilst) return;
  for (const item of isoBoxes(u8, ilst.start, ilst.end)) {
    let name;
    const index = u32be(u8, item.start - 4);
    if (keys.length && index >= 1 && index <= keys.length) {
      name = keys[index - 1];
    } else if (item.type === "----") {
      for (const sub of isoBoxes(u8, item.start, item.end)) {
        if (sub.type === "name") name = decodeText(u8.subarray(sub.start + 4, sub.end));
      }
    } else {
      name = ILST_NAMES[item.type] || item.type;
    }
    const value = ilstValue(u8, item.start, item.end);
    if (name && value !== undefined) addEntry(result, "MP4 metadata", name, value);
  }
}

function parseIsoTrack(u8, start, end, track) {
  for (const box of isoBoxes(u8, start, end)) {
    const len = box.end - box.start;
    if (box.type === "tkhd" && len >= 8) {
      track.width = u32be(u8, box.end - 8) / 65536;
      track.height = u32be(u8, box.end - 4) / 65536;
    } else if (box.type === "mdhd" && len >= 24) {
      if (u8[box.start] === 1 && len >= 32) {
        track.timescale = u32be(u8, box.start + 20);
        track.duration = u64be(u8, box.start + 24);
      } else {
        track.timescale = u32be(u8, box.start + 12);
        track.duration = u32be(u8, box.start + 16);
      }
    } else if (box.type === "hdlr" && len >= 12) {
      track.handler = latin1(u8, box.start + 8, box.start + 12);
    } else if (box.type === "stsd" && len >= 16) {
      track.codec = latin1(u8, box.start + 12, box.start + 16).trim();
      if (len >= 44) {
        track.channels = u16be(u8, box.start + 32);
        track.sampleRate = u32be(u8, box.start + 40) / 65536;
      }
    } else if (box.type === "stsz" && len >= 12) {
      track.samples = u32be(u8, box.start + 8);
    } else if (MP4_CONTAINERS.has(box.type)) {
      parseIsoTrack(u8, box.start, box.end, track);
    }
  }
}

function parseMoov(u8, result) {
  const tracks = [];
  const walk = (start, end) => {
    for (const box of isoBoxes(u8, start, end)) {
      const len = box.end - box.start;
      if (box.type === "mvhd" && len >= 20) {
        let scale;
        let dur;
        if (u8[box.start] === 1 && len >= 32) {
          scale = u32be(u8, box.start + 20);
          dur = u64be(u8, box.start + 24);
        } else {
          scale = u32be(u8, box.start + 12);
          dur = u32be(u8, box.start + 16);
        }
        if (scale) result.duration = dur / scale;
      } else if (box.type === "trak") {
        const track = {};
        parseIsoTrack(u8, box.start, box.end, track);
        tracks.push(track);
        walk(box.start, box.end); // track-level udta / meta
      } else if (box.type === "meta") {
        parseIsoMeta(u8, box.start, box.end, result);
      } else if (box.type === "udta") {
        for (const sub of isoBoxes(u8, box.start, box.end)) {
          if (sub.type === "meta") {
            parseIsoMeta(u8, sub.start, sub.end, result);
          } else if (sub.type.charCodeAt(0) === 0xa9 && sub.end - sub.start > 4) {
            // QuickTime text atom: 16-bit length, 16-bit language, text.
            const n = u16be(u8, sub.start);
            const body = u8.subarray(sub.start + 4, Math.min(sub.end, sub.start + 4 + n));
            addEntry(result, "MOV user data", ILST_NAMES[sub.type] || sub.type, decodeText(body));
          }
        }
      }
    }
  };
  walk(0, u8.length);

  let n = 0;
  for (const t of tracks) {
    n++;
    const seconds = t.timescale ? t.duration / t.timescale : 0;
    if (t.handler === "vide") {
      if (!result.width && t.width) {
        result.width = Math.round(t.width);
        result.height = Math.round(t.height);
      }
      const parts = [t.codec || "?"];
      if (t.width) parts.push(`${Math.round(t.width)} × ${Math.round(t.height)}`);
      if (t.samples && seconds > 0) {
        parts.push(`${trimNum(t.samples / seconds, 3)} fps`);
        parts.push(`${t.samples} frames`);
        if (!result.frames) result.frames = t.samples;
      }
      result.info.push([`Video track ${n}`, parts.join(", ")]);
    } else if (t.handler === "soun") {
      const parts = [t.codec || "?"];
      if (t.sampleRate) parts.push(`${Math.round(t.sampleRate)} Hz`);
      if (t.channels) parts.push(`${t.channels} ch`);
      result.info.push([`Audio track ${n}`, parts.join(", ")]);
    } else if (t.handler) {
      result.info.push([`Track ${n}`, `${t.handler}${t.codec ? ", " + t.codec : ""}`]);
    }
  }
}

const XMP_UUID = [0xbe, 0x7a, 0xcf, 0xcb, 0x97, 0xa9, 0x42, 0xe8, 0x9c, 0x71, 0x99, 0x94, 0x91, 0xe3, 0xaf, 0xac];
const ISO_IMAGE_BRANDS = /^(avif|avis|heic|heix|hevc|mif1|msf1)/;

async function parseIsoFile(file, result) {
  result.kind = "video";
  result.format = "MP4";
  let o = 0;
  let guard = 0;
  let sawMoov = false;
  while (o + 8 <= file.size && guard++ < 4096) {
    const head = await readRange(file, o, 16);
    if (head.length < 8) break;
    let size = u32be(head, 0);
    const type = latin1(head, 4, 8);
    let header = 8;
    if (size === 1 && head.length >= 16) {
      size = u64be(head, 8);
      header = 16;
    } else if (size === 0) {
      size = file.size - o;
    }
    if (size < header) break;
    const bodyLen = size - header;
    if (type === "ftyp") {
      const body = await readRange(file, o + header, Math.min(bodyLen, 256));
      const brand = latin1(body, 0, 4).trim();
      result.info.push(["Brand", brand]);
      if (brand === "qt") result.format = "MOV";
      else if (ISO_IMAGE_BRANDS.test(brand)) {
        result.kind = "image";
        result.format = brand.startsWith("avi") ? "AVIF" : "HEIF";
        if (brand === "avis" || brand === "msf1" || brand === "hevc") result.animated = true;
      } else if (brand.startsWith("M4A")) result.format = "M4A";
    } else if (type === "moov") {
      sawMoov = true;
      if (bodyLen > MAX_BOX_BYTES) {
        result.warnings.push(`moov box is too large to read (${formatBytes(bodyLen)})`);
      } else {
        parseMoov(await readRange(file, o + header, bodyLen), result);
      }
    } else if (type === "uuid" && bodyLen > 16 && bodyLen < 8 * 1024 * 1024) {
      const body = await readRange(file, o + header, bodyLen);
      if (XMP_UUID.every((b, i) => body[i] === b)) {
        addEntry(result, "XMP", "XMP", decodeText(body.subarray(16)));
      }
    }
    o += size;
  }
  if (!sawMoov && result.kind === "video") {
    result.warnings.push("No moov box found (fragmented or truncated file?)");
  }
}

// ---------------------------------------------------------------------------
// WebM / MKV (EBML)
// ---------------------------------------------------------------------------

const EBML = {
  HEADER: 0x1a45dfa3, DOCTYPE: 0x4282, SEGMENT: 0x18538067,
  SEEKHEAD: 0x114d9b74, SEEK: 0x4dbb, SEEKID: 0x53ab, SEEKPOS: 0x53ac,
  INFO: 0x1549a966, TIMESCALE: 0x2ad7b1, DURATION: 0x4489, TITLE: 0x7ba9,
  MUXAPP: 0x4d80, WRITEAPP: 0x5741,
  TRACKS: 0x1654ae6b, TRACK: 0xae, TRACKTYPE: 0x83, CODEC: 0x86, DEFDUR: 0x23e383,
  VIDEO: 0xe0, PXW: 0xb0, PXH: 0xba, AUDIO: 0xe1, FREQ: 0xb5, CHANNELS: 0x9f,
  TAGS: 0x1254c367, TAG: 0x7373, SIMPLETAG: 0x67c8, TAGNAME: 0x45a3, TAGSTRING: 0x4487,
  CLUSTER: 0x1f43b675,
};

// Returns { id, size (-1 = unknown), header } or null.
function ebmlHeader(u8, o) {
  if (o >= u8.length) return null;
  let b = u8[o];
  let idLen = 1;
  while (idLen <= 4 && !(b & (0x80 >> (idLen - 1)))) idLen++;
  if (idLen > 4 || o + idLen >= u8.length) return null;
  let id = 0;
  for (let i = 0; i < idLen; i++) id = id * 256 + u8[o + i];
  const s = o + idLen;
  b = u8[s];
  let sizeLen = 1;
  while (sizeLen <= 8 && !(b & (0x80 >> (sizeLen - 1)))) sizeLen++;
  if (sizeLen > 8 || s + sizeLen > u8.length) return null;
  let size = b & (0xff >> sizeLen);
  let allOnes = size === (0xff >> sizeLen);
  for (let i = 1; i < sizeLen; i++) {
    if (u8[s + i] !== 0xff) allOnes = false;
    size = size * 256 + u8[s + i];
  }
  return { id, size: allOnes ? -1 : size, header: idLen + sizeLen };
}

function* ebmlChildren(u8, start, end) {
  let o = start;
  while (o < end) {
    const h = ebmlHeader(u8, o);
    if (!h || h.size < 0) return;
    const s = o + h.header;
    const e = s + h.size;
    if (e > end) return;
    yield { id: h.id, start: s, end: e };
    o = e;
  }
}

function ebmlUint(u8, start, end) {
  let v = 0;
  for (let i = start; i < end; i++) v = v * 256 + u8[i];
  return v;
}

function ebmlFloat(u8, start, end) {
  const dv = new DataView(u8.buffer, u8.byteOffset + start, end - start);
  if (end - start === 4) return dv.getFloat32(0);
  if (end - start === 8) return dv.getFloat64(0);
  return 0;
}

function ebmlString(u8, start, end) {
  return stripNul(decodeText(u8.subarray(start, end)));
}

function parseMkvInfo(u8, result) {
  let scale = 1000000;
  let duration = 0;
  for (const el of ebmlChildren(u8, 0, u8.length)) {
    if (el.id === EBML.TIMESCALE) scale = ebmlUint(u8, el.start, el.end);
    else if (el.id === EBML.DURATION) duration = ebmlFloat(u8, el.start, el.end);
    else if (el.id === EBML.TITLE) addEntry(result, "MKV info", "title", ebmlString(u8, el.start, el.end));
    else if (el.id === EBML.MUXAPP) result.info.push(["Muxing app", ebmlString(u8, el.start, el.end)]);
    else if (el.id === EBML.WRITEAPP) result.info.push(["Writing app", ebmlString(u8, el.start, el.end)]);
  }
  if (duration > 0) result.duration = (duration * scale) / 1e9;
}

function parseMkvTracks(u8, result) {
  let n = 0;
  for (const tr of ebmlChildren(u8, 0, u8.length)) {
    if (tr.id !== EBML.TRACK) continue;
    n++;
    let type = 0;
    let codec = "";
    let w = 0;
    let h = 0;
    let fps = 0;
    let freq = 0;
    let ch = 0;
    for (const el of ebmlChildren(u8, tr.start, tr.end)) {
      if (el.id === EBML.TRACKTYPE) type = ebmlUint(u8, el.start, el.end);
      else if (el.id === EBML.CODEC) codec = ebmlString(u8, el.start, el.end);
      else if (el.id === EBML.DEFDUR) {
        const ns = ebmlUint(u8, el.start, el.end);
        if (ns > 0) fps = 1e9 / ns;
      } else if (el.id === EBML.VIDEO) {
        for (const v of ebmlChildren(u8, el.start, el.end)) {
          if (v.id === EBML.PXW) w = ebmlUint(u8, v.start, v.end);
          else if (v.id === EBML.PXH) h = ebmlUint(u8, v.start, v.end);
        }
      } else if (el.id === EBML.AUDIO) {
        for (const a of ebmlChildren(u8, el.start, el.end)) {
          if (a.id === EBML.FREQ) freq = ebmlFloat(u8, a.start, a.end);
          else if (a.id === EBML.CHANNELS) ch = ebmlUint(u8, a.start, a.end);
        }
      }
    }
    if (type === 1) {
      if (!result.width && w) { result.width = w; result.height = h; }
      const parts = [codec || "?"];
      if (w) parts.push(`${w} × ${h}`);
      if (fps) parts.push(`${trimNum(fps, 3)} fps`);
      result.info.push([`Video track ${n}`, parts.join(", ")]);
    } else if (type === 2) {
      const parts = [codec || "?"];
      if (freq) parts.push(`${Math.round(freq)} Hz`);
      if (ch) parts.push(`${ch} ch`);
      result.info.push([`Audio track ${n}`, parts.join(", ")]);
    } else {
      result.info.push([`Track ${n}`, codec || `type ${type}`]);
    }
  }
}

function parseMkvSimpleTag(u8, start, end, result, prefix) {
  let name = "";
  let value;
  const nested = [];
  for (const el of ebmlChildren(u8, start, end)) {
    if (el.id === EBML.TAGNAME) name = ebmlString(u8, el.start, el.end);
    else if (el.id === EBML.TAGSTRING) value = ebmlString(u8, el.start, el.end);
    else if (el.id === EBML.SIMPLETAG) nested.push(el);
  }
  const full = prefix ? `${prefix}.${name}` : name;
  if (name && value !== undefined) addEntry(result, "MKV tag", full, value);
  for (const el of nested) parseMkvSimpleTag(u8, el.start, el.end, result, full);
}

function parseMkvTags(u8, result) {
  for (const tag of ebmlChildren(u8, 0, u8.length)) {
    if (tag.id !== EBML.TAG) continue;
    for (const el of ebmlChildren(u8, tag.start, tag.end)) {
      if (el.id === EBML.SIMPLETAG) parseMkvSimpleTag(u8, el.start, el.end, result, "");
    }
  }
}

async function parseMkvFile(file, result) {
  result.kind = "video";
  result.format = "Matroska";
  const head = await readRange(file, 0, 4096);
  const h0 = ebmlHeader(head, 0);
  if (!h0 || h0.id !== EBML.HEADER || h0.size < 0) return;
  for (const el of ebmlChildren(head, h0.header, Math.min(head.length, h0.header + h0.size))) {
    if (el.id === EBML.DOCTYPE) {
      const doc = ebmlString(head, el.start, el.end);
      result.format = doc === "webm" ? "WebM" : "Matroska";
    }
  }
  const segAt = h0.header + h0.size;
  const seg = ebmlHeader(head, segAt);
  if (!seg || seg.id !== EBML.SEGMENT) return;
  const segData = segAt + seg.header;
  const segEnd = seg.size < 0 ? file.size : Math.min(file.size, segData + seg.size);

  const wanted = new Map([
    [EBML.INFO, parseMkvInfo], [EBML.TRACKS, parseMkvTracks], [EBML.TAGS, parseMkvTags],
  ]);
  const done = new Set();
  const seeks = new Map();

  const readElementAt = async (pos) => {
    const hb = await readRange(file, pos, 16);
    const h = ebmlHeader(hb, 0);
    if (!h) return null;
    return { ...h, pos };
  };
  const consume = async (h) => {
    if (h.size < 0 || h.size > MAX_BOX_BYTES) return;
    const body = await readRange(file, h.pos + h.header, h.size);
    if (h.id === EBML.SEEKHEAD) {
      for (const seek of ebmlChildren(body, 0, body.length)) {
        if (seek.id !== EBML.SEEK) continue;
        let id = 0;
        let at = -1;
        for (const el of ebmlChildren(body, seek.start, seek.end)) {
          if (el.id === EBML.SEEKID) id = ebmlUint(body, el.start, el.end);
          else if (el.id === EBML.SEEKPOS) at = ebmlUint(body, el.start, el.end);
        }
        if (id && at >= 0 && !seeks.has(id)) seeks.set(id, at);
      }
    } else if (wanted.has(h.id) && !done.has(h.pos)) {
      done.add(h.pos);
      done.add(h.id);
      wanted.get(h.id)(body, result);
    }
  };

  // Sequential pass over the segment's top-level elements, up to the first cluster.
  let pos = segData;
  let guard = 0;
  while (pos < segEnd && guard++ < 512) {
    const h = await readElementAt(pos);
    if (!h || h.id === EBML.CLUSTER || h.size < 0) break;
    if (h.id === EBML.SEEKHEAD || wanted.has(h.id)) await consume(h);
    pos += h.header + h.size;
  }
  // Anything that sits after the clusters is reached through the seek head.
  for (const id of wanted.keys()) {
    if (done.has(id) || !seeks.has(id)) continue;
    const h = await readElementAt(segData + seeks.get(id));
    if (h && h.id === id) await consume(h);
  }
}

// ---------------------------------------------------------------------------
// Entry point: file → metadata
// ---------------------------------------------------------------------------

export async function readMetadata(file) {
  const result = newResult();
  const head = await readRange(file, 0, 16);
  const whole = async () => {
    if (file.size > MAX_IMAGE_BYTES) {
      result.warnings.push(`Only the first ${formatBytes(MAX_IMAGE_BYTES)} was read`);
    }
    return readRange(file, 0, MAX_IMAGE_BYTES);
  };

  try {
    if (head.length >= 8 && head[0] === 0x89 && startsWithAscii(head, 1, "PNG")) {
      await parsePng(await whole(), result);
    } else if (head.length >= 3 && head[0] === 0xff && head[1] === 0xd8 && head[2] === 0xff) {
      parseJpeg(await whole(), result);
    } else if (startsWithAscii(head, 0, "RIFF") && startsWithAscii(head, 8, "WEBP")) {
      parseWebp(await whole(), result);
    } else if (startsWithAscii(head, 0, "GIF8")) {
      parseGif(await whole(), result);
    } else if (head.length >= 4 && u32be(head, 0) === EBML.HEADER) {
      await parseMkvFile(file, result);
    } else if (head.length >= 8 && /^(ftyp|moov|mdat|free|skip|wide|styp)$/.test(latin1(head, 4, 8))) {
      await parseIsoFile(file, result);
    } else {
      const type = (file.type || "").toLowerCase();
      if (type.startsWith("image/")) result.kind = "image";
      else if (type.startsWith("video/")) result.kind = "video";
      result.format = type ? type.split("/")[1].toUpperCase() : "";
      result.warnings.push("Unsupported container: no metadata was read");
    }
  } catch (e) {
    result.warnings.push(`Parse error: ${e && e.message ? e.message : e}`);
  }

  result.entries = expandEntries(result.entries);
  return result;
}

// ---------------------------------------------------------------------------
// JSON helpers
// ---------------------------------------------------------------------------

// Parses text that is a JSON object or array; anything else → undefined.
// NaN / Infinity (written by Python's json for some workflows) are tolerated.
export function tryParseJson(text) {
  if (typeof text !== "string") return undefined;
  const t = text.trim();
  if (t.length < 2) return undefined;
  const first = t[0];
  const last = t[t.length - 1];
  if (!((first === "{" && last === "}") || (first === "[" && last === "]"))) return undefined;
  try {
    return JSON.parse(t);
  } catch (e) {
    if (!/\bNaN\b|\bInfinity\b/.test(t)) return undefined;
    try {
      return JSON.parse(t.replace(/(?<=[:,\[]\s*)-?(?:NaN|Infinity)(?=\s*[,}\]])/g, "null"));
    } catch (e2) {
      return undefined;
    }
  }
}

// "prompt:{…}" / "workflow:{…}" (ComfyUI's EXIF convention for WebP / JPEG)
// becomes an entry named after the prefix.
function expandEntries(entries) {
  const out = [];
  for (const entry of entries) {
    const m = /^([A-Za-z_][\w \-]{0,40}):\s*([\[{][\s\S]*)$/.exec(entry.value);
    if (m && tryParseJson(m[2]) !== undefined) {
      out.push({ source: `${entry.source} ${entry.key}`, key: m[1], value: m[2] });
    } else {
      out.push(entry);
    }
  }
  return out;
}

// ---------------------------------------------------------------------------
// Generation report
// ---------------------------------------------------------------------------

function isLink(v) {
  return Array.isArray(v) && v.length === 2 && (typeof v[0] === "string" || typeof v[0] === "number")
    && typeof v[1] === "number";
}

function isComfyPrompt(obj) {
  if (!obj || typeof obj !== "object" || Array.isArray(obj)) return false;
  const values = Object.values(obj);
  if (!values.length) return false;
  let hits = 0;
  for (const v of values) {
    if (v && typeof v === "object" && typeof v.class_type === "string") hits++;
  }
  return hits > 0 && hits >= values.length / 2;
}

function isComfyWorkflow(obj) {
  return !!obj && typeof obj === "object" && Array.isArray(obj.nodes)
    && (obj.links !== undefined || obj.last_node_id !== undefined || obj.version !== undefined);
}

function baseName(path) {
  return String(path).replace(/\\/g, "/").split("/").pop();
}

const TEXT_KEYS = ["text", "prompt", "string", "value", "text_g", "text_l", "t5xxl", "clip_l", "clip_g",
  "positive", "negative", "populated_text", "wildcard_text", "text_positive", "text_negative"];
const SCALAR_KEYS = ["value", "seed", "noise_seed", "int", "float", "number", "Value", "INT", "FLOAT"];

function comfyReport(prompt) {
  const nodes = prompt;
  const get = (id) => nodes[String(id)];
  const inputsOf = (node) => (node && node.inputs && typeof node.inputs === "object" ? node.inputs : {});

  // Scalar behind an input: the literal, or the value a primitive-like
  // upstream node holds.
  const scalar = (value, name, depth = 0) => {
    if (!isLink(value)) {
      return (typeof value === "string" || typeof value === "number" || typeof value === "boolean")
        ? value : undefined;
    }
    if (depth > 4) return undefined;
    const up = inputsOf(get(value[0]));
    for (const key of [name, ...SCALAR_KEYS]) {
      if (key in up) {
        const v = scalar(up[key], key, depth + 1);
        if (v !== undefined) return v;
      }
    }
    return undefined;
  };

  // Breadth-first list of node ids upstream of `rootId` (root first).
  const upstream = (rootId) => {
    const order = [];
    const seen = new Set();
    const queue = [String(rootId)];
    while (queue.length && order.length < 2000) {
      const id = queue.shift();
      if (seen.has(id) || !get(id)) continue;
      seen.add(id);
      order.push(id);
      for (const v of Object.values(inputsOf(get(id)))) {
        if (isLink(v)) queue.push(String(v[0]));
      }
    }
    return order;
  };

  const isSampler = (node) => {
    const inp = inputsOf(node);
    const ct = String(node.class_type || "");
    if ("steps" in inp && ("cfg" in inp || "sampler_name" in inp) && ("positive" in inp || "latent_image" in inp)) {
      return true;
    }
    return /^SamplerCustom/i.test(ct) || ("guider" in inp && "sigmas" in inp);
  };

  const ids = Object.keys(nodes).filter((id) => nodes[id] && typeof nodes[id] === "object");
  const samplerIds = ids.filter((id) => isSampler(nodes[id]));
  // With several samplers (hires fix, refiners) the base pass is the one that
  // has no other sampler upstream.
  let root = samplerIds.find((id) => !upstream(id).slice(1).some((u) => samplerIds.includes(u)));
  if (root === undefined) root = samplerIds[0];

  const report = { source: "ComfyUI", model: [], sampling: [], loras: [], positive: "", negative: "", other: [] };
  const scope = root !== undefined ? upstream(root) : ids;

  // Text reached from a conditioning input.
  const findText = (link, role) => {
    const seen = new Set();
    const queue = [link];
    while (queue.length && seen.size < 200) {
      const cur = queue.shift();
      if (!isLink(cur)) continue;
      const id = String(cur[0]);
      if (seen.has(id)) continue;
      seen.add(id);
      const node = get(id);
      if (!node) continue;
      const inp = inputsOf(node);
      if (/ZeroOut/i.test(String(node.class_type))) return "";
      const texts = [];
      for (const key of TEXT_KEYS) {
        if (!(key in inp)) continue;
        if ((key === "positive" || key === "negative") && key !== role) continue;
        const v = inp[key];
        if (typeof v === "string") {
          if (v.trim() && !texts.includes(v)) texts.push(v);
        } else if (isLink(v) && (key === "text" || key === "prompt" || key === "string" || key.startsWith("text_"))) {
          const up = findText(v, role);
          if (up && !texts.includes(up)) texts.push(up);
        }
      }
      if (texts.length) return texts.join("\n");
      if (isLink(inp[role])) queue.push(inp[role]);
      else if (isLink(inp.conditioning)) queue.push(inp.conditioning);
      else for (const v of Object.values(inp)) if (isLink(v)) queue.push(v);
    }
    return "";
  };

  if (root !== undefined) {
    const inp = inputsOf(get(root));
    let pos = inp.positive;
    let neg = inp.negative;
    if (!isLink(pos) && isLink(inp.guider)) {
      const g = inputsOf(get(inp.guider[0]));
      pos = isLink(g.positive) ? g.positive : g.conditioning;
      neg = g.negative;
    }
    report.positive = findText(pos, "positive");
    report.negative = findText(neg, "negative");
  }

  const first = (names) => {
    for (const id of scope) {
      const inp = inputsOf(get(id));
      for (const name of names) {
        if (name in inp) {
          const v = scalar(inp[name], name);
          if (v !== undefined && v !== "") return v;
        }
      }
    }
    return undefined;
  };
  const push = (list, label, value) => {
    if (value !== undefined && value !== "") list.push([label, typeof value === "number" ? trimNum(value, 4) : String(value)]);
  };

  push(report.model, "Checkpoint", first(["ckpt_name"]));
  push(report.model, "UNet", first(["unet_name"]));
  push(report.model, "VAE", first(["vae_name"]));
  const clips = [];
  for (const id of scope) {
    const inp = inputsOf(get(id));
    for (const key of ["clip_name", "clip_name1", "clip_name2", "clip_name3", "clip_name4"]) {
      if (typeof inp[key] === "string" && !clips.includes(inp[key])) clips.push(inp[key]);
    }
  }
  if (clips.length) push(report.model, "Text encoder", clips.join(", "));

  push(report.sampling, "Seed", first(["seed", "noise_seed"]));
  push(report.sampling, "Steps", first(["steps"]));
  push(report.sampling, "CFG", first(["cfg"]));
  push(report.sampling, "Guidance", first(["guidance"]));
  push(report.sampling, "Sampler", first(["sampler_name"]));
  push(report.sampling, "Scheduler", first(["scheduler"]));
  const w = first(["width"]);
  const h = first(["height"]);
  if (w !== undefined && h !== undefined) push(report.sampling, "Size", `${w} × ${h}`);
  const frames = first(["length", "frames", "num_frames"]);
  if (typeof frames === "number" && frames > 1) push(report.sampling, "Frames", frames);
  push(report.sampling, "Denoise", first(["denoise"]));
  if (samplerIds.length > 1) push(report.other, "Sampler nodes", `${samplerIds.length} (settings above are from the first pass)`);

  const seenLora = new Set();
  const addLora = (name, model, clip) => {
    if (typeof name !== "string" || !name || name === "None") return;
    const key = `${name}|${model}|${clip}`;
    if (seenLora.has(key)) return;
    seenLora.add(key);
    report.loras.push({ name, model, clip });
  };
  for (const id of scope) {
    const node = get(id);
    const inp = inputsOf(node);
    if (typeof inp.lora_name === "string") {
      addLora(inp.lora_name, scalar(inp.strength_model, "strength_model"), scalar(inp.strength_clip, "strength_clip"));
    }
    if (!/lora/i.test(String(node.class_type))) continue;
    for (const v of Object.values(inp)) {
      // Stack-style loaders: { on, lora, strength } objects or lists of
      // { name, strength, active }.
      const list = Array.isArray(v) ? v : (v && typeof v === "object" && Array.isArray(v.__value__)) ? v.__value__ : [v];
      for (const item of list) {
        if (!item || typeof item !== "object" || Array.isArray(item)) continue;
        if (item.on === false || item.active === false) continue;
        const name = item.lora ?? item.name;
        if (typeof name === "string") addLora(name, item.strength, item.strengthTwo ?? item.clipStrength ?? item.strength_clip);
      }
    }
  }
  for (const l of lorasFromText(report.positive)) addLora(l.name, l.model, l.clip);

  if (root === undefined) {
    // No sampler found: list whatever prompt-like texts exist.
    const texts = [];
    for (const id of ids) {
      const node = get(id);
      if (!/TextEncode|Prompt/i.test(String(node.class_type))) continue;
      for (const key of TEXT_KEYS) {
        const v = inputsOf(node)[key];
        if (typeof v === "string" && v.trim() && !texts.includes(v)) texts.push(v);
      }
    }
    if (texts.length) report.positive = texts.join("\n\n");
    report.other.push(["Note", "No sampler node was found; prompt texts are listed as-is"]);
  }
  push(report.other, "Nodes", ids.length);
  return report;
}

function lorasFromText(text) {
  const out = [];
  if (typeof text !== "string") return out;
  const re = /<lora:([^:>]+)(?::(-?[\d.]+))?(?::(-?[\d.]+))?>/gi;
  let m;
  while ((m = re.exec(text))) {
    out.push({
      name: m[1],
      model: m[2] !== undefined ? parseFloat(m[2]) : undefined,
      clip: m[3] !== undefined ? parseFloat(m[3]) : undefined,
    });
  }
  return out;
}

// "Steps: 20, Sampler: Euler a, Lora hashes: "a: 1, b: 2", …" → [key, value][]
function splitA1111Settings(line) {
  const out = [];
  let i = 0;
  const n = line.length;
  while (i < n) {
    const colon = line.indexOf(":", i);
    if (colon < 0) break;
    const key = line.slice(i, colon).trim();
    let j = colon + 1;
    while (j < n && line[j] === " ") j++;
    const begin = j;
    let depth = 0;
    let quoted = false;
    for (; j < n; j++) {
      const c = line[j];
      if (quoted) {
        if (c === "\\") j++;
        else if (c === '"') quoted = false;
      } else if (c === '"') quoted = true;
      else if (c === "{" || c === "[") depth++;
      else if (c === "}" || c === "]") depth = Math.max(0, depth - 1);
      else if (c === "," && depth === 0) break;
    }
    let value = line.slice(begin, j).trim();
    if (value.length >= 2 && value[0] === '"' && value[value.length - 1] === '"') {
      try { value = JSON.parse(value); } catch (e) { value = value.slice(1, -1); }
    }
    if (key) out.push([key, String(value)]);
    i = j + 1;
  }
  return out;
}

export function looksLikeA1111(text) {
  return typeof text === "string" && /(^|\n)\s*Steps:\s*\d+/.test(text);
}

function a1111Report(text) {
  const report = { source: "A1111 / Forge", model: [], sampling: [], loras: [], positive: "", negative: "", other: [] };
  const lines = text.replace(/\r\n/g, "\n").split("\n");
  let settingsAt = -1;
  for (let i = lines.length - 1; i >= 0; i--) {
    if (/^\s*Steps:\s*\d+/.test(lines[i])) { settingsAt = i; break; }
  }
  const body = (settingsAt >= 0 ? lines.slice(0, settingsAt) : lines).join("\n");
  const settings = settingsAt >= 0 ? splitA1111Settings(lines.slice(settingsAt).join(" ")) : [];
  const negAt = body.search(/(^|\n)Negative prompt:/);
  if (negAt >= 0) {
    report.positive = body.slice(0, negAt).trim();
    report.negative = body.slice(negAt).replace(/^\n?Negative prompt:\s*/, "").trim();
  } else {
    report.positive = body.trim();
  }
  const samplingKeys = {
    "seed": "Seed", "steps": "Steps", "cfg scale": "CFG", "sampler": "Sampler",
    "schedule type": "Scheduler", "size": "Size", "denoising strength": "Denoise",
    "clip skip": "Clip skip", "distilled cfg scale": "Guidance",
  };
  const modelKeys = { "model": "Checkpoint", "model hash": "Model hash", "vae": "VAE", "vae hash": "VAE hash" };
  for (const [key, value] of settings) {
    const k = key.toLowerCase();
    if (samplingKeys[k]) report.sampling.push([samplingKeys[k], k === "size" ? value.replace(/x/i, " × ") : value]);
    else if (modelKeys[k]) report.model.push([modelKeys[k], value]);
    else report.other.push([key, value]);
  }
  report.loras = lorasFromText(report.positive);
  return report;
}

const FLAT_KEYS = {
  positive: ["prompt", "positive", "positive_prompt", "full_prompt", "Prompt"],
  negative: ["uc", "negative_prompt", "negative", "full_negative_prompt", "Negative Prompt"],
};
const FLAT_SAMPLING = [
  ["Seed", ["seed"]], ["Steps", ["steps", "num_inference_steps"]],
  ["CFG", ["scale", "cfg", "cfg_scale", "guidance_scale"]], ["Sampler", ["sampler", "sampler_name"]],
  ["Scheduler", ["scheduler", "noise_schedule"]], ["Denoise", ["strength", "denoise"]],
];
const FLAT_MODEL = [["Checkpoint", ["base_model", "model", "sd_model_name", "Model"]], ["VAE", ["vae"]]];

// Flat JSON written by NovelAI, Fooocus and similar tools.
function flatJsonReport(obj, label) {
  const pick = (names) => {
    for (const n of names) {
      const v = obj[n];
      if (typeof v === "string" || typeof v === "number") return v;
    }
    return undefined;
  };
  const positive = pick(FLAT_KEYS.positive);
  const steps = pick(["steps", "num_inference_steps"]);
  if (typeof positive !== "string" || (steps === undefined && pick(["seed"]) === undefined)) return null;
  const report = { source: label, model: [], sampling: [], loras: [], positive, negative: "", other: [] };
  const negative = pick(FLAT_KEYS.negative);
  if (typeof negative === "string") report.negative = negative;
  for (const [name, keys] of FLAT_SAMPLING) {
    const v = pick(keys);
    if (v !== undefined) report.sampling.push([name, typeof v === "number" ? trimNum(v, 4) : v]);
  }
  if (typeof obj.width === "number" && typeof obj.height === "number") {
    report.sampling.push(["Size", `${obj.width} × ${obj.height}`]);
  }
  for (const [name, keys] of FLAT_MODEL) {
    const v = pick(keys);
    if (v !== undefined) report.model.push([name, String(v)]);
  }
  report.loras = lorasFromText(positive);
  return report;
}

function workflowOnlyReport(workflow) {
  const report = { source: "ComfyUI (workflow only)", model: [], sampling: [], loras: [], positive: "", negative: "", other: [] };
  const nodes = Array.isArray(workflow.nodes) ? workflow.nodes : [];
  const texts = [];
  const models = [];
  for (const node of nodes) {
    if (!node || !Array.isArray(node.widgets_values)) continue;
    const type = String(node.type || "");
    for (const v of node.widgets_values) {
      if (typeof v !== "string" || !v.trim()) continue;
      if (/TextEncode|Prompt/i.test(type) && !texts.includes(v)) texts.push(v);
      else if (/\.(safetensors|ckpt|pt|pth|gguf|sft)$/i.test(v) && !models.includes(v)) models.push(v);
    }
  }
  report.positive = texts.join("\n\n");
  for (const m of models) report.model.push(["File", m]);
  report.other.push(["Nodes", String(nodes.length)]);
  report.other.push(["Note", "No executed prompt is embedded; texts are taken from the workflow's widgets"]);
  return report;
}

// Picks the most informative description of how the file was generated.
// Returns null when the metadata holds nothing of the kind.
export function buildReport(meta) {
  const parsed = meta.entries.map((e) => ({ ...e, json: tryParseJson(e.value) }));

  // Containers such as a video "comment" hold { prompt, workflow } as one JSON.
  const candidates = [];
  for (const e of parsed) {
    candidates.push({ key: e.key.toLowerCase(), value: e.value, json: e.json, source: e.source });
    if (e.json && typeof e.json === "object" && !Array.isArray(e.json)) {
      for (const k of ["prompt", "workflow", "parameters", "extra_pnginfo"]) {
        const inner = e.json[k];
        if (inner === undefined) continue;
        const innerJson = typeof inner === "string" ? tryParseJson(inner) : inner;
        candidates.push({
          key: k, value: typeof inner === "string" ? inner : JSON.stringify(inner),
          json: innerJson && typeof innerJson === "object" ? innerJson : undefined, source: e.source,
        });
        if (k === "extra_pnginfo" && innerJson && innerJson.workflow) {
          candidates.push({ key: "workflow", value: "", json: innerJson.workflow, source: e.source });
        }
      }
    }
  }

  const comfy = candidates.find((c) => isComfyPrompt(c.json));
  if (comfy) {
    try {
      return comfyReport(comfy.json);
    } catch (e) {
      meta.warnings.push(`Report: ${e.message || e}`);
    }
  }
  const a1111 = candidates.find((c) => !c.json && looksLikeA1111(c.value));
  if (a1111) return a1111Report(a1111.value);
  for (const c of candidates) {
    if (c.json && !Array.isArray(c.json) && !isComfyWorkflow(c.json)) {
      const software = parsed.find((p) => p.key.toLowerCase() === "software");
      const flat = flatJsonReport(c.json, software ? software.value : "Generation parameters");
      if (flat) return flat;
    }
  }
  const workflow = candidates.find((c) => isComfyWorkflow(c.json));
  if (workflow) return workflowOnlyReport(workflow.json);
  return null;
}

// File facts shown next to the thumbnail: [label, value][]
export function fileFacts(meta, file) {
  const rows = [];
  if (file && file.name) rows.push(["File", file.name]);
  const type = [meta.format || "?"];
  if (meta.kind === "video") type.push("video");
  else if (meta.animated) type.push("animated image");
  else if (meta.kind === "image") type.push("image");
  rows.push(["Type", type.join(" · ")]);
  if (meta.width && meta.height) rows.push(["Size", `${meta.width} × ${meta.height}`]);
  if (meta.animated && meta.frames) rows.push(["Frames", String(meta.frames)]);
  if (meta.duration > 0) rows.push(["Duration", formatDuration(meta.duration)]);
  if (file && file.size >= 0) rows.push(["File size", formatBytes(file.size)]);
  for (const row of meta.info) rows.push(row);
  return rows;
}

function loraLine(l) {
  const parts = [];
  if (l.model !== undefined && l.model !== null) parts.push(`model: ${trimNum(Number(l.model), 3)}`);
  if (l.clip !== undefined && l.clip !== null) parts.push(`CLIP: ${trimNum(Number(l.clip), 3)}`);
  return `- ${baseName(l.name)}${parts.length ? ` (${parts.join(", ")})` : ""}`;
}

// Plain-text version of everything in the summary (the "copy all" text).
export function reportToText(meta, file, report) {
  const lines = [];
  for (const [label, value] of fileFacts(meta, file)) lines.push(`${label}: ${value}`);
  if (!report) {
    lines.push("", "(no generation metadata found)");
    return lines.join("\n");
  }
  lines.push(`Metadata: ${report.source}`);
  const block = (title, rows) => {
    if (!rows.length) return;
    lines.push("", `[${title}]`);
    for (const [label, value] of rows) lines.push(`${label}: ${value}`);
  };
  block("Model", report.model);
  block("Sampling", report.sampling);
  if (report.loras.length) {
    lines.push("", "[LoRA]");
    for (const l of report.loras) lines.push(loraLine(l));
  }
  lines.push("", "[Positive prompt]", report.positive || "(empty)");
  lines.push("", "[Negative prompt]", report.negative || "(empty)");
  block("Other", report.other);
  return lines.join("\n");
}

export { loraLine };

// Long / multi-word strings inside a JSON value, with their paths — the
// "decoded text" list (prompts, notes) of a workflow.
export function collectStrings(value, limit = 400) {
  const out = [];
  const walk = (v, path) => {
    if (out.length >= limit) return;
    if (typeof v === "string") {
      if (v.length >= 24 || /[\n\t]/.test(v) || (v.length >= 8 && /\s/.test(v.trim()))) out.push({ path, value: v });
    } else if (Array.isArray(v)) {
      for (let i = 0; i < v.length; i++) walk(v[i], `${path}[${i}]`);
    } else if (v && typeof v === "object") {
      const tag = typeof v.class_type === "string" ? v.class_type : (typeof v.type === "string" && Array.isArray(v.widgets_values) ? v.type : "");
      for (const k of Object.keys(v)) {
        const plain = /^[A-Za-z_$][\w$]*$/.test(k);
        const seg = !path ? k : (plain ? `.${k}` : `[${JSON.stringify(k)}]`);
        walk(v[k], path + (tag && path && !path.includes("〈") ? ` 〈${tag}〉` : "") + seg);
      }
    }
  };
  walk(value, "");
  return out;
}
