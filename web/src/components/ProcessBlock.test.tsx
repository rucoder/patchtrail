// SPDX-License-Identifier: Apache-2.0
import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { ProcessT } from "../types";
import { ProcessBlock } from "./ProcessBlock";

const proc = (over: Partial<ProcessT> = {}): ProcessT => ({
  issue: 42, issue_url: "https://github.com/o/r/issues/42", issue_state: "closed", closed_by: "mst",
  label: "ready for vote", vote_requested: true,
  ballot: { id: 7, url: "https://ballot.example/7", opens: 1000, closes: 5000, closed: false },
  draft_tag: "v1.4-draft1", turn: "you", warning: null,
  texts: {
    issue_title: "TITLE TEXT", issue_body: "BODY TEXT", issue_form_url: "https://github.com/o/r/issues/new?x=1",
    reply_to: "<m1@x>", reply_text: "REPLY TEXT",
  },
  ...over,
});

afterEach(() => vi.unstubAllGlobals());

describe("ProcessBlock", () => {
  it("shows the issue, ballot, label, and links", () => {
    render(<ProcessBlock process={proc()} />);
    const issue = screen.getByRole("link", { name: "#42" });
    expect(issue.getAttribute("href")).toBe("https://github.com/o/r/issues/42");
    expect(issue.getAttribute("rel")).toBe("noopener noreferrer");
    expect(screen.getByText(/closed by mst/)).toBeTruthy();
    expect(screen.getByRole("link", { name: /Ballot #7/ }).getAttribute("href")).toBe("https://ballot.example/7");
    expect(screen.getByText(/open until/)).toBeTruthy();
    expect(screen.getByText("ready for vote")).toBeTruthy();
    expect(screen.getByText("v1.4-draft1")).toBeTruthy();
  });
  it("says a ballot is closed", () => {
    render(<ProcessBlock process={proc({ issue_state: "open", closed_by: null, ballot: { id: 7, url: "https://b/7", opens: 1, closes: 2, closed: true } })} />);
    expect(screen.getByText(/· closed/)).toBeTruthy();
    expect(screen.queryByText(/open until/)).toBeNull();
  });
  it("gives the warning the bad class", () => {
    render(<ProcessBlock process={proc({ warning: "no vote yet" })} />);
    expect(screen.getByText("no vote yet").className).toContain("bad");
  });
  it("shows the texts and the form link", () => {
    const { container } = render(<ProcessBlock process={proc()} />);
    expect(screen.getByRole("link", { name: "Open the issue form" }).getAttribute("href")).toContain("issues/new");
    const pres = [...container.querySelectorAll("pre")].map((p) => p.textContent);
    expect(pres).toEqual(["TITLE TEXT", "BODY TEXT", "REPLY TEXT"]);
    expect(screen.getByText("<m1@x>")).toBeTruthy();
  });
  it("shows no Copy button without a clipboard, and one with it", () => {
    vi.stubGlobal("navigator", {});
    const a = render(<ProcessBlock process={proc()} />);
    expect(screen.queryByRole("button", { name: "Copy" })).toBeNull();
    a.unmount();
    vi.stubGlobal("navigator", { clipboard: { writeText: vi.fn().mockResolvedValue(undefined) } });
    render(<ProcessBlock process={proc()} />);
    expect(screen.getAllByRole("button", { name: "Copy" })).toHaveLength(3);
  });
});
