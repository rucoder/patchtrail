// SPDX-License-Identifier: Apache-2.0
import { useState } from "react";
import { copyText } from "../lib/copy";

const LABEL = { idle: "Copy", copied: "Copied", failed: "Copy failed" } as const;

/** A Copy button. It says "Copied" only once the text reached the clipboard; when it could
 * not, the text next to it is still there to select. */
export function CopyButton({ text }: { text: string }) {
  const [state, setState] = useState<keyof typeof LABEL>("idle");
  const copy = () => {
    void copyText(text).then((ok) => setState(ok ? "copied" : "failed"));
  };
  return <button type="button" className="btn" onClick={copy}>{LABEL[state]}</button>;
}
