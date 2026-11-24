// SPDX-License-Identifier: Apache-2.0
// A small markdown reader for the process notes: #/##/### headings, paragraphs, - and 1.
// lists, fenced code, `code`, **bold**, *em* and [text](http(s) url). Everything else,
// HTML included, stays literal text. The result is data; Markdown.tsx renders it.

export type Inline =
  | { t: "text"; text: string }
  | { t: "code"; text: string }
  | { t: "strong"; children: Inline[] }
  | { t: "em"; children: Inline[] }
  | { t: "link"; href: string; children: Inline[] };
export type Block =
  | { kind: "heading"; level: 1 | 2 | 3; text: string }
  | { kind: "para"; inl: Inline[] }
  | { kind: "list"; ordered: boolean; start: number; items: Inline[][] }
  | { kind: "code"; text: string };

const INLINE = /`([^`]+)`|\*\*(.+?)\*\*|\*([^*\s][^*]*?)\*|\[([^\]]+)\]\(([^)\s]*(?:\([^)\s]*\)[^)\s]*)*)\)/g;

export function parseInline(s: string): Inline[] {
  const out: Inline[] = [];
  let last = 0;
  const text = (t: string) => {
    if (!t) return;
    const prev = out[out.length - 1];
    if (prev && prev.t === "text") prev.text += t;
    else out.push({ t: "text", text: t });
  };
  for (const m of s.matchAll(INLINE)) {
    text(s.slice(last, m.index));
    last = m.index + m[0].length;
    if (m[1] !== undefined) out.push({ t: "code", text: m[1] });
    else if (m[2] !== undefined) out.push({ t: "strong", children: parseInline(m[2]) });
    else if (m[3] !== undefined) out.push({ t: "em", children: parseInline(m[3]) });
    else if (/^https?:\/\//i.test(m[5])) out.push({ t: "link", href: m[5], children: parseInline(m[4]) });
    else text(m[4]);
  }
  text(s.slice(last));
  return out;
}

const FENCE = /^(\s*)```/;
const HEADING = /^(#{1,3})\s+(.*?)\s*#*\s*$/;
const ITEM = /^\s*(?:([-*])|(\d+)[.)])\s+(.*)$/;

export function parseMarkdown(src: string): Block[] {
  const lines = src.replace(/\r\n?/g, "\n").split("\n");
  const blocks: Block[] = [];
  let para: string[] = [];
  let list: { ordered: boolean; start: number; items: string[] } | null = null;
  const flushPara = () => {
    if (para.length) blocks.push({ kind: "para", inl: parseInline(para.join(" ")) });
    para = [];
  };
  const flushList = () => {
    if (list) blocks.push({ kind: "list", ordered: list.ordered, start: list.start, items: list.items.map(parseInline) });
    list = null;
  };
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    const fence = FENCE.exec(line);
    if (fence) {
      flushPara();
      flushList();
      const body: string[] = [];
      for (i++; i < lines.length && !FENCE.test(lines[i]); i++) {
        body.push(lines[i].startsWith(fence[1]) ? lines[i].slice(fence[1].length) : lines[i].trimStart());
      }
      blocks.push({ kind: "code", text: body.join("\n") });
      continue;
    }
    if (line.trim() === "") {
      flushPara();
      continue; // a blank line does not end a list: the next item or paragraph decides
    }
    const h = HEADING.exec(line);
    if (h) {
      flushPara();
      flushList();
      blocks.push({ kind: "heading", level: h[1].length as 1 | 2 | 3, text: h[2] });
      continue;
    }
    const it = ITEM.exec(line);
    if (it) {
      flushPara();
      const ordered = it[2] !== undefined;
      if (list && list.ordered !== ordered) flushList();
      // a list cut by a code block resumes at the number its first item carries
      list ??= { ordered, start: ordered ? Number(it[2]) : 1, items: [] };
      list.items.push(it[3]);
      continue;
    }
    if (list && /^\s/.test(line)) { // a continuation line of the last item
      list.items[list.items.length - 1] += " " + line.trim();
      continue;
    }
    flushList();
    para.push(line.trim());
  }
  flushPara();
  flushList();
  return blocks;
}
