// SPDX-License-Identifier: Apache-2.0
import { describe, expect, it } from "vitest";
import { parseMarkdown } from "./markdown";

describe("parseMarkdown", () => {
  it("parses headings, paragraphs, both list kinds and fenced code", () => {
    const b = parseMarkdown("# T\n\n## Sec\n\nsome *em* and **bold** and `code`\n\n- a\n- b\n\n1. x\n2. y\n\n```\nls -l\n  $ x\n```\n");
    expect(b[0]).toEqual({ kind: "heading", level: 1, text: "T" });
    expect(b[1]).toEqual({ kind: "heading", level: 2, text: "Sec" });
    expect(b[2]).toEqual({
      kind: "para",
      inl: [
        { t: "text", text: "some " }, { t: "em", children: [{ t: "text", text: "em" }] },
        { t: "text", text: " and " }, { t: "strong", children: [{ t: "text", text: "bold" }] },
        { t: "text", text: " and " }, { t: "code", text: "code" },
      ],
    });
    expect(b[3]).toMatchObject({ kind: "list", ordered: false });
    expect((b[3] as { items: unknown[] }).items).toHaveLength(2);
    expect(b[4]).toMatchObject({ kind: "list", ordered: true });
    expect(b[5]).toEqual({ kind: "code", text: "ls -l\n  $ x" });
  });
  it("renders an indented fence inside a list item as a code block", () => {
    const b = parseMarkdown("1. run:\n\n   ```sh\n   make\n   ```\n2. done\n");
    expect(b.map((x) => x.kind)).toEqual(["list", "code", "list"]);
    expect(b[1]).toEqual({ kind: "code", text: "make" });
  });
  it("parses an https link", () => {
    const b = parseMarkdown("see [x](https://example.org/a)");
    expect(b[0]).toEqual({
      kind: "para",
      inl: [{ t: "text", text: "see " }, { t: "link", href: "https://example.org/a", children: [{ t: "text", text: "x" }] }],
    });
  });
  it("makes a non-http link plain text", () => {
    const b = parseMarkdown("[x](javascript:alert(1))");
    expect(b[0]).toMatchObject({ kind: "para" });
    const inl = (b[0] as { inl: { t: string; text?: string }[] }).inl;
    expect(inl.every((i) => i.t === "text")).toBe(true);
    expect(inl.map((i) => i.text).join("")).toContain("x");
    expect(JSON.stringify(b)).not.toContain("link");
  });
  it("keeps HTML as literal text", () => {
    const b = parseMarkdown("<script>alert(1)</script>");
    expect(b).toEqual([{ kind: "para", inl: [{ t: "text", text: "<script>alert(1)</script>" }] }]);
  });
  it("keeps the numbering of an ordered list cut by a code block", () => {
    const b = parseMarkdown("1. a\n\n   ```\n   x\n   ```\n\n2. b");
    expect(b.map((x) => x.kind)).toEqual(["list", "code", "list"]);
    expect(b[0]).toMatchObject({ ordered: true, start: 1 });
    expect(b[2]).toMatchObject({ ordered: true, start: 2 });
  });
});
