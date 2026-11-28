import type { SortField, SortOrder } from "../api/types";
import styles from "./SortSelect.module.css";

interface SortOption {
  value: string;
  label: string;
  sort: SortField;
  order: SortOrder;
}

const OPTIONS: readonly SortOption[] = [
  { value: "date:asc", label: "Date · soonest first", sort: "date", order: "asc" },
  { value: "date:desc", label: "Date · latest first", sort: "date", order: "desc" },
  { value: "title:asc", label: "Title · A to Z", sort: "title", order: "asc" },
  { value: "title:desc", label: "Title · Z to A", sort: "title", order: "desc" },
  { value: "created_at:desc", label: "Recently added", sort: "created_at", order: "desc" },
];

interface SortSelectProps {
  sort: SortField;
  order: SortOrder;
  onChange: (sort: SortField, order: SortOrder) => void;
}

export function SortSelect({ sort, order, onChange }: SortSelectProps) {
  return (
    <label className={styles.wrap}>
      <span className={styles.label}>Sort</span>
      <select
        className={styles.select}
        value={`${sort}:${order}`}
        onChange={(event) => {
          const option = OPTIONS.find((item) => item.value === event.target.value);
          if (option) onChange(option.sort, option.order);
        }}
      >
        {OPTIONS.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </label>
  );
}
