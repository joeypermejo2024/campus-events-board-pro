import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";

import { useAuth } from "../auth/AuthContext";
import { useToast } from "./Toasts";
import styles from "./AuthDialog.module.css";

export type AuthMode = "signin" | "signup" | "forgot" | "reset";

interface AuthDialogProps {
  open: boolean;
  initialMode?: AuthMode;
  resetToken?: string | null;
  onClose: () => void;
  onResetComplete?: () => void;
}

const TITLES: Record<AuthMode, string> = {
  signin: "Welcome back",
  signup: "Create your account",
  forgot: "Reset your password",
  reset: "Choose a new password",
};

const HINTS: Record<AuthMode, string> = {
  signin: "Sign in to RSVP or manage the events you organize.",
  signup: "A member account can RSVP to any event. Organizers get their own events.",
  forgot: "Enter your email and we will send a reset link if the account exists.",
  reset: "Pick something at least 10 characters long.",
};

export function AuthDialog({
  open,
  initialMode = "signin",
  resetToken = null,
  onClose,
  onResetComplete,
}: AuthDialogProps) {
  const { signIn, signUp, requestPasswordReset, resetPassword } = useAuth();
  const { notify } = useToast();
  const dialogRef = useRef<HTMLDialogElement>(null);
  const [mode, setMode] = useState<AuthMode>(initialMode);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }, [open]);

  useEffect(() => {
    if (!open) return;
    setMode(resetToken ? "reset" : initialMode);
    setError("");
    setNotice("");
    setPassword("");
  }, [open, initialMode, resetToken]);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");
    try {
      if (mode === "signin") {
        await signIn(email.trim(), password);
        notify("Signed in. Welcome back.");
        onClose();
      } else if (mode === "signup") {
        await signUp(email.trim(), password);
        notify("Account created. You are signed in.");
        onClose();
      } else if (mode === "forgot") {
        setNotice(await requestPasswordReset(email.trim()));
      } else if (resetToken) {
        setNotice(await resetPassword(resetToken, password));
        notify("Password updated. Sign in with the new one.");
        setPassword("");
        onResetComplete?.();
        setMode("signin");
      }
    } catch (cause: unknown) {
      setError(cause instanceof Error ? cause.message : "Something went wrong.");
    } finally {
      setBusy(false);
    }
  }

  const showTabs = mode === "signin" || mode === "signup";

  return (
    <dialog
      ref={dialogRef}
      className={styles.dialog}
      aria-labelledby="auth-title"
      onCancel={(event) => {
        event.preventDefault();
        if (!busy) onClose();
      }}
      onClick={(event) => {
        if (event.target === event.currentTarget && !busy) onClose();
      }}
    >
      <div className={styles.body}>
        <button
          type="button"
          className={styles.close}
          aria-label="Close"
          onClick={onClose}
          disabled={busy}
        >
          ×
        </button>
        <div className={styles.head}>
          <p className={styles.eyebrow}>Campus Events</p>
          <h2 id="auth-title" className={styles.title}>
            {TITLES[mode]}
          </h2>
          <p className={styles.hint}>{HINTS[mode]}</p>
        </div>

        {showTabs ? (
          <div className={styles.tabs} role="tablist" aria-label="Account action">
            <button
              type="button"
              role="tab"
              aria-selected={mode === "signin"}
              className={mode === "signin" ? styles.tabActive : styles.tab}
              onClick={() => setMode("signin")}
            >
              Sign in
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={mode === "signup"}
              className={mode === "signup" ? styles.tabActive : styles.tab}
              onClick={() => setMode("signup")}
            >
              Create account
            </button>
          </div>
        ) : null}

        <form className={styles.form} onSubmit={handleSubmit}>
          {mode !== "reset" ? (
            <label className={styles.field}>
              <span>Email</span>
              <input
                type="email"
                autoComplete="username"
                required
                value={email}
                onChange={(event) => setEmail(event.target.value)}
              />
            </label>
          ) : null}

          {mode !== "forgot" ? (
            <label className={styles.field}>
              <span>{mode === "reset" ? "New password" : "Password"}</span>
              <input
                type="password"
                autoComplete={mode === "signin" ? "current-password" : "new-password"}
                required
                minLength={mode === "signin" ? undefined : 10}
                value={password}
                onChange={(event) => setPassword(event.target.value)}
              />
              {mode === "signup" || mode === "reset" ? (
                <small>At least 10 characters.</small>
              ) : null}
            </label>
          ) : null}

          {error ? (
            <p className={styles.error} role="alert">
              {error}
            </p>
          ) : null}
          {notice ? <p className={styles.notice}>{notice}</p> : null}

          <button type="submit" className={styles.submit} disabled={busy}>
            {busy
              ? "Working…"
              : mode === "signin"
                ? "Sign in"
                : mode === "signup"
                  ? "Create account"
                  : mode === "forgot"
                    ? "Send reset link"
                    : "Update password"}
          </button>
        </form>

        <div className={styles.footer}>
          {mode === "signin" ? (
            <button type="button" className={styles.link} onClick={() => setMode("forgot")}>
              Forgot your password?
            </button>
          ) : null}
          {mode === "forgot" ? (
            <button type="button" className={styles.link} onClick={() => setMode("signin")}>
              Back to sign in
            </button>
          ) : null}
          {mode === "reset" ? (
            <button type="button" className={styles.link} onClick={onClose}>
              Cancel
            </button>
          ) : null}
        </div>
      </div>
    </dialog>
  );
}
