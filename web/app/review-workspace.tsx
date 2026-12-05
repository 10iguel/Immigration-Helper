"use client";

import { ChangeEvent, useCallback, useEffect, useMemo, useRef, useState } from "react";

import { ApiError, checkAgain, MAX_QUESTION_CHARS, ReviewDetail, ReviewIssue } from "@/lib/api";
import { Chat, OutsideQuestion } from "./chat";
import { FieldMark, PdfFormHandle, PdfFormViewer } from "./pdf-form-viewer";
import styles from "./review-workspace.module.css";

type Tab = "issues" | "chat";

type Props = {
  review: ReviewDetail;
  file: File | null; // the uploaded PDF, kept in this browser tab only; null for a check opened from the list
  onFileChosen: (file: File) => void;
  onChecked: (review: ReviewDetail) => void;
  onClose: () => void;
  onChatSaved: (conversationId: number) => void;
  onSessionExpired: () => void;
};

// The form on the left, filled in right here; its problems and a chat about them on the right.
export function ReviewWorkspace({ review, file, onFileChosen, onChecked, onClose, onChatSaved, onSessionExpired }: Props) {
  const viewer = useRef<PdfFormHandle>(null);
  const [tab, setTab] = useState<Tab>("issues");
  const [question, setQuestion] = useState<OutsideQuestion | null>(null);
  const [unsaved, setUnsaved] = useState(false); // typed into the form since the last download
  const [checking, setChecking] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const marks = useMemo<FieldMark[]>(
    () => review.issues.map((issue) => ({ fields: issue.fields, severity: issue.severity })), [review.issues]);

  useEffect(() => {
    if (!unsaved) return;
    const warn = (event: BeforeUnloadEvent) => event.preventDefault(); // the browser asks before leaving
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [unsaved]);

  const onEdited = useCallback(() => setUnsaved(true), []);
  const onViewerError = useCallback((message: string) => setError(message), []);

  async function onCheckAgain() {
    if (!file || !viewer.current) return;
    setChecking(true);
    setError(null);
    setNotice(null);
    try {
      const edited = new File([await viewer.current.save()], file.name, { type: "application/pdf" });
      const checked = await checkAgain(review.id, edited);
      setNotice(progress(review, checked));
      onChecked(checked);
    } catch (failure) {
      if (failure instanceof ApiError && failure.status === 401) onSessionExpired();
      else setError(failure instanceof Error ? failure.message : "Something went wrong.");
    } finally {
      setChecking(false);
    }
  }

  async function onDownload() {
    if (!file || !viewer.current) return;
    const url = URL.createObjectURL(new Blob([await viewer.current.save()], { type: "application/pdf" }));
    const link = Object.assign(document.createElement("a"), { href: url, download: file.name });
    link.click();
    URL.revokeObjectURL(url);
    setUnsaved(false);
  }

  function onBack() {
    if (unsaved && !window.confirm("Leave without downloading? What you typed into the form will be lost.")) return;
    onClose();
  }

  function ask(issue: ReviewIssue) {
    setQuestion({ text: questionAbout(review.form, issue), id: Date.now() });
    setTab("chat");
  }

  return (
    <section className={styles.workspace} aria-label={`Check of ${review.filename}`} data-full-width>
      <header className={styles.toolbar}>
        <button type="button" className={styles.back} onClick={onBack}>← All checks</button>
        <div className={styles.title}>
          <strong>{review.filename}</strong>
          <span className={styles.counts}>
            Form {review.form} · <span className={styles.errorCount}>{count(review.errors, "error")}</span>,{" "}
            <span className={styles.warningCount}>{count(review.warnings, "warning")}</span>
          </span>
        </div>
        <div className={styles.actions}>
          <button type="button" className={styles.secondary} onClick={onDownload} disabled={!file}>
            Download PDF{unsaved ? " •" : ""}
          </button>
          <button type="button" className={styles.primary} onClick={onCheckAgain} disabled={!file || checking}>
            {checking ? "Checking…" : "Check again"}
          </button>
        </div>
      </header>
      {notice && <p className={styles.notice} role="status">{notice}</p>}
      {error && <p className={styles.error} role="alert">{error}</p>}

      <div className={styles.body}>
        <div className={styles.document}>
          {file ? (
            <PdfFormViewer ref={viewer} file={file} marks={marks} onEdited={onEdited} onError={onViewerError} />
          ) : (
            <OpenFilePrompt onFileChosen={onFileChosen} />
          )}
        </div>

        <aside className={styles.side}>
          <div className={styles.tabs} role="tablist">
            <button type="button" role="tab" aria-selected={tab === "issues"} onClick={() => setTab("issues")}>
              Problems ({review.issues.length})
            </button>
            <button type="button" role="tab" aria-selected={tab === "chat"} onClick={() => setTab("chat")}>
              Ask ClearPath
            </button>
          </div>
          <div className={styles.tabPanel} hidden={tab !== "issues"}>
            <IssueList review={review} canShow={file !== null} onShow={(issue) => viewer.current?.show(issue.fields)}
                       onAsk={ask} />
          </div>
          <div className={styles.chatPanel} hidden={tab !== "chat"}>
            <Chat conversationId={null} onSaved={onChatSaved} onSessionExpired={onSessionExpired}
                  intro={`Ask about any problem in your Form ${review.form}, or press "Ask" next to one. The answers come from the official instructions, and the chat is saved with your other chats.`}
                  examples={[]} question={question} />
          </div>
        </aside>
      </div>
    </section>
  );
}

function IssueList({ review, canShow, onShow, onAsk }: {
  review: ReviewDetail;
  canShow: boolean;
  onShow: (issue: ReviewIssue) => void;
  onAsk: (issue: ReviewIssue) => void;
}) {
  return (
    <div className={styles.issueList}>
      <p className={styles.hint}>
        {canShow
          ? "Click a problem to jump to it in the form. Fix it right there, then press Check again."
          : "Open your PDF to see each problem in the form."}
        {review.checks === "format" &&
          ` For Form ${review.form}, ClearPath checks only the format of what you typed (dates, numbers, ZIP codes, email addresses and signature boxes), not whether every item is answered.`}
      </p>
      {review.issues.length === 0 && (
        <p className={styles.clean}>
          No problems found by these checks. They cover common mistakes only, so this doesn&apos;t guarantee USCIS will
          accept the form. Remember to sign it by hand.
        </p>
      )}
      <ul className={styles.issues}>
        {review.issues.map((issue, index) => (
          <li key={index} className={issue.severity === "error" ? styles.issueError : styles.issueWarning}>
            <button type="button" className={styles.issueText} onClick={() => onShow(issue)}
                    disabled={!canShow || issue.fields.length === 0}>
              <span className={styles.badge}>{issue.severity === "error" ? "Error" : "Check"}</span>
              <span className={styles.location}>{issue.location}</span>
              <span>{issue.message}</span>
              {issue.source && <span className={styles.source}>Source: {issue.source}</span>}
            </button>
            <button type="button" className={styles.ask} onClick={() => onAsk(issue)}
                    aria-label={`Ask ClearPath about ${issue.location}`}>
              Ask
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}

function OpenFilePrompt({ onFileChosen }: { onFileChosen: (file: File) => void }) {
  function onChange(event: ChangeEvent<HTMLInputElement>) {
    const chosen = event.target.files?.[0];
    if (chosen) onFileChosen(chosen);
  }
  return (
    <div className={styles.openPrompt}>
      <p>ClearPath doesn&apos;t keep your PDF. Open it again to see the problems in the form and fix them here.</p>
      <input type="file" accept="application/pdf,.pdf" aria-label="Open your PDF" onChange={onChange} />
    </div>
  );
}

// The question sent to the assistant: the problem as ClearPath worded it (never the value typed in the form).
function questionAbout(form: string, issue: ReviewIssue): string {
  const kind = issue.severity === "error" ? "an error" : "something to check";
  const source = issue.source ? ` The check comes from ${issue.source.replace(/\.+$/, "")}.` : "";
  const text = `ClearPath found ${kind} in my Form ${form} at ${issue.location}: "${issue.message}"${source} ` +
    "What does this item ask for, and how do I fill it in correctly?";
  return text.slice(0, MAX_QUESTION_CHARS);
}

function progress(before: ReviewDetail, after: ReviewDetail): string {
  const left = before.issues.length - after.issues.length;
  if (after.issues.length === 0) return "Checked again: no problems left. Download the PDF, print it and sign it by hand.";
  const fixed = left > 0 ? `${left} fixed. ` : "";
  return `Checked again: ${fixed}${count(after.errors, "error")} and ${count(after.warnings, "warning")} left.`;
}

function count(n: number, word: string): string {
  return `${n} ${word}${n === 1 ? "" : "s"}`;
}
