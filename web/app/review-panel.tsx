"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";

import { ApiError, checkForm, deleteReview, getReview, listReviews, MAX_UPLOAD_BYTES, ReviewDetail, ReviewSummary } from "@/lib/api";
import styles from "./review-panel.module.css";
import { ReviewWorkspace } from "./review-workspace";

type Props = { onChatSaved: (conversationId: number) => void; onSessionExpired: () => void };

export function ReviewPanel({ onChatSaved, onSessionExpired }: Props) {
  const [file, setFile] = useState<File | null>(null); // chosen for upload
  const [current, setCurrent] = useState<ReviewDetail | null>(null);
  const [openFile, setOpenFile] = useState<File | null>(null); // the PDF of the open check, in this tab only
  const [history, setHistory] = useState<ReviewSummary[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  const fail = useCallback((failure: unknown) => {
    if (failure instanceof ApiError && failure.status === 401) onSessionExpired();
    else setError(failure instanceof Error ? failure.message : "Something went wrong.");
  }, [onSessionExpired]);

  const refresh = useCallback(() => {
    listReviews().then(setHistory).catch(fail);
  }, [fail]);

  useEffect(refresh, [refresh]);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    if (!file) return;
    if (file.size > MAX_UPLOAD_BYTES) {
      setError("The file is too large. Upload a PDF of 5 MB or less.");
      return;
    }
    setPending(true);
    setError(null);
    try {
      setCurrent(await checkForm(file));
      setOpenFile(file);
      refresh();
    } catch (failure) {
      fail(failure);
    } finally {
      setPending(false);
    }
  }

  async function open(id: number) {
    setError(null);
    try {
      setCurrent(await getReview(id));
      setOpenFile(null);
    } catch (failure) {
      fail(failure);
    }
  }

  async function remove(id: number) {
    setError(null);
    try {
      await deleteReview(id);
      refresh();
    } catch (failure) {
      fail(failure);
    }
  }

  if (current) {
    return (
      <ReviewWorkspace
        key={current.id}
        review={current}
        file={openFile}
        onFileChosen={setOpenFile}
        onChecked={(checked) => {
          setCurrent(checked);
          refresh();
        }}
        onClose={() => {
          setCurrent(null);
          setOpenFile(null);
        }}
        onChatSaved={onChatSaved}
        onSessionExpired={onSessionExpired}
      />
    );
  }

  return (
    <section className={styles.panel} aria-label="Check a form">
      <h2>Check your form</h2>
      <p className={styles.hint}>
        Upload Form I-130, I-131, I-485 or I-765 as the official fillable PDF from uscis.gov, after you fill it in
        on a computer. Other PDFs are rejected. Form I-765 gets every item checked, with the instruction behind each
        check; the other forms get their dates, numbers and email addresses checked. Then fix the problems right in
        the form on this page and check it again. Your file stays in this browser tab and is{" "}
        <strong>not kept</strong> by ClearPath: only the list of problems is saved. Scanned or printed forms
        can&apos;t be read.
      </p>

      <form className={styles.upload} onSubmit={onSubmit}>
        <input
          type="file"
          accept="application/pdf,.pdf"
          aria-label="Filled-in USCIS form (PDF)"
          onChange={(event) => setFile(event.target.files?.[0] ?? null)}
        />
        <button className={styles.check} type="submit" disabled={!file || pending}>
          {pending ? "Checking…" : "Check form"}
        </button>
      </form>
      {error && <p className={styles.error} role="alert">{error}</p>}

      {history.length > 0 && (
        <div className={styles.history}>
          <h3>Earlier checks</h3>
          <ul>
            {history.map((review) => (
              <li key={review.id}>
                <button type="button" className={styles.open} onClick={() => open(review.id)}>
                  <span>{review.filename}</span>
                  <span className={styles.meta}>
                    {new Date(review.checked_at).toLocaleString()} · {count(review.errors, "error")},{" "}
                    {count(review.warnings, "warning")}
                  </span>
                </button>
                <button type="button" className={styles.delete} onClick={() => remove(review.id)}
                        aria-label={`Delete the check of ${review.filename}`}>
                  Delete
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}

function count(n: number, word: string): string {
  return `${n} ${word}${n === 1 ? "" : "s"}`;
}
