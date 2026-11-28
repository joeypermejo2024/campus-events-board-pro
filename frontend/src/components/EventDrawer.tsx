import { useEffect, useRef } from "react";

import type { EventItem } from "../api/types";
import { formatLongDate, isPastDate } from "../utils/dates";
import styles from "./EventDrawer.module.css";

interface EventDrawerProps {
  open: boolean;
  event: EventItem | null;
  signedIn: boolean;
  canManage: boolean;
  busy: boolean;
  onClose: () => void;
  onRsvp: (event: EventItem) => void;
  onCancelRsvp: (event: EventItem) => void;
  onSignIn: () => void;
  onDelete: (event: EventItem) => void;
}

export function EventDrawer({
  open,
  event,
  signedIn,
  canManage,
  busy,
  onClose,
  onRsvp,
  onCancelRsvp,
  onSignIn,
  onDelete,
}: EventDrawerProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (open && event && !dialog.open) dialog.showModal();
    if ((!open || !event) && dialog.open) dialog.close();
  }, [open, event]);

  if (!event) return <dialog ref={dialogRef} className={styles.sheet} />;

  const ended = isPastDate(event.date);
  const going = event.my_rsvp === "going";
  const percent =
    event.capacity && event.capacity > 0
      ? Math.min(100, Math.round((event.registered_count / event.capacity) * 100))
      : 0;

  return (
    <dialog
      ref={dialogRef}
      className={styles.sheet}
      aria-labelledby="event-drawer-title"
      onCancel={(cancelEvent) => {
        cancelEvent.preventDefault();
        if (!busy) onClose();
      }}
      onClick={(click) => {
        // Clicking the backdrop targets the <dialog> element itself.
        if (click.target === dialogRef.current && !busy) onClose();
      }}
    >
      <div className={styles.inner}>
        <header className={styles.top}>
          <div className={styles.tags}>
            {event.category ? (
              <span
                className={styles.category}
                style={{
                  color: event.category.color,
                  borderColor: `${event.category.color}55`,
                  background: `${event.category.color}14`,
                }}
              >
                {event.category.name}
              </span>
            ) : null}
            {canManage ? <span className={styles.ownerTag}>You organize this</span> : null}
          </div>
          <button
            type="button"
            className={styles.close}
            aria-label="Close details"
            onClick={onClose}
          >
            ×
          </button>
        </header>

        <h2 id="event-drawer-title" className={styles.title}>
          {event.title}
        </h2>

        <dl className={styles.meta}>
          <div>
            <dt>When</dt>
            <dd>{formatLongDate(event.date)}</dd>
          </div>
          <div>
            <dt>Where</dt>
            <dd>{event.venue}</dd>
          </div>
        </dl>

        <p className={styles.description}>
          {event.description || "No description was provided for this event."}
        </p>

        <section className={styles.capacity} aria-label="Attendance">
          <div className={styles.capacityText}>
            <strong>{event.registered_count}</strong> going
            {event.capacity ? (
              <span> · {event.capacity} spots</span>
            ) : (
              <span> · open attendance</span>
            )}
          </div>
          {event.capacity ? (
            <div className={styles.meter} aria-hidden="true">
              <span style={{ width: `${percent}%` }} />
            </div>
          ) : null}
        </section>

        <footer className={styles.footer}>
          {ended ? (
            <p className={styles.note}>This event has already taken place.</p>
          ) : going ? (
            <>
              <p className={styles.note}>You&apos;re on the guest list.</p>
              <button
                type="button"
                className={styles.cancelRsvp}
                onClick={() => onCancelRsvp(event)}
                disabled={busy}
              >
                {busy ? "Cancelling…" : "Cancel RSVP"}
              </button>
            </>
          ) : event.is_full ? (
            <p className={styles.note}>This event is full. Check back in case a spot opens.</p>
          ) : signedIn ? (
            <button
              type="button"
              className={styles.rsvp}
              onClick={() => onRsvp(event)}
              disabled={busy}
            >
              {busy ? "Saving…" : "RSVP to this event"}
            </button>
          ) : (
            <button type="button" className={styles.rsvp} onClick={onSignIn}>
              Sign in to RSVP
            </button>
          )}

          {canManage ? (
            <button
              type="button"
              className={styles.delete}
              onClick={() => onDelete(event)}
              disabled={busy}
            >
              Delete event
            </button>
          ) : null}
        </footer>
      </div>
    </dialog>
  );
}
