// SPDX-License-Identifier: Apache-2.0
import { afterEach, describe, expect, it, vi } from "vitest";
import { copyText } from "./copy";

const execCommand = (result: boolean | (() => boolean)) => {
  const fn = vi.fn(typeof result === "function" ? result : () => result);
  Object.defineProperty(document, "execCommand", { value: fn, configurable: true, writable: true });
  return fn;
};

afterEach(() => {
  vi.unstubAllGlobals();
  delete (document as { execCommand?: unknown }).execCommand;
});

describe("copyText", () => {
  it("uses the clipboard when the page has one", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    vi.stubGlobal("navigator", { clipboard: { writeText } });
    const exec = execCommand(true);
    expect(await copyText("abc")).toBe(true);
    expect(writeText).toHaveBeenCalledWith("abc");
    expect(exec).not.toHaveBeenCalled();
  });

  it("copies through a hidden textarea without a clipboard (plain http)", async () => {
    vi.stubGlobal("navigator", {});
    let selected: string | null = null;
    const exec = execCommand(() => {
      const ta = document.activeElement as HTMLTextAreaElement;
      selected = ta.value.slice(ta.selectionStart, ta.selectionEnd);
      return true;
    });
    expect(await copyText("line 1\nline 2")).toBe(true);
    expect(exec).toHaveBeenCalledWith("copy");
    expect(selected).toBe("line 1\nline 2");
    expect(document.querySelector("textarea")).toBeNull(); // removed again
  });

  it("falls back when the clipboard refuses", async () => {
    vi.stubGlobal("navigator", { clipboard: { writeText: vi.fn().mockRejectedValue(new Error("denied")) } });
    const exec = execCommand(true);
    expect(await copyText("abc")).toBe(true);
    expect(exec).toHaveBeenCalledWith("copy");
  });

  it("says false when nothing could copy", async () => {
    vi.stubGlobal("navigator", {});
    execCommand(false);
    expect(await copyText("abc")).toBe(false);
    execCommand(() => { throw new Error("no"); });
    expect(await copyText("abc")).toBe(false);
    delete (document as { execCommand?: unknown }).execCommand;
    expect(await copyText("abc")).toBe(false);
  });
});
