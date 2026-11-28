import type { EventItem, User } from "../api/types";
import type { LoadStatus } from "../hooks/useEvents";
import { EventCard } from "./EventCard";
import styles from "./EventsGrid.module.css";

interface EventsGridProps {
  events: EventItem[];
  status: LoadStatus;
  error: string;
  search: string;
  hasFilters: boolean;
  user: User | null;
  busyEventId: string | null;
  onOpen: (event: EventItem) => void;
  onRsvp: (event: EventItem) => void;
  onSignIn: () => void;
  onRetry: () => void;
  onClearFilters: () => void;
}

export function EventsGrid({
  events,
  status,
  error,
  search,
  hasFilters,
  user,
  busyEventId,
  onOpen,
  onRsvp,
  onSignIn,
  onRetry,
  onClearFilters,
}: EventsGridProps) {
  if (status === "error") {
    return (
      <div className={styles.state} role="alert">
        <p className={styles.stateTitle}>Events could not be loaded</p>
        <p className={styles.stateText}>{error}</p>
        <button type="button" className={styles.retry} onClick={onRetry}>
          Try again
        </button>
      </div>
    );
  }

  if (status === "loading" && events.length === 0) {
    return (
      <div className={styles.grid} aria-busy="true">
        <span className="visually-hidden">Loading events…</span>
        {Array.from({ length: 6 }, (_, index) => (
          <div key={index} className={styles.skeleton} />
        ))}
      </div>
    );
  }

  if (events.length === 0) {
    return (
      <div className={styles.state}>
        <p className={styles.stateTitle}>
          {hasFilters ? `No events match ${search ? `“${search}”` : "those filters"}` : "No events yet"}
        </p>
        <p className={styles.stateText}>
          {hasFilters
            ? "Try a shorter search or clear the filters."
            : "Organizers can publish the first event from the panel on the left."}
        </p>
        {hasFilters ? (
          <button type="button" className={styles.retry} onClick={onClearFilters}>
            Clear filters
          </button>
        ) : null}
      </div>
    );
  }

  return (
    <div className={styles.grid}>
      {events.map((event) => (
        <EventCard
          key={event.id}
          event={event}
          canManage={
            user !== null && (user.role === "admin" || event.owner_id === user.id)
          }
          signedIn={user !== null}
          busy={busyEventId === event.id}
          onOpen={() => onOpen(event)}
          onRsvp={() => onRsvp(event)}
          onSignIn={onSignIn}
        />
      ))}
    </div>
  );
}
