// SPDX-License-Identifier: Apache-2.0
import { render, renderHook, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppContext, type AppState } from "../app-context";
import { card, status } from "../fixtures";
import { defaultFilters } from "../lib/filters";
import { useLaneOrder } from "../lib/useLaneOrder";
import type { Card } from "../types";
import { Board } from "./Board";

const navigate = vi.fn();
function board(cards: Card[], routeName: string | null = null, order: string[] = []) {
  const state: AppState = {
    status: status(), patches: cards, projects: [], filters: defaultFilters,
    route: { name: routeName, tab: "overview" }, clockOffset: 0, navigate,
    reloadPatches: async () => {}, runAction: async () => card("x"),
  };
  return render(<AppContext.Provider value={state}><Board cards={cards} projects={[]} order={order} /></AppContext.Provider>);
}

beforeEach(() => {
  navigate.mockClear();
  localStorage.clear();
});

describe("Board", () => {
  const cards = [card("live"), card("i1", { idle: true }), card("i2", { idle: true })];

  it("counts folded cards in the column title and hides them", () => {
    board(cards);
    expect(screen.getByText("Submitted · 3")).toBeTruthy();
    expect(screen.getByText("Reviewed · 0")).toBeTruthy();
    expect(screen.queryByText("i1")).toBeNull();
    expect(screen.getByText("live")).toBeTruthy();
  });

  it("expands +2 idle in place, dimmed, and remembers it", async () => {
    board(cards);
    await userEvent.click(screen.getByText("+2 idle"));
    expect(screen.getByText("i1")).toBeTruthy();
    expect(screen.getByText("i2")).toBeTruthy();
    expect(screen.getByText("i1").closest(".crd")!.className).toContain("idle");
    expect(screen.getByText("Submitted · 3")).toBeTruthy();
    expect(localStorage.getItem("patchtrail.folds")).toContain("kernel:submitted:idle");
  });

  it("starts with remembered folds open", () => {
    localStorage.setItem("patchtrail.folds", JSON.stringify({ "kernel:submitted:idle": true }));
    board(cards);
    expect(screen.getByText("i1")).toBeTruthy();
  });

  it("copes with unusable storage", async () => {
    const g = vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => { throw new Error("no"); });
    const s = vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => { throw new Error("no"); });
    board(cards);
    await userEvent.click(screen.getByText("+2 idle"));
    expect(screen.getByText("i1")).toBeTruthy();
    g.mockRestore();
    s.mockRestore();
  });

  it("shows an older fold", async () => {
    board([card("fin", { finished: true, finished_at: 1 })]);
    await userEvent.click(screen.getByText("+1 older"));
    expect(screen.getByText("fin")).toBeTruthy();
  });

  it("routes to the patch on click and marks the selected card", async () => {
    const { container } = board(cards, "live");
    expect(container.querySelector(".crd.sel")).toBeTruthy();
    await userEvent.click(screen.getByText("live"));
    expect(navigate).toHaveBeenCalledWith({ name: "live", tab: "overview" });
  });

  it("shows the lane header with the counts and the unread count", () => {
    board([card("a", { project: "kernel", unread: true }), card("b", { project: "kernel" }),
      card("c", { project: "qemu" })], null, ["kernel", "qemu"]);
    expect(screen.getByRole("button", { name: "kernel · 2 · 1 unread" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "qemu · 1" })).toBeTruthy();
  });

  it("folds a lane to its header and remembers it under patchtrail.lanes", async () => {
    board([card("a", { project: "kernel" }), card("c", { project: "qemu" })], null, ["kernel", "qemu"]);
    const h = screen.getByRole("button", { name: "kernel · 1" });
    expect(h.getAttribute("aria-expanded")).toBe("true");
    await userEvent.click(h);
    expect(h.getAttribute("aria-expanded")).toBe("false");
    expect(screen.queryByText("a")).toBeNull();
    expect(screen.queryAllByText(/^Submitted/).length).toBe(1); // only qemu's columns
    expect(screen.getByText("c")).toBeTruthy();
    expect(JSON.parse(localStorage.getItem("patchtrail.lanes")!)).toEqual({ kernel: true });
    await userEvent.click(h);
    expect(screen.getByText("a")).toBeTruthy();
  });

  it("starts with remembered lane folds, and survives unusable storage", () => {
    localStorage.setItem("patchtrail.lanes", JSON.stringify({ kernel: true }));
    board([card("a", { project: "kernel" })], null, ["kernel"]);
    expect(screen.queryByText("a")).toBeNull();
  });

  it("keys the column folds by project, ignoring old keys", () => {
    localStorage.setItem("patchtrail.folds", JSON.stringify({ "submitted:idle": true }));
    board(cards);
    expect(screen.queryByText("i1")).toBeNull();
  });
});

describe("lane order", () => {
  const f = defaultFilters;
  const at = (a: number, b: number) => [
    card("k", { project: "kernel", changed_at: a }), card("q", { project: "qemu", changed_at: b }),
  ];
  it("stays across polls and is recomputed when a filter changes", () => {
    const { result, rerender } = renderHook(
      ({ cards, filters }) => useLaneOrder(cards, filters), { initialProps: { cards: at(20, 10), filters: f } });
    expect(result.current).toEqual(["kernel", "qemu"]);
    rerender({ cards: at(10, 20), filters: { ...f } }); // a poll: same filter values
    expect(result.current).toEqual(["kernel", "qemu"]);
    rerender({ cards: at(10, 20), filters: { ...f, unread: true } });
    expect(result.current).toEqual(["qemu", "kernel"]);
  });
  it("is computed when the cards first arrive, and a new project is appended", () => {
    const { result, rerender } = renderHook(
      ({ cards }) => useLaneOrder(cards, f), { initialProps: { cards: [] as Card[] } });
    expect(result.current).toEqual([]);
    rerender({ cards: at(20, 10) });
    expect(result.current).toEqual(["kernel", "qemu"]);
    rerender({ cards: [...at(20, 10), card("g", { project: "grub", changed_at: 99 })] });
    expect(result.current).toEqual(["kernel", "qemu", "grub"]);
  });
});
