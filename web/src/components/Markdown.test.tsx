// SPDX-License-Identifier: Apache-2.0
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Markdown } from "./Markdown";

describe("Markdown", () => {
  it("shows HTML as literal text", () => {
    const { container } = render(<Markdown text={"a <b>hi</b> there"} />);
    expect(container.textContent).toContain("<b>hi</b>");
    expect(container.querySelector("b")).toBeNull();
  });
  it("wraps each ## section, highlights the named one", () => {
    const { container } = render(<Markdown text={"# T\n\n## First one\n\nx\n\n## Second\n\ny"} highlight="Second" />);
    const secs = container.querySelectorAll("section");
    expect(secs).toHaveLength(2);
    expect(secs[0].id).toBe("first-one");
    expect(secs[0].className).not.toContain("cur");
    expect(secs[1].className).toContain("cur");
  });
  it("opens links in a new tab safely, and a javascript: link is no link", () => {
    render(<Markdown text={"[a](https://example.org/) [b](javascript:alert(1))"} />);
    const a = screen.getByRole("link", { name: "a" });
    expect(a.getAttribute("target")).toBe("_blank");
    expect(a.getAttribute("rel")).toBe("noopener noreferrer");
    expect(screen.queryByRole("link", { name: "b" })).toBeNull();
  });
  it("renders lists and code blocks", () => {
    const { container } = render(<Markdown text={"- a\n- b\n\n```\nx\n```"} />);
    expect(container.querySelectorAll("li")).toHaveLength(2);
    expect(container.querySelector("pre")?.textContent).toBe("x");
  });
  it("continues the numbering after a code block inside a step", () => {
    const { container } = render(<Markdown text={"1. a\n\n   ```\n   x\n   ```\n\n2. b"} />);
    const ols = container.querySelectorAll("ol");
    expect(ols).toHaveLength(2);
    expect(ols[1].getAttribute("start")).toBe("2");
    expect(ols[1].textContent).toBe("b");
  });
});
