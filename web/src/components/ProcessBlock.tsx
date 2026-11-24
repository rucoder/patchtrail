// SPDX-License-Identifier: Apache-2.0
import { useState } from "react";
import { clock, short } from "../lib/time";
import type { ProcessT } from "../types";

// Browsers give a page the clipboard only in a secure context: not over plain http from
// another machine. The text is selectable either way.
const canCopy = () => typeof navigator !== "undefined" && typeof navigator.clipboard?.writeText === "function";

function Text({ label, text }: { label: React.ReactNode; text: string }) {
  const [copied, setCopied] = useState(false);
  const copy = () => {
    try {
      navigator.clipboard.writeText(text).then(() => setCopied(true), () => {});
    } catch { /* refused: the text is still there to select */ }
  };
  return (
    <div className="ptext">
      <div className="thead" style={{ display: "flex", gap: 8, alignItems: "center" }}>
        <span className="muted">{label}</span>
        {canCopy() && <button type="button" className="btn" onClick={copy}>{copied ? "Copied" : "Copy"}</button>}
      </div>
      <pre className="mb">{text}</pre>
    </div>
  );
}

const at = (t: number) => `${short(t)} ${clock(t)}`;

export function ProcessBlock({ process: p }: { process: ProcessT }) {
  const ballot = p.ballot;
  const t = p.texts;
  return (
    <div className="box processblock">
      {p.issue !== null && (
        <div>
          Issue{" "}
          {p.issue_url ? <a href={p.issue_url} target="_blank" rel="noopener noreferrer">#{p.issue}</a> : <>#{p.issue}</>}
          {p.issue_state && <> · {p.issue_state}</>}
          {p.closed_by && <> · closed by {p.closed_by}</>}
        </div>
      )}
      {ballot && (
        <div>
          <a href={ballot.url} target="_blank" rel="noopener noreferrer">Ballot #{ballot.id}</a>
          {ballot.closed
            ? <> · closed{ballot.closes !== null && <> {at(ballot.closes)}</>}</>
            : ballot.closes !== null && <> · open until {at(ballot.closes)}</>}
        </div>
      )}
      {(p.label || p.draft_tag) && (
        <div>
          {p.label && <b>{p.label}</b>}
          {p.draft_tag && <> <span className="muted mono">{p.draft_tag}</span></>}
        </div>
      )}
      {p.warning && <div className="bad">{p.warning}</div>}
      {t && (
        <>
          {t.issue_form_url && (
            <div><a href={t.issue_form_url} target="_blank" rel="noopener noreferrer">Open the issue form</a></div>
          )}
          {t.issue_title !== null && <Text label="Issue title" text={t.issue_title} />}
          {t.issue_body !== null && <Text label="Issue body" text={t.issue_body} />}
          <Text label={<>Reply to <span className="mono">{t.reply_to}</span></>} text={t.reply_text} />
        </>
      )}
    </div>
  );
}
