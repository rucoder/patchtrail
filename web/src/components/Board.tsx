// SPDX-License-Identifier: Apache-2.0
import { useMemo, useState } from "react";
import { useApp } from "../app-context";
import { lanes } from "../lib/board";
import type { Card as CardT, ProjectT } from "../types";
import { Card } from "./Card";

const FOLDS = "patchtrail.folds"; // "project:stage:idle" / "project:stage:older" -> open
const LANES = "patchtrail.lanes"; // project -> folded
type Open = Record<string, boolean>;

function loadMap(key: string): Open {
  try {
    const v = JSON.parse(localStorage.getItem(key) ?? "{}");
    return v && typeof v === "object" && !Array.isArray(v) ? v : {};
  } catch {
    return {};
  }
}
function saveMap(key: string, o: Open) {
  try {
    localStorage.setItem(key, JSON.stringify(o));
  } catch {
    // storage unavailable: the folds just are not remembered
  }
}

export function Board({ cards, projects, order }: { cards: CardT[]; projects: ProjectT[]; order: string[] }) {
  const { route, navigate, clockOffset } = useApp();
  const [open, setOpen] = useState<Open>(() => loadMap(FOLDS));
  const [folded, setFolded] = useState<Open>(() => loadMap(LANES));
  const now = Date.now() / 1000 + clockOffset;
  const ls = useMemo(() => lanes(cards, projects, now, order), [cards, projects, now, order]);
  const toggle = (k: string) =>
    setOpen((o) => {
      const n = { ...o, [k]: !o[k] };
      saveMap(FOLDS, n);
      return n;
    });
  const toggleLane = (p: string) =>
    setFolded((o) => {
      const n = { ...o, [p]: !o[p] };
      saveMap(LANES, n);
      return n;
    });
  const select = (name: string) => navigate({ name, tab: "overview" });
  const draw = (c: CardT) => (
    <Card key={c.name} card={c} selected={route.name === c.name} onSelect={select} />
  );

  return (
    <div className="board">
      {ls.map((lane) => (
        <section className="lane" key={lane.project} data-project={lane.project}>
          <button type="button" className="lane-h" aria-expanded={!folded[lane.project]}
            onClick={() => toggleLane(lane.project)}>
            {lane.project} · {lane.total}{lane.unread > 0 ? ` · ${lane.unread} unread` : ""}
          </button>
          {!folded[lane.project] && (
            <div className="cols">
              {lane.columns.map((col) => {
                const total = col.cards.length + col.idle.length + col.older.length;
                const fold = (kind: "idle" | "older", list: CardT[]) => {
                  if (list.length === 0) return null;
                  const k = `${lane.project}:${col.stage}:${kind}`;
                  return (
                    <>
                      <button type="button" className="more" aria-expanded={!!open[k]} onClick={() => toggle(k)}>
                        +{list.length} {kind}
                      </button>
                      {open[k] && <div className={kind === "idle" ? "folded idle-fold" : "folded"}>{list.map(draw)}</div>}
                    </>
                  );
                };
                return (
                  <div className="col" key={col.stage} data-stage={col.stage}>
                    <div className="h">{col.title} · {total}</div>
                    {col.cards.map(draw)}
                    {fold("idle", col.idle)}
                    {fold("older", col.older)}
                  </div>
                );
              })}
            </div>
          )}
        </section>
      ))}
    </div>
  );
}
