// SPDX-License-Identifier: Apache-2.0
import { useEffect, useMemo, useRef, type ReactNode } from "react";
import { parseMarkdown, type Block, type Inline } from "../lib/markdown";

const slug = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "");

function Inl({ list }: { list: Inline[] }) {
  return (
    <>
      {list.map((n, i) => {
        switch (n.t) {
          case "text": return n.text;
          case "code": return <code key={i} className="mono">{n.text}</code>;
          case "strong": return <strong key={i}><Inl list={n.children} /></strong>;
          case "em": return <em key={i}><Inl list={n.children} /></em>;
          case "link":
            return <a key={i} href={n.href} target="_blank" rel="noopener noreferrer"><Inl list={n.children} /></a>;
        }
      })}
    </>
  );
}

function Blk({ b }: { b: Block }) {
  switch (b.kind) {
    case "heading": {
      const H = (`h${b.level + 1}`) as "h2" | "h3" | "h4"; // the panel's own title is above
      return <H>{b.text}</H>;
    }
    case "para": return <p><Inl list={b.inl} /></p>;
    case "code": return <pre className="mb">{b.text}</pre>;
    case "list": {
      const items = b.items.map((it, i) => <li key={i}><Inl list={it} /></li>);
      return b.ordered ? <ol start={b.start}>{items}</ol> : <ul>{items}</ul>;
    }
  }
}

function Section({ title, cur, children }: { title: string; cur: boolean; children: ReactNode }) {
  const ref = useRef<HTMLElement>(null);
  useEffect(() => {
    if (cur) ref.current?.scrollIntoView?.({ block: "nearest" }); // jsdom has none
  }, [cur]);
  return <section id={slug(title)} ref={ref} className={cur ? "cur" : undefined}>{children}</section>;
}

/** Notes are React elements only: nothing in the text becomes HTML. */
export function Markdown({ text, highlight }: { text: string; highlight?: string | null }) {
  const groups = useMemo(() => {
    const out: { title: string | null; blocks: Block[] }[] = [{ title: null, blocks: [] }];
    for (const b of parseMarkdown(text)) {
      if (b.kind === "heading" && b.level === 2) out.push({ title: b.text, blocks: [b] });
      else out[out.length - 1].blocks.push(b);
    }
    return out;
  }, [text]);
  return (
    <div className="md">
      {groups.map((g, gi) => {
        const body = g.blocks.map((b, i) => <Blk key={i} b={b} />);
        return g.title === null
          ? <div key={gi}>{body}</div>
          : <Section key={gi} title={g.title} cur={g.title === highlight}>{body}</Section>;
      })}
    </div>
  );
}
