// SPDX-License-Identifier: Apache-2.0
import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AppContext, type AppState } from "../app-context";
import { card, detail, status } from "../fixtures";
import { defaultFilters } from "../lib/filters";
import type { ProjectT } from "../types";
import { Panel } from "./Panel";

const projects: ProjectT[] = [{
  name: "x", process: "shipped", stages: [{ id: "submitted", title: "Second" }],
}];

function open(fetchMock: ReturnType<typeof vi.fn>) {
  vi.stubGlobal("fetch", fetchMock);
  const state: AppState = {
    status: status(), patches: [card("n", { project: "x", stage: "submitted" })], projects,
    filters: defaultFilters, route: { name: "n", tab: "process" }, clockOffset: 0,
    navigate: vi.fn(), reloadPatches: async () => {}, runAction: vi.fn(),
  };
  return render(
    <AppContext.Provider value={state}><Panel height={300} onResize={() => {}} onResizeEnd={() => {}} /></AppContext.Provider>,
  );
}
const json = (status: number, body: unknown) => ({ ok: status < 400, status, json: async () => body });
afterEach(() => vi.unstubAllGlobals());

describe("Process tab", () => {
  it("fetches the project's note, shows the user label and highlights the stage's section", async () => {
    const f = vi.fn(async (url: string) => url.includes("/process")
      ? json(200, { project: "x", source: "user", text: "## First\n\na\n\n## Second\n\nb", sections: ["First", "Second"] })
      : json(200, detail("n")));
    const { container } = open(f);
    expect(await screen.findByText("your own note")).toBeTruthy();
    expect(f.mock.calls.map((c) => c[0])).toContain("/api/projects/x/process");
    expect(container.querySelector("section.cur")?.id).toBe("second");
  });
  it("says there is no note on a 404", async () => {
    const f = vi.fn(async (url: string) => url.includes("/process")
      ? json(404, { error: "no process note for x" }) : json(200, detail("n")));
    open(f);
    expect(await screen.findByText("No process note for x")).toBeTruthy();
  });
});
