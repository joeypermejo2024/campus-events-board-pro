import { useCallback, useEffect, useState } from "react";

import { eventsApi } from "../api/client";
import type { EventPage, EventQuery } from "../api/types";

export type LoadStatus = "loading" | "ready" | "error";

export function useEvents(query: EventQuery) {
  const { search, category, upcoming, sort, order, page, pageSize } = query;
  const [data, setData] = useState<EventPage | null>(null);
  const [status, setStatus] = useState<LoadStatus>("loading");
  const [error, setError] = useState("");
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    setStatus("loading");
    eventsApi
      .list(query, controller.signal)
      .then((pageData) => {
        setData(pageData);
        setStatus("ready");
        setError("");
      })
      .catch((cause: unknown) => {
        if (controller.signal.aborted) return;
        setStatus("error");
        setError(cause instanceof Error ? cause.message : "Something went wrong.");
      });
    return () => controller.abort();
  }, [search, category, upcoming, sort, order, page, pageSize, reloadKey]);

  const refresh = useCallback(() => setReloadKey((key) => key + 1), []);

  return { data, status, error, refresh };
}
