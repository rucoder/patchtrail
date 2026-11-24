// SPDX-License-Identifier: Apache-2.0
import type { CSSProperties } from "react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { act, getPatches, getProjects, getStatus } from "./api";
import { AppContext, type AppState } from "./app-context";
import { Board } from "./components/Board";
import { Panel } from "./components/Panel";
import { TopBar } from "./components/TopBar";
import { defaultFilters, visible, type Filters } from "./lib/filters";
import { useLaneOrder } from "./lib/useLaneOrder";
import { loadPanelHeight, savePanelHeight } from "./lib/panel";
import { parseRoute, routePath, type Route } from "./lib/route";
import type { Card, ProjectT, Status } from "./types";

export const POLL_BUSY_MS = 2000; // while a fetch is running or starting
export const POLL_IDLE_MS = 30000;

export function App() {
  const [status, setStatus] = useState<Status | null>(null);
  const [patches, setPatches] = useState<Card[]>([]);
  const [projects, setProjects] = useState<ProjectT[]>([]);
  const [filters, setFilters] = useState<Filters>(defaultFilters);
  const [route, setRoute] = useState<Route>(() => parseRoute(location.pathname));

  const [panelH, setPanelH] = useState(loadPanelHeight);
  const [clockOffset, setClockOffset] = useState(0); // server clock minus ours, seconds
  const [connError, setConnError] = useState<string | null>(null);
  const issued = useRef(0); // sequence of status requests and fresh statuses
  const applied = useRef(0); // newest sequence applied so far

  const applyStatus = useCallback((s: Status, seq: number) => {
    if (seq <= applied.current) return; // a stale reply must not overwrite a newer one
    applied.current = seq;
    setStatus(s);
    setClockOffset(s.now - Date.now() / 1000);
  }, []);
  const refreshStatus = useCallback(async () => {
    const seq = ++issued.current;
    try {
      applyStatus(await getStatus(), seq);
      setConnError(null);
    } catch (e) {
      // keep the last status; the next poll retries
      setConnError(e instanceof Error ? e.message : String(e));
    }
  }, [applyStatus]);
  const onStatus = useCallback((s: Status) => applyStatus(s, ++issued.current), [applyStatus]);
  const reloadPatches = useCallback(async () => {
    try {
      setPatches((await getPatches()).patches);
      setConnError(null);
    } catch (e) {
      setConnError(e instanceof Error ? e.message : String(e));
    }
  }, []);

  const asked = useRef(new Set<string>()); // unknown projects the server was already asked about
  const loadProjects = useCallback(async () => {
    try {
      setProjects((await getProjects()).projects);
    } catch (e) {
      setConnError(e instanceof Error ? e.message : String(e));
    }
  }, []);
  useEffect(() => {
    void loadProjects();
  }, [loadProjects]);
  useEffect(() => {
    // a card names a project the list lacks: load the list again, once per such project
    const known = new Set(projects.map((p) => p.name));
    const unknown = patches.map((c) => c.project).filter((p) => !known.has(p) && !asked.current.has(p));
    if (unknown.length === 0) return;
    unknown.forEach((p) => asked.current.add(p));
    void loadProjects();
  }, [patches, projects, loadProjects]);

  const busy = !!status?.running || !!status?.starting;
  useEffect(() => {
    void refreshStatus();
  }, [refreshStatus]);
  useEffect(() => {
    const t = setInterval(() => void refreshStatus(), busy ? POLL_BUSY_MS : POLL_IDLE_MS);
    return () => clearInterval(t);
  }, [busy, refreshStatus]);

  // The list: every 30 s, and when a run starts or ends. last_run only follows full runs
  // that went ok; a lore-only run (Add thread, an agent) or a failed one ends without it.
  const runKey = `${status?.last_run?.id ?? ""}:${status?.running?.id ?? ""}`;
  useEffect(() => {
    void reloadPatches();
  }, [reloadPatches, runKey]);
  useEffect(() => {
    const t = setInterval(() => void reloadPatches(), POLL_IDLE_MS);
    return () => clearInterval(t);
  }, [reloadPatches]);

  useEffect(() => {
    const onPop = () => setRoute(parseRoute(location.pathname));
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);

  const navigate = useCallback((r: Route) => {
    history.pushState(null, "", routePath(r));
    setRoute(r);
  }, []);

  const runAction: AppState["runAction"] = useCallback(
    async (name, action, body) => {
      try {
        return await act(name, action, body);
      } finally {
        await reloadPatches();
      }
    },
    [reloadPatches],
  );

  const state: AppState = useMemo(
    () => ({ status, patches, projects, filters, route, navigate, reloadPatches, runAction, clockOffset }),
    [status, patches, projects, filters, route, navigate, reloadPatches, runAction, clockOffset],
  );
  const shown = useMemo(() => visible(patches, filters), [patches, filters]);

  const order = useLaneOrder(shown, filters);

  return (
    <AppContext.Provider value={state}>
      <div className="pt" style={{ "--panel-h": route.name ? `${panelH + 6}px` : "0px" } as CSSProperties}>
        <TopBar
          status={status}
          patches={patches}
          filters={filters}
          onFilters={setFilters}
          onStatus={onStatus}
          connError={connError}
          clockOffset={clockOffset}
          onRefresh={() => void refreshStatus()}
          onAdded={(name) => {
            void reloadPatches();
            navigate({ name, tab: "overview" });
          }}
        />
        <Board cards={shown} projects={projects} order={order} />
        <Panel height={panelH} onResize={setPanelH} onResizeEnd={(h) => { setPanelH(h); savePanelHeight(h); }} />
      </div>
    </AppContext.Provider>
  );
}
