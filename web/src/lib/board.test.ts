// SPDX-License-Identifier: Apache-2.0
import { describe, expect, it } from "vitest";
import { card } from "../fixtures";
import type { ProjectT } from "../types";
import { columns, laneOrder, lanes, MAIL_STAGES } from "./board";

const NOW = 100 * 86400;
const day = (n: number) => NOW - n * 86400;
const col = (cs: ReturnType<typeof columns>, s: string) => cs.find((c) => c.stage === s)!;
const stages = (ids: string[]) => ids.map((id) => ({ id, title: id.toUpperCase() }));
const S = stages(["submitted", "reviewed"]);
const proj = (name: string, ids: string[]): ProjectT => ({ name, stages: stages(ids), process: null });
const names = (l: { name: string }[]) => l.map((c) => c.name);

describe("columns", () => {
  it("makes one column per stage, in order, with titles", () => {
    const cs = columns([], stages(["submitted", "reviewed", "backports"]), NOW);
    expect(cs.map((c) => [c.stage, c.title])).toEqual(
      [["submitted", "SUBMITTED"], ["reviewed", "REVIEWED"], ["backports", "BACKPORTS"]]);
  });

  it("assigns each card to its stage column; an unknown stage goes in the first", () => {
    const cs = columns([card("a", { stage: "reviewed" }), card("b", { stage: "released" }),
      card("c", { stage: "unknown" })], stages(["submitted", "reviewed", "released"]), NOW);
    expect(names(col(cs, "reviewed").cards)).toEqual(["a"]);
    expect(names(col(cs, "released").cards)).toEqual(["b"]);
    expect(names(col(cs, "submitted").cards)).toEqual(["c"]);
  });

  it("orders unread first, then newest activity", () => {
    const cs = columns([
      card("old", { last_activity: 10 }), card("new", { last_activity: 30 }),
      card("unr", { unread: true, last_activity: 5 }),
    ], S, NOW);
    expect(names(col(cs, "submitted").cards)).toEqual(["unr", "new", "old"]);
  });

  it("folds finished cards after 30 days, not before", () => {
    const cs = columns([
      card("d29", { finished: true, finished_at: day(29) }),
      card("d31", { finished: true, finished_at: day(31) }),
      card("nf", { finished: false, finished_at: day(40) }),
    ], S, NOW);
    const c = col(cs, "submitted");
    expect(names(c.older)).toEqual(["d31"]);
    expect(names(c.cards).sort()).toEqual(["d29", "nf"]);
  });

  it("folds read idle cards; an unread idle card stays in view", () => {
    const cs = columns([
      card("idle", { idle: true }), card("unr", { idle: true, unread: true }), card("act"),
    ], S, NOW);
    const c = col(cs, "submitted");
    expect(names(c.idle)).toEqual(["idle"]);
    expect(names(c.cards).sort()).toEqual(["act", "unr"]);
  });

  it("never folds an unread finished card as older", () => {
    const cs = columns([
      card("unr", { finished: true, finished_at: day(60), unread: true }),
      card("read", { finished: true, finished_at: day(60) }),
    ], S, NOW);
    const c = col(cs, "submitted");
    expect(names(c.older)).toEqual(["read"]);
    expect(names(c.cards)).toEqual(["unr"]);
  });

  it("never puts a card in both folds", () => {
    const cs = columns([card("x", { idle: true, finished: true, finished_at: day(60) })], S, NOW);
    const c = col(cs, "submitted");
    expect(names(c.older)).toEqual(["x"]);
    expect(c.idle).toEqual([]);
    expect(c.cards).toEqual([]);
  });
});

describe("lanes", () => {
  const projects = [proj("kernel", ["submitted", "applied"]), proj("virtio-spec", ["submitted", "ballot", "merged"])];
  const cs = [
    card("k1", { project: "kernel", stage: "applied" }),
    card("v1", { project: "virtio-spec", stage: "ballot" }),
    card("v2", { project: "virtio-spec", stage: "nonsense", unread: true }),
  ];

  it("gives two projects their own columns", () => {
    const ls = lanes(cs, projects, NOW, ["kernel", "virtio-spec"]);
    expect(ls.map((l) => l.project)).toEqual(["kernel", "virtio-spec"]);
    expect(ls[0].columns.map((c) => c.stage)).toEqual(["submitted", "applied"]);
    expect(ls[1].columns.map((c) => c.stage)).toEqual(["submitted", "ballot", "merged"]);
    expect(names(ls[1].columns[1].cards)).toEqual(["v1"]);
    expect([ls[0].total, ls[0].unread, ls[1].total, ls[1].unread]).toEqual([1, 0, 2, 1]);
  });

  it("puts an unknown stage in the first column", () => {
    const ls = lanes(cs, projects, NOW, ["virtio-spec"]);
    expect(names(ls.find((l) => l.project === "virtio-spec")!.columns[0].cards)).toEqual(["v2"]);
  });

  it("gives a project missing from the list the mail-only columns", () => {
    const ls = lanes([card("x", { project: "grub", stage: "accepted" })], projects, NOW, []);
    expect(ls[0].columns.map((c) => [c.stage, c.title])).toEqual(
      [["submitted", "Submitted"], ["reviewed", "Reviewed"], ["accepted", "Accepted"]]);
    expect(MAIL_STAGES.length).toBe(3);
    expect(names(ls[0].columns[2].cards)).toEqual(["x"]);
  });

  it("makes lanes only for projects with cards, in order, the rest after by laneOrder", () => {
    const more = [...cs, card("g", { project: "grub", changed_at: 50 }), card("q", { project: "qemu", changed_at: 90 })];
    expect(lanes(more, projects, NOW, ["virtio-spec"]).map((l) => l.project))
      .toEqual(["virtio-spec", "qemu", "grub", "kernel"]);
  });

  it("folds per lane: an unread card never folds", () => {
    const ls = lanes([
      card("a", { project: "kernel", idle: true }), card("b", { project: "kernel", idle: true, unread: true }),
      card("c", { project: "virtio-spec", idle: true }),
    ], projects, NOW, ["kernel", "virtio-spec"]);
    expect(names(ls[0].columns[0].idle)).toEqual(["a"]);
    expect(names(ls[0].columns[0].cards)).toEqual(["b"]);
    expect(names(ls[1].columns[0].idle)).toEqual(["c"]);
  });
});

describe("laneOrder", () => {
  it("sorts projects by newest changed_at, ties by name", () => {
    const cs = [
      card("a", { project: "b", changed_at: 10 }), card("b", { project: "a", changed_at: 10 }),
      card("c", { project: "c", changed_at: 20 }), card("d", { project: "c", changed_at: 5 }),
      card("e", { project: "z", changed_at: null }),
    ];
    expect(laneOrder(cs)).toEqual(["c", "a", "b", "z"]);
  });
});
