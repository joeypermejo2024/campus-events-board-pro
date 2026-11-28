export function parseDate(iso: string): Date {
  return new Date(`${iso}T00:00:00`);
}

export function dateParts(iso: string) {
  const parsed = parseDate(iso);
  return {
    month: parsed.toLocaleDateString(undefined, { month: "short" }),
    day: parsed.getDate(),
    weekday: parsed.toLocaleDateString(undefined, { weekday: "short" }),
  };
}

export function formatLongDate(iso: string): string {
  return parseDate(iso).toLocaleDateString(undefined, {
    weekday: "long",
    month: "long",
    day: "numeric",
    year: "numeric",
  });
}

export function isPastDate(iso: string): boolean {
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  return parseDate(iso) < today;
}
