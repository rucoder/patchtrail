// SPDX-License-Identifier: Apache-2.0
import type { Card, ProjectT } from "../types";

export const OLDER_DAYS = 30;

type StageT = ProjectT["stages"][number];
/** The columns of a project the server does not list: mail only. */
export const MAIL_STAGES: StageT[] = [
  { id: "submitted", title: "Submitted" },
  { id: "reviewed", title: "Reviewed" },
  { id: "accepted", title: "Accepted" },
];

export type Column = { stage: string; title: string; cards: Card[]; idle: Card[]; older: Card[] };
export type Lane = { project: string; columns: Column[]; total: number; unread: number };

const order = (a: Card, b: Card) =>
  Number(b.unread) - Number(a.unread) || b.last_activity - a.last_activity;

/**
 * Split the cards into one column per stage. A card whose stage is not declared goes in the
 * first column. `older` (finished more than 30 days ago) and `idle` (idle) are folds of read
 * cards: an unread card never folds. A card is in at most one list, older taking precedence.
 */
export function columns(cards: Card[], stages: StageT[], now: number): Column[] {
  const cutoff = now - OLDER_DAYS * 86400;
  const known = new Set(stages.map((s) => s.id));
  return stages.map(({ id, title }, i) => {
    const mine = cards
      .filter((c) => (known.has(c.stage) ? c.stage === id : i === 0))
      .sort(order);
    const isOlder = (c: Card) =>
      c.finished && c.finished_at !== null && c.finished_at < cutoff && !c.unread;
    const isIdle = (c: Card) => c.idle && !c.unread && !isOlder(c);
    return {
      stage: id,
      title,
      older: mine.filter(isOlder),
      idle: mine.filter(isIdle),
      cards: mine.filter((c) => !isOlder(c) && !isIdle(c)),
    };
  });
}

/** Projects by their newest change, newest first, ties by name. */
export function laneOrder(cards: Card[]): string[] {
  const newest = new Map<string, number>();
  for (const c of cards) newest.set(c.project, Math.max(newest.get(c.project) ?? -Infinity, c.changed_at ?? 0));
  return [...newest.keys()].sort((a, b) => newest.get(b)! - newest.get(a)! || (a < b ? -1 : a > b ? 1 : 0));
}

/** One lane per project that has cards: those in `order` first, the others after by laneOrder. */
export function lanes(cards: Card[], projects: ProjectT[], now: number, ord: string[]): Lane[] {
  const present = laneOrder(cards);
  const names = [...ord.filter((p) => present.includes(p)), ...present.filter((p) => !ord.includes(p))];
  return names.map((project) => {
    const mine = cards.filter((c) => c.project === project);
    const stages = projects.find((p) => p.name === project)?.stages ?? MAIL_STAGES;
    return {
      project,
      columns: columns(mine, stages, now),
      total: mine.length,
      unread: mine.filter((c) => c.unread).length,
    };
  });
}
