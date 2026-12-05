"use client";

import { useEffect, useId, useRef, useState } from "react";

import { FillableForm } from "@/lib/api";
import styles from "./form-picker.module.css";

type Props = {
  forms: FillableForm[];
  chosen: string[];
  onToggle: (form: string) => void;
  disabled?: boolean;
};

// A drop-down to pick several forms. The button shows the chosen forms; the menu stays open while picking.
export function FormPicker({ forms, chosen, onToggle, disabled }: Props) {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const labelId = useId();
  const menuId = useId();

  useEffect(() => {
    if (!open) return;
    const closeOutside = (event: PointerEvent) => {
      if (!root.current?.contains(event.target as Node)) setOpen(false);
    };
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };
    document.addEventListener("pointerdown", closeOutside);
    document.addEventListener("keydown", closeOnEscape);
    return () => {
      document.removeEventListener("pointerdown", closeOutside);
      document.removeEventListener("keydown", closeOnEscape);
    };
  }, [open]);

  const chosenForms = forms.filter((form) => chosen.includes(form.form));

  return (
    <div className={styles.picker} ref={root}>
      <span id={labelId} className={styles.label}>Which forms are you filling in?</span>
      <button
        type="button"
        className={styles.trigger}
        aria-labelledby={labelId}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={menuId}
        disabled={disabled}
        onClick={() => setOpen((current) => !current)}
      >
        {chosenForms.length === 0 ? (
          <span className={styles.placeholder}>Choose your forms</span>
        ) : (
          <span className={styles.chips}>
            {chosenForms.map((form) => <span key={form.form} className={styles.chip}>Form {form.form}</span>)}
          </span>
        )}
        <svg className={open ? styles.chevronOpen : styles.chevron} viewBox="0 0 20 20" aria-hidden="true">
          <path d="M5 7.5 10 12.5 15 7.5" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round"
                strokeLinejoin="round" />
        </svg>
      </button>

      {open && (
        <div id={menuId} className={styles.menu} role="menu" aria-labelledby={labelId}>
          {forms.map((form) => {
            const selected = chosen.includes(form.form);
            return (
              <button
                key={form.form}
                type="button"
                role="menuitemcheckbox"
                aria-checked={selected}
                className={selected ? styles.optionSelected : styles.option}
                onClick={() => onToggle(form.form)}
              >
                <span className={styles.check} aria-hidden="true">{selected ? "✓" : ""}</span>
                <span className={styles.text}>
                  <strong>Form {form.form}</strong>
                  <small>{form.title}</small>
                </span>
              </button>
            );
          })}
          <div className={styles.footer}>
            <span>Pick all that apply</span>
            <button type="button" className={styles.done} onClick={() => setOpen(false)}>Done</button>
          </div>
        </div>
      )}
    </div>
  );
}
