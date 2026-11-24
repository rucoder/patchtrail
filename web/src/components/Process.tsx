// SPDX-License-Identifier: Apache-2.0
import { useEffect, useState } from "react";
import { ApiError, getProcess, type ProcessNote } from "../api";
import { useApp } from "../app-context";
import type { Card } from "../types";
import { Markdown } from "./Markdown";

/** The project's process note, the section for the card's stage highlighted. */
export function Process({ card }: { card: Card }) {
  const { projects } = useApp();
  const [note, setNote] = useState<ProcessNote | null>(null);
  const [error, setError] = useState<string | null>(null);
  const project = card.project;
  useEffect(() => {
    let live = true;
    setNote(null);
    setError(null);
    getProcess(project).then(
      (n) => { if (live) setNote(n); },
      (e) => {
        if (!live) return;
        setError(e instanceof ApiError && e.status === 404
          ? `No process note for ${project}`
          : e instanceof Error ? e.message : String(e));
      },
    );
    return () => { live = false; };
  }, [project]);

  const title = projects.find((p) => p.name === project)?.stages.find((s) => s.id === card.stage)?.title ?? null;
  if (error) return <div className="muted" role="alert">{error}</div>;
  if (!note) return <div className="muted">Loading…</div>;
  return (
    <div className="process">
      {note.source === "user" && <div className="muted">your own note</div>}
      <Markdown text={note.text} highlight={title} />
    </div>
  );
}
