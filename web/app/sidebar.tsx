"use client";

import { ConversationSummary } from "@/lib/api";
import styles from "./sidebar.module.css";

export type Panel = "chat" | "review" | "profile";

type SidebarProps = {
  email: string;
  conversations: ConversationSummary[];
  activeId: number | null;
  error: string | null;
  onSelect: (id: number) => void;
  onNewChat: () => void;
  panel: Panel;
  onOpenPanel: (panel: "review" | "profile") => void;
  onLogOut: () => void;
};

export function Sidebar(
  { email, conversations, activeId, error, onSelect, onNewChat, panel, onOpenPanel, onLogOut }: SidebarProps,
) {
  const chatting = panel === "chat";
  return (
    <nav className={styles.sidebar} aria-label="Your chats">
      <button className={styles.newChat} type="button" onClick={onNewChat}>
        + New chat
      </button>
      <PanelButton current={panel} panel="profile" onOpen={onOpenPanel}>My details</PanelButton>
      <PanelButton current={panel} panel="review" onOpen={onOpenPanel}>Check a form (I-765)</PanelButton>
      <ul className={styles.list}>
        {conversations.map((conversation) => (
          <li key={conversation.id}>
            <button
              type="button"
              className={`${styles.item} ${chatting && conversation.id === activeId ? styles.active : ""}`}
              aria-current={chatting && conversation.id === activeId ? "page" : undefined}
              onClick={() => onSelect(conversation.id)}
            >
              <span className={styles.title}>{conversation.title}</span>
              <span className={styles.date}>{new Date(conversation.updated_at).toLocaleDateString()}</span>
            </button>
          </li>
        ))}
        {conversations.length === 0 && !error && <li className={styles.note}>No saved chats yet.</li>}
        {error && <li className={styles.error} role="alert">{error}</li>}
      </ul>
      <div className={styles.account}>
        <span className={styles.email} title={email}>{email}</span>
        <button className={styles.logOut} type="button" onClick={onLogOut}>
          Log out
        </button>
      </div>
    </nav>
  );
}

type PanelButtonProps = {
  current: Panel;
  panel: "review" | "profile";
  onOpen: (panel: "review" | "profile") => void;
  children: string;
};

function PanelButton({ current, panel, onOpen, children }: PanelButtonProps) {
  const active = current === panel;
  return (
    <button
      className={`${styles.panelButton} ${active ? styles.active : ""}`}
      type="button"
      aria-current={active ? "page" : undefined}
      onClick={() => onOpen(panel)}
    >
      {children}
    </button>
  );
}
