import type {
  Category,
  EventInput,
  EventItem,
  EventPage,
  EventQuery,
  Message,
  TokenPair,
  User,
} from "./types";

const API_BASE = "/api/v1";
const ACCESS_KEY = "campus-events-access";
const REFRESH_KEY = "campus-events-refresh";

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: Array<{ field: string; message: string }>;

  constructor(
    message: string,
    status: number,
    code = "http_error",
    details: Array<{ field: string; message: string }> = [],
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export const tokenStore = {
  getAccess(): string | null {
    return window.localStorage.getItem(ACCESS_KEY);
  },
  getRefresh(): string | null {
    return window.localStorage.getItem(REFRESH_KEY);
  },
  set(pair: TokenPair): void {
    window.localStorage.setItem(ACCESS_KEY, pair.access_token);
    window.localStorage.setItem(REFRESH_KEY, pair.refresh_token);
  },
  clear(): void {
    window.localStorage.removeItem(ACCESS_KEY);
    window.localStorage.removeItem(REFRESH_KEY);
  },
};

interface ErrorEnvelope {
  error?: {
    code?: string;
    message?: string;
    details?: Array<{ field: string; message: string }>;
  };
  detail?: unknown;
}

async function readError(response: Response, fallback: string): Promise<ApiError> {
  const body = (await response.json().catch(() => null)) as ErrorEnvelope | null;
  const envelope = body?.error;
  if (envelope?.message) {
    return new ApiError(
      envelope.message,
      response.status,
      envelope.code ?? "http_error",
      envelope.details ?? [],
    );
  }
  if (typeof body?.detail === "string") {
    return new ApiError(body.detail, response.status);
  }
  return new ApiError(`${fallback} (${response.status})`, response.status);
}

// Several requests can fail with 401 at the same moment. They all wait on one
// refresh call so the rotating token is not spent twice.
let refreshInFlight: Promise<boolean> | null = null;

function refreshAccessToken(): Promise<boolean> {
  if (!refreshInFlight) {
    refreshInFlight = performRefresh().finally(() => {
      refreshInFlight = null;
    });
  }
  return refreshInFlight;
}

async function performRefresh(): Promise<boolean> {
  const refreshToken = tokenStore.getRefresh();
  if (!refreshToken) return false;

  try {
    const response = await fetch(`${API_BASE}/auth/refresh`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: refreshToken }),
    });
    if (!response.ok) {
      tokenStore.clear();
      return false;
    }
    tokenStore.set((await response.json()) as TokenPair);
    return true;
  } catch {
    return false;
  }
}

async function request<T>(
  path: string,
  init: RequestInit = {},
  options: { auth?: boolean; retry?: boolean } = {},
): Promise<T> {
  const { auth = false, retry = true } = options;
  const headers = new Headers(init.headers);
  if (init.body !== undefined) headers.set("Content-Type", "application/json");
  if (auth) {
    const token = tokenStore.getAccess();
    if (token) headers.set("Authorization", `Bearer ${token}`);
  }

  const response = await fetch(`${API_BASE}${path}`, { ...init, headers });

  if (response.status === 401 && auth && retry && tokenStore.getRefresh()) {
    const refreshed = await refreshAccessToken();
    if (refreshed) return request<T>(path, init, { auth, retry: false });
    tokenStore.clear();
  }

  if (!response.ok) throw await readError(response, "Request failed.");
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

async function login(email: string, password: string): Promise<void> {
  const response = await fetch(`${API_BASE}/auth/login`, {
    method: "POST",
    body: new URLSearchParams({ username: email, password }),
  });
  if (!response.ok) throw await readError(response, "Could not sign in.");
  tokenStore.set((await response.json()) as TokenPair);
}

async function logout(): Promise<void> {
  const refreshToken = tokenStore.getRefresh();
  try {
    if (refreshToken) {
      await fetch(`${API_BASE}/auth/logout`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: refreshToken }),
      });
    }
  } finally {
    tokenStore.clear();
  }
}

export const authApi = {
  login,
  logout,
  register: (email: string, password: string) =>
    request<User>("/auth/register", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  me: () => request<User>("/auth/me", {}, { auth: true }),
  forgotPassword: (email: string) =>
    request<Message>("/auth/forgot-password", {
      method: "POST",
      body: JSON.stringify({ email }),
    }),
  resetPassword: (token: string, newPassword: string) =>
    request<Message>("/auth/reset-password", {
      method: "POST",
      body: JSON.stringify({ token, new_password: newPassword }),
    }),
};

export const eventsApi = {
  list(query: EventQuery, signal?: AbortSignal): Promise<EventPage> {
    const params = new URLSearchParams({
      search: query.search,
      sort: query.sort,
      order: query.order,
      page: String(query.page),
      page_size: String(query.pageSize),
      upcoming: String(query.upcoming),
    });
    if (query.category) params.set("category", query.category);
    return request<EventPage>(`/events?${params.toString()}`, { signal }, { auth: true });
  },
  next: (signal?: AbortSignal) =>
    request<EventItem | null>("/events/next", { signal }, { auth: true }),
  get: (id: string) => request<EventItem>(`/events/${id}`, {}, { auth: true }),
  create: (input: EventInput) =>
    request<EventItem>(
      "/events",
      { method: "POST", body: JSON.stringify(input) },
      { auth: true },
    ),
  remove: (id: string) =>
    request<void>(`/events/${id}`, { method: "DELETE" }, { auth: true }),
  rsvp: (id: string) =>
    request<EventItem>(`/events/${id}/rsvp`, { method: "PUT" }, { auth: true }),
  cancelRsvp: (id: string) =>
    request<void>(`/events/${id}/rsvp`, { method: "DELETE" }, { auth: true }),
};

export const categoriesApi = {
  list: (signal?: AbortSignal) =>
    request<Category[]>("/categories", { signal }),
};
