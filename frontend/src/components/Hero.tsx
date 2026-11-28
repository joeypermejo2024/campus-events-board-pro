import type { EventItem } from "../api/types";
import { dateParts, formatLongDate } from "../utils/dates";
import styles from "./Hero.module.css";

interface HeroProps {
  nextEvent: EventItem | null;
  totalEvents: number;
  categoryCount: number;
  isSignedIn: boolean;
  onOpenNext: (event: EventItem) => void;
  onSignUp: () => void;
}

export function Hero({
  nextEvent,
  totalEvents,
  categoryCount,
  isSignedIn,
  onOpenNext,
  onSignUp,
}: HeroProps) {
  const date = nextEvent ? dateParts(nextEvent.date) : null;

  return (
    <section className={styles.hero} aria-labelledby="hero-title">
      <div className={styles.inner}>
        <div className={styles.copy}>
          <p className={styles.eyebrow}>Campus Events · Pro Plus</p>
          <h1 id="hero-title" className={styles.heading}>
            Find your next
            <span className={styles.highlight}>campus moment.</span>
          </h1>
          <p className={styles.lede}>
            Workshops, talks, socials, and everything in between. Browse the board, save your
            spot, and show up.
          </p>

          <div className={styles.actions}>
            <a className={styles.primary} href="#events">
              Browse events
            </a>
            {!isSignedIn ? (
              <button type="button" className={styles.secondary} onClick={onSignUp}>
                Create an account
              </button>
            ) : null}
          </div>

          <dl className={styles.stats}>
            <div>
              <dt>Upcoming</dt>
              <dd>{totalEvents}</dd>
            </div>
            <div>
              <dt>Categories</dt>
              <dd>{categoryCount}</dd>
            </div>
            <div>
              <dt>RSVP</dt>
              <dd className={styles.statWord}>One tap</dd>
            </div>
          </dl>
        </div>

        <aside className={styles.spotlight} aria-label="Next event">
          <p className={styles.spotlightLabel}>Next up</p>
          {nextEvent && date ? (
            <>
              <div className={styles.cardHead}>
                <div className={styles.dateBadge} aria-hidden="true">
                  <span className={styles.month}>{date.month}</span>
                  <span className={styles.day}>{date.day}</span>
                </div>
                <div>
                  <h2 className={styles.cardTitle}>{nextEvent.title}</h2>
                  <p className={styles.cardMeta}>
                    {nextEvent.venue} · {formatLongDate(nextEvent.date)}
                  </p>
                </div>
              </div>
              <div className={styles.cardFoot}>
                <span className={styles.spots}>
                  {nextEvent.capacity
                    ? `${nextEvent.registered_count} / ${nextEvent.capacity} going`
                    : `${nextEvent.registered_count} going · open attendance`}
                </span>
                <button
                  type="button"
                  className={styles.cardButton}
                  onClick={() => onOpenNext(nextEvent)}
                >
                  View &amp; RSVP →
                </button>
              </div>
            </>
          ) : (
            <div className={styles.empty}>
              <p>No upcoming events yet.</p>
              <span>Sign in as an organizer to put the first one on the board.</span>
            </div>
          )}
        </aside>
      </div>
    </section>
  );
}
