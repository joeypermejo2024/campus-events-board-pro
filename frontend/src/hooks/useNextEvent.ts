import { useCallback, useEffect, useState } from "react";

import { eventsApi } from "../api/client";
import type { EventItem } from "../api/types";

export function useNextEvent() {
  const [event, setEvent] = useState<EventItem | null>(null);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    eventsApi
      .next(controller.signal)
      .then((next) => {
        if (!controller.signal.aborted) setEvent(next);
      })
      .catch(() => {
        if (!controller.signal.aborted) setEvent(null);
      });
    return () => controller.abort();
  }, [reloadKey]);

  const refresh = useCallback(() => setReloadKey((key) => key + 1), []);

  return { event, refresh };
}
