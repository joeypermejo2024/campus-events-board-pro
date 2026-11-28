import type { EventItem } from "../api/types";
import { dateParts, isPastDate } from "../utils/dates";
import styles from "./EventCard.module.css";

interface EventCardProps {
  event: EventItem;
  canManage: boolean;
  signedIn: boolean;
  busy: boolean;
  onOpen: () => void;
  onRsvp: () => void;
  onSignIn: () => void;
}

export function EventCard({
  event,
  canManage,
  signedIn,
  busy,
  onOpen,
  onRsvp,
  onSignIn,
}: EventCardProps) {
  const date = dateParts(event.date);
  const ended = isPastDate(event.date);
  const going = event.my_rsvp === "going";
  const percent =
    event.capacity && event.capacity > 0
      ? Math.min(100, Math.round((event.registered_count / event.capacity) * 100))
      : 0;

  return (
    <article className={styles.card} onClick={onOpen}>
      <div className={styles.head}>
        <div
          className={styles.dateBadge}
          aria-label={`${date.weekday}, ${date.month} ${date.day}`}
        >
          <span className={styles.month}>{date.month}</span>
          <span className={styles.day}>{date.day}</span>
        </div>
        <div className={styles.headText}>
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
            {canManage ? <span className={styles.ownerTag}>Your event</span> : null}
          </div>
          <button type="button" className={styles.titleButton} onClick={onOpen}>
            {event.title}
          </button>
          <p className={styles.venue}>{event.venue}</p>
        </div>
      </div>

      {event.description ? <p className={styles.description}>{event.description}</p> : null}

      <div className={styles.capacity}>
        <div className={styles.capacityText}>
          <span>
            {event.capacity
              ? `${event.registered_count} / ${event.capacity} going`
              : `${event.registered_count} going · open attendance`}
          </span>
          {event.is_full ? <span className={styles.full}>Full</span> : null}
        </div>
        {event.capacity ? (
          <div className={styles.meter} aria-hidden="true">
            <span style={{ width: `${percent}%` }} />
          </div>
        ) : null}
      </div>

      <div className={styles.footer} onClick={(click) => click.stopPropagation()}>
        <span className={styles.weekday}>{date.weekday}</span>
        {ended ? (
          <span className={styles.ended}>Event ended</span>
        ) : going ? (
          <span className={styles.going}>✓ You&apos;re going</span>
        ) : event.is_full ? (
          <button type="button" className={styles.fullButton} disabled>
            Full
          </button>
        ) : signedIn ? (
          <button type="button" className={styles.rsvp} onClick={onRsvp} disabled={busy}>
            {busy ? "Saving…" : "RSVP"}
          </button>
        ) : (
          <button type="button" className={styles.signIn} onClick={onSignIn}>
            Sign in to RSVP
          </button>
        )}
      </div>
    </article>
  );
}
