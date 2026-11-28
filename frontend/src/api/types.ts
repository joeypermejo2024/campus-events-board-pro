export type Role = "admin" | "organizer" | "member";
export type RsvpStatus = "going" | "cancelled";
export type SortField = "date" | "title" | "created_at";
export type SortOrder = "asc" | "desc";

export interface Category {
  id: string;
  slug: string;
  name: string;
  color: string;
}

export interface EventItem {
  id: string;
  title: string;
  date: string;
  venue: string;
  description: string;
  category: Category | null;
  capacity: number | null;
  registered_count: number;
  is_full: boolean;
  my_rsvp: RsvpStatus | null;
  owner_id: string;
  created_at: string;
}

export interface EventInput {
  title: string;
  date: string;
  venue: string;
  description: string;
  category_id: string | null;
  capacity: number | null;
}

export interface EventPage {
  items: EventItem[];
  total: number;
  page: number;
  page_size: number;
}

export interface EventQuery {
  search: string;
  category: string | null;
  upcoming: boolean;
  sort: SortField;
  order: SortOrder;
  page: number;
  pageSize: number;
}

export interface User {
  id: string;
  email: string;
  role: Role;
  created_at?: string;
}

export interface TokenPair {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
}

export interface Message {
  message: string;
}
