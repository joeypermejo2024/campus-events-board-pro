import { useAuth } from "../auth/AuthContext";
import { useToast } from "./Toasts";
import { SearchBar } from "./SearchBar";
import { ThemeToggle } from "./ThemeToggle";
import styles from "./Header.module.css";

interface HeaderProps {
  search: string;
  onSearchChange: (value: string) => void;
  onSignIn: () => void;
  onSignUp: () => void;
}

const ROLE_LABEL = {
  admin: "Admin",
  organizer: "Organizer",
  member: "Member",
} as const;

export function Header({ search, onSearchChange, onSignIn, onSignUp }: HeaderProps) {
  const { user, status, signOut } = useAuth();
  const { notify } = useToast();

  return (
    <header className={styles.header}>
      <div className={styles.inner}>
        <a className={styles.brand} href="#top">
          <span className={styles.mark} aria-hidden="true">
            CE
          </span>
          <span>
            <span className={styles.title}>Campus Events</span>
            <span className={styles.subtitle}>Pro Plus</span>
          </span>
        </a>

        <SearchBar value={search} onChange={onSearchChange} />

        <div className={styles.auth}>
          <ThemeToggle />
          {status === "loading" ? null : user ? (
            <>
              <span className={styles.who} title={user.email}>
                <span className={styles.avatar} aria-hidden="true">
                  {user.email.charAt(0).toUpperCase()}
                </span>
                <span className={styles.whoText}>
                  <span className={styles.email}>{user.email}</span>
                  <span className={styles.role}>{ROLE_LABEL[user.role]}</span>
                </span>
              </span>
              <button
                type="button"
                className={styles.ghost}
                onClick={async () => {
                  await signOut();
                  notify("Signed out.");
                }}
              >
                Sign out
              </button>
            </>
          ) : (
            <>
              <button type="button" className={styles.ghost} onClick={onSignIn}>
                Sign in
              </button>
              <button type="button" className={styles.primary} onClick={onSignUp}>
                Sign up
              </button>
            </>
          )}
        </div>
      </div>
    </header>
  );
}
