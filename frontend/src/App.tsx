import { useCallback, useEffect, useRef, useState } from "react";

import { ApiError, eventsApi } from "./api/client";
import type { EventInput, EventItem, SortField, SortOrder } from "./api/types";
import { useAuth } from "./auth/AuthContext";
import { AddEventPanel } from "./components/AddEventPanel";
import { AuthDialog } from "./components/AuthDialog";
import type { AuthMode } from "./components/AuthDialog";
import { CategoryChips } from "./components/CategoryChips";
import { ConfirmDialog } from "./components/ConfirmDialog";
import { EventDrawer } from "./components/EventDrawer";
import { EventsGrid } from "./components/EventsGrid";
import { Header } from "./components/Header";
import { Hero } from "./components/Hero";
import { Pagination } from "./components/Pagination";
import { SortSelect } from "./components/SortSelect";
import { useToast } from "./components/Toasts";
import { useCategories } from "./hooks/useCategories";
import { useDebouncedValue } from "./hooks/useDebouncedValue";
import { useEvents } from "./hooks/useEvents";
import { useNextEvent } from "./hooks/useNextEvent";
import styles from "./App.module.css";

const PAGE_SIZE = 9;

export default function App() {
  const { user, canManageEvents } = useAuth();
  const { notify } = useToast();
  const categories = useCategories();
  const { event: nextEvent, refresh: refreshNext } = useNextEvent();

  const [searchInput, setSearchInput] = useState("");
  const search = useDebouncedValue(searchInput, 250);
  const [category, setCategory] = useState<string | null>(null);
  const [upcoming, setUpcoming] = useState(true);
  const [sort, setSort] = useState<SortField>("date");
  const [order, setOrder] = useState<SortOrder>("asc");
  const [page, setPage] = useState(1);

  const [selected, setSelected] = useState<EventItem | null>(null);
  const [busyEventId, setBusyEventId] = useState<string | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<EventItem | null>(null);
  const [deleting, setDeleting] = useState(false);

  const [resetToken, setResetToken] = useState<string | null>(() =>
    new URLSearchParams(window.location.search).get("reset_token"),
  );
  const [authOpen, setAuthOpen] = useState(resetToken !== null);
  const [authMode, setAuthMode] = useState<AuthMode>(resetToken ? "reset" : "signin");

  const { data, status, error, refresh } = useEvents({
    search,
    category,
    upcoming,
    sort,
    order,
    page,
    pageSize: PAGE_SIZE,
  });

  useEffect(() => {
    setPage(1);
  }, [search, category, upcoming, sort, order]);

  useEffect(() => {
    if (data && data.items.length === 0 && page > 1) {
      setPage((current) => Math.max(1, current - 1));
    }
  }, [data, page]);

  // When someone signs in or out, refresh the board so `my_rsvp` and the
  // personal stats match the new session.
  const userId = user?.id ?? null;
  const previousUserId = useRef<string | null>(null);
  const mounted = useRef(false);
  useEffect(() => {
    if (!mounted.current) {
      mounted.current = true;
      previousUserId.current = userId;
      return;
    }
    if (previousUserId.current === userId) return;
    previousUserId.current = userId;
    refresh();
    refreshNext();
    if (userId === null) setSelected(null);
  }, [userId, refresh, refreshNext]);

  function refreshBoard() {
    refresh();
    refreshNext();
  }

  function openAuth(mode: AuthMode) {
    setAuthMode(mode);
    setAuthOpen(true);
  }

  const clearResetToken = useCallback(() => {
    setResetToken(null);
    const url = new URL(window.location.href);
    url.searchParams.delete("reset_token");
    window.history.replaceState({}, "", url.toString());
  }, []);

  function closeAuth() {
    setAuthOpen(false);
    setAuthMode("signin");
    if (resetToken) clearResetToken();
  }

  function handleResetComplete() {
    clearResetToken();
    setAuthMode("signin");
  }

  async function reloadSelected(id: string) {
    try {
      const fresh = await eventsApi.get(id);
      setSelected((current) => (current?.id === id ? fresh : current));
    } catch {
      // The event may have been deleted meanwhile; keep the drawer unchanged.
    }
  }

  async function handleCreate(input: EventInput) {
    const created = await eventsApi.create(input);
    notify(`“${created.title}” is now on the board.`);
    setSearchInput("");
    setCategory(null);
    setUpcoming(true);
    setPage(1);
    refreshBoard();
  }

  async function handleRsvp(event: EventItem) {
    if (!user) {
      openAuth("signin");
      return;
    }
    setBusyEventId(event.id);
    try {
      const updated = await eventsApi.rsvp(event.id);
      setSelected((current) => (current?.id === updated.id ? updated : current));
      notify(`You're going to “${updated.title}”.`);
      refreshBoard();
    } catch (cause: unknown) {
      notify(
        cause instanceof ApiError ? cause.message : "Could not save your RSVP.",
        "error",
      );
      refreshBoard();
      void reloadSelected(event.id);
    } finally {
      setBusyEventId(null);
    }
  }

  async function handleCancelRsvp(event: EventItem) {
    setBusyEventId(event.id);
    try {
      await eventsApi.cancelRsvp(event.id);
      await reloadSelected(event.id);
      notify("RSVP cancelled.");
      refreshBoard();
    } catch (cause: unknown) {
      notify(
        cause instanceof ApiError ? cause.message : "Could not cancel your RSVP.",
        "error",
      );
    } finally {
      setBusyEventId(null);
    }
  }

  async function confirmDelete() {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await eventsApi.remove(deleteTarget.id);
      notify(`“${deleteTarget.title}” was deleted.`);
      setDeleteTarget(null);
      setSelected(null);
      refreshBoard();
    } catch (cause: unknown) {
      notify(
        cause instanceof ApiError ? cause.message : "Could not delete the event.",
        "error",
      );
    } finally {
      setDeleting(false);
    }
  }

  function clearFilters() {
    setSearchInput("");
    setCategory(null);
    setUpcoming(true);
    setPage(1);
  }

  const total = data?.total ?? 0;
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const hasFilters = search.trim() !== "" || category !== null || !upcoming;
  const canManageSelected =
    selected !== null &&
    user !== null &&
    (user.role === "admin" || selected.owner_id === user.id);

  return (
    <div className={styles.page} id="top">
      <a className="skip-link" href="#main-content">
        Skip to events
      </a>

      <Header
        search={searchInput}
        onSearchChange={setSearchInput}
        onSignIn={() => openAuth("signin")}
        onSignUp={() => openAuth("signup")}
      />

      <Hero
        nextEvent={nextEvent}
        totalEvents={total}
        categoryCount={categories.length}
        isSignedIn={user !== null}
        onOpenNext={setSelected}
        onSignUp={() => openAuth("signup")}
      />

      <main id="main-content" className={styles.main}>
        <section className={styles.content} aria-label="Events">
          <CategoryChips categories={categories} selected={category} onSelect={setCategory} />

          <div className={styles.toolbar}>
            <p className={styles.count}>
              {total} {total === 1 ? "event" : "events"}
              {hasFilters
                ? total === 1
                  ? " matches your filters"
                  : " match your filters"
                : " coming up"}
            </p>
            <div className={styles.toolbarRight}>
              <label className={styles.upcoming}>
                <input
                  type="checkbox"
                  checked={upcoming}
                  onChange={(event) => setUpcoming(event.target.checked)}
                />
                Upcoming only
              </label>
              <SortSelect
                sort={sort}
                order={order}
                onChange={(nextSort, nextOrder) => {
                  setSort(nextSort);
                  setOrder(nextOrder);
                }}
              />
            </div>
          </div>

          <EventsGrid
            events={data?.items ?? []}
            status={status}
            error={error}
            search={search}
            hasFilters={hasFilters}
            user={user}
            busyEventId={busyEventId}
            onOpen={setSelected}
            onRsvp={handleRsvp}
            onSignIn={() => openAuth("signin")}
            onRetry={refresh}
            onClearFilters={clearFilters}
          />

          <Pagination page={page} totalPages={totalPages} onPageChange={setPage} />
        </section>

        <aside className={styles.sidebar}>
          {canManageEvents && user ? (
            <AddEventPanel categories={categories} role={user.role} onCreate={handleCreate} />
          ) : (
            <div className={styles.info}>
              <p className={styles.infoEyebrow}>Your calendar</p>
              <h2 className={styles.infoTitle}>RSVP in one tap</h2>
              <p className={styles.infoText}>
                {user
                  ? "Open any event to save your spot. Capacity updates live, so you always know where you stand."
                  : "Create a free account to save your spot and keep your plans in one place."}
              </p>
              {!user ? (
                <button
                  type="button"
                  className={styles.infoButton}
                  onClick={() => openAuth("signup")}
                >
                  Create an account
                </button>
              ) : null}
              <ul className={styles.infoList}>
                <li>Browse by category</li>
                <li>See live capacity</li>
                <li>Cancel any time</li>
              </ul>
            </div>
          )}
        </aside>
      </main>

      <footer className={styles.footer}>
        <span>Campus Events Pro Plus</span>
        <span>React · FastAPI · PostgreSQL</span>
      </footer>

      <EventDrawer
        open={selected !== null}
        event={selected}
        signedIn={user !== null}
        canManage={canManageSelected}
        busy={selected !== null && busyEventId === selected.id}
        onClose={() => setSelected(null)}
        onRsvp={handleRsvp}
        onCancelRsvp={handleCancelRsvp}
        onSignIn={() => openAuth("signin")}
        onDelete={setDeleteTarget}
      />

      <AuthDialog
        open={authOpen}
        initialMode={authMode}
        resetToken={resetToken}
        onClose={closeAuth}
        onResetComplete={handleResetComplete}
      />

      <ConfirmDialog
        open={deleteTarget !== null}
        title="Delete this event?"
        message={
          deleteTarget
            ? `“${deleteTarget.title}” and its RSVPs will be removed permanently.`
            : ""
        }
        busy={deleting}
        onConfirm={confirmDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}
