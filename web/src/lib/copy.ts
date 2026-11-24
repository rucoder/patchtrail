// SPDX-License-Identifier: Apache-2.0
// Copy text to the clipboard. Browsers give a page navigator.clipboard only in a secure
// context (https or localhost), not over plain http from another machine. There the text goes
// through a hidden textarea and execCommand("copy"), which works in a click handler.

function viaTextarea(text: string): boolean {
  if (typeof document === "undefined" || typeof document.execCommand !== "function") return false;
  const active = document.activeElement instanceof HTMLElement ? document.activeElement : null;
  const ta = document.createElement("textarea");
  ta.value = text;
  ta.setAttribute("readonly", "");
  ta.setAttribute("aria-hidden", "true");
  Object.assign(ta.style, { position: "fixed", top: "0", left: "-9999px", opacity: "0" });
  document.body.appendChild(ta);
  let ok = false;
  try {
    ta.focus();
    ta.select();
    ok = document.execCommand("copy");
  } catch {
    ok = false;
  } finally {
    ta.remove();
    active?.focus();
  }
  return ok;
}

/** Copy text; true when it reached the clipboard. */
export async function copyText(text: string): Promise<boolean> {
  const clip = typeof navigator !== "undefined" ? navigator.clipboard : undefined;
  if (typeof clip?.writeText === "function") {
    try {
      await clip.writeText(text);
      return true;
    } catch {
      // refused: try the textarea
    }
  }
  return viaTextarea(text);
}
