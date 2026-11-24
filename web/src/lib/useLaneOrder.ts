// SPDX-License-Identifier: Apache-2.0
import { useState } from "react";
import type { Card } from "../types";
import { laneOrder } from "./board";
import type { Filters } from "./filters";

const same = (a: Filters, b: Filters) =>
  a.project === b.project && a.unread === b.unread && a.turn === b.turn && a.view === b.view;

/**
 * The lane order: computed when the cards first arrive and whenever the filters change, so a
 * poll never reshuffles the lanes. A project that shows up later is appended.
 */
export function useLaneOrder(cards: Card[], filters: Filters): string[] {
  const [st, setSt] = useState({ filters, order: laneOrder(cards) });
  let next = st;
  if (!same(st.filters, filters)) {
    next = { filters, order: laneOrder(cards) };
  } else {
    const fresh = laneOrder(cards.filter((c) => !st.order.includes(c.project)));
    if (fresh.length > 0) next = { filters: st.filters, order: [...st.order, ...fresh] };
  }
  if (next !== st) setSt(next);
  return next.order;
}
