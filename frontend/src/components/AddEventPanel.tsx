import { useState } from "react";
import type { FormEvent } from "react";

import type { Category, EventInput, Role } from "../api/types";
import styles from "./AddEventPanel.module.css";

interface AddEventPanelProps {
  categories: Category[];
  role: Role;
  onCreate: (input: EventInput) => Promise<void>;
}

const EMPTY: EventInput = {
  title: "",
  date: "",
  venue: "",
  description: "",
  category_id: null,
  capacity: null,
};

export function AddEventPanel({ categories, role, onCreate }: AddEventPanelProps) {
  const [form, setForm] = useState<EventInput>(EMPTY);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  function update<K extends keyof EventInput>(field: K, value: EventInput[K]) {
    setForm((current) => ({ ...current, [field]: value }));
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    setError("");
    try {
      await onCreate(form);
      setForm(EMPTY);
    } catch (cause: unknown) {
      setError(cause instanceof Error ? cause.message : "Could not save the event.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <aside className={styles.panel} aria-labelledby="host-title">
      <h2 id="host-title" className={styles.title}>
        Host an event
      </h2>
      <p className={styles.hint}>
        {role === "admin"
          ? "As an admin you can create events and manage every event on the board."
          : "You own the events you publish and can see who is coming."}
      </p>

      <form className={styles.form} onSubmit={handleSubmit}>
        <label className={styles.field}>
          <span>Title</span>
          <input
            required
            minLength={3}
            maxLength={80}
            placeholder="Intro to stargazing"
            value={form.title}
            onChange={(event) => update("title", event.target.value)}
          />
        </label>

        <div className={styles.row}>
          <label className={styles.field}>
            <span>Date</span>
            <input
              type="date"
              required
              value={form.date}
              onChange={(event) => update("date", event.target.value)}
            />
          </label>
          <label className={styles.field}>
            <span>Venue</span>
            <input
              required
              minLength={2}
              maxLength={80}
              placeholder="Student union"
              value={form.venue}
              onChange={(event) => update("venue", event.target.value)}
            />
          </label>
        </div>

        <div className={styles.row}>
          <label className={styles.field}>
            <span>Category</span>
            <select
              value={form.category_id ?? ""}
              onChange={(event) => update("category_id", event.target.value || null)}
            >
              <option value="">No category</option>
              {categories.map((category) => (
                <option key={category.id} value={category.id}>
                  {category.name}
                </option>
              ))}
            </select>
          </label>
          <label className={styles.field}>
            <span>
              Capacity <small>(optional)</small>
            </span>
            <input
              type="number"
              min={1}
              max={10000}
              placeholder="Unlimited"
              value={form.capacity ?? ""}
              onChange={(event) =>
                update("capacity", event.target.value ? Number(event.target.value) : null)
              }
            />
          </label>
        </div>

        <label className={styles.field}>
          <span>
            Description <small>(optional)</small>
          </span>
          <textarea
            rows={3}
            maxLength={500}
            placeholder="What should people expect?"
            value={form.description}
            onChange={(event) => update("description", event.target.value)}
          />
        </label>

        {error ? (
          <p className={styles.error} role="alert">
            {error}
          </p>
        ) : null}

        <button type="submit" className={styles.submit} disabled={submitting}>
          {submitting ? "Publishing…" : "Publish event"}
        </button>
      </form>
    </aside>
  );
}
