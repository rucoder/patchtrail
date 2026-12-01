// SPDX-License-Identifier: Apache-2.0
import { clock, short } from "../lib/time";
import type { ProcessT } from "../types";
import { CopyButton } from "./CopyButton";

function Text({ label, text }: { label: React.ReactNode; text: string }) {
  return (
    <div className="ptext">
      <div className="thead" style={{ display: "flex", gap: 8, alignItems: "center" }}>
        <span className="muted">{label}</span>
        <CopyButton text={text} />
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
          {ballot.closes === null
            ? <> · {ballot.closed ? "closed" : "open"}, dates unknown</>
            : ballot.closed ? <> · closed {at(ballot.closes)}</> : <> · open until {at(ballot.closes)}</>}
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
        <div className="suggestion">
          <div><b>Process suggestion</b> <span className="muted">· nothing has been sent</span></div>
          {(t.issue_title !== null || t.issue_body !== null) && (
            <>
              <div>
                Step 1: open an issue on GitHub with this title and text
                {t.issue_form_url && (
                  <>, or <a href={t.issue_form_url} target="_blank" rel="noopener noreferrer">Open the issue form</a></>
                )}
              </div>
              {t.issue_title !== null && <Text label="Issue title" text={t.issue_title} />}
              {t.issue_body !== null && <Text label="Issue body" text={t.issue_body} />}
            </>
          )}
          <Text
            label={<>{t.issue_title !== null || t.issue_body !== null ? "Step 2: once the issue exists, reply" : "Next: reply"} to
              your patch <span className="mono">{t.reply_to}</span> with</>}
            text={t.reply_text}
          />
          {t.reply_text.includes("/issues/NNN") && <div className="muted">NNN: the issue's number</div>}
        </div>
      )}
    </div>
  );
}
