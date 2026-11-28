import type { Category } from "../api/types";
import styles from "./CategoryChips.module.css";

interface CategoryChipsProps {
  categories: Category[];
  selected: string | null;
  onSelect: (slug: string | null) => void;
}

export function CategoryChips({ categories, selected, onSelect }: CategoryChipsProps) {
  if (categories.length === 0) return null;

  return (
    <nav className={styles.wrap} aria-label="Filter events by category">
      <button
        type="button"
        className={selected === null ? styles.active : styles.chip}
        aria-pressed={selected === null}
        onClick={() => onSelect(null)}
      >
        All events
      </button>
      {categories.map((category) => {
        const isActive = selected === category.slug;
        return (
          <button
            key={category.id}
            type="button"
            className={isActive ? styles.active : styles.chip}
            aria-pressed={isActive}
            onClick={() => onSelect(isActive ? null : category.slug)}
          >
            <span className={styles.dot} style={{ backgroundColor: category.color }} />
            {category.name}
          </button>
        );
      })}
    </nav>
  );
}
