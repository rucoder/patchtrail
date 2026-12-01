// SPDX-License-Identifier: Apache-2.0
import { fireEvent, render, screen } from "@testing-library/react";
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
  it("says when a ballot's dates are unknown", () => {
    const a = render(<ProcessBlock process={proc({ ballot: { id: 7, url: "https://b/7", opens: null, closes: null, closed: false } })} />);
    expect(screen.getByText(/· open, dates unknown/)).toBeTruthy();
    a.unmount();
    render(<ProcessBlock process={proc({ ballot: { id: 7, url: "https://b/7", opens: null, closes: null, closed: true } })} />);
    expect(screen.getByText(/· closed, dates unknown/)).toBeTruthy();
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
    expect(screen.getByText("Process suggestion")).toBeTruthy();
    expect(screen.getByText(/nothing has been sent/)).toBeTruthy();
    expect(screen.getByText(/Step 1: open an issue on GitHub/)).toBeTruthy();
    expect(screen.getByText(/Step 2: once the issue exists, reply/)).toBeTruthy();
    expect(screen.queryByText(/NNN: the issue's number/)).toBeNull();
  });
  it("says only the reply step when the issue exists, and explains NNN", () => {
    render(<ProcessBlock process={proc({ texts: {
      issue_title: null, issue_body: null, issue_form_url: null, reply_to: "<m1@x>",
      reply_text: "Fixes: https://github.com/oasis-tcs/virtio-spec/issues/NNN" } })} />);
    expect(screen.queryByText(/Step 1/)).toBeNull();
    expect(screen.getByText(/Next: reply/)).toBeTruthy();
    expect(screen.getByText("NNN: the issue's number")).toBeTruthy();
  });
  it("copies with the clipboard when there is one", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    vi.stubGlobal("navigator", { clipboard: { writeText } });
    render(<ProcessBlock process={proc()} />);
    const buttons = screen.getAllByRole("button", { name: "Copy" });
    expect(buttons).toHaveLength(3);
    fireEvent.click(buttons[2]);
    expect(await screen.findByRole("button", { name: "Copied" })).toBeTruthy();
    expect(writeText).toHaveBeenCalledWith("REPLY TEXT");
  });
  it("shows Copy without a clipboard (plain http) and copies with execCommand", async () => {
    vi.stubGlobal("navigator", {});
    const exec = vi.fn(() => true);
    Object.defineProperty(document, "execCommand", { value: exec, configurable: true, writable: true });
    try {
      render(<ProcessBlock process={proc()} />);
      const buttons = screen.getAllByRole("button", { name: "Copy" });
      expect(buttons).toHaveLength(3);
      fireEvent.click(buttons[0]);
      expect(exec).toHaveBeenCalledWith("copy");
      expect(await screen.findByRole("button", { name: "Copied" })).toBeTruthy();
      expect(screen.getAllByRole("button", { name: "Copy" })).toHaveLength(2);
    } finally {
      delete (document as { execCommand?: unknown }).execCommand;
    }
  });
  it("says Copied only when the copy worked", async () => {
    vi.stubGlobal("navigator", {});
    const exec = vi.fn(() => false);
    Object.defineProperty(document, "execCommand", { value: exec, configurable: true, writable: true });
    try {
      render(<ProcessBlock process={proc()} />);
      fireEvent.click(screen.getAllByRole("button", { name: "Copy" })[0]);
      expect(exec).toHaveBeenCalledWith("copy");
      expect(await screen.findByRole("button", { name: "Copy failed" })).toBeTruthy();
      expect(screen.queryByRole("button", { name: "Copied" })).toBeNull();
    } finally {
      delete (document as { execCommand?: unknown }).execCommand;
    }
  });
});
