"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";

import {
  ApiError,
  deleteProfile,
  FILLED_I765_URL,
  getProfile,
  PROFILE_FIELDS,
  ProfileDetails,
  ProfileField,
  saveProfile,
} from "@/lib/api";
import styles from "./profile-panel.module.css";

type FieldSpec = { name: ProfileField; label: string; hint?: string; type?: "date" | "email"; width?: "short" };

// Grouped as on USCIS forms. Hints show the format, with made-up examples.
const GROUPS: { title: string; fields: FieldSpec[] }[] = [
  {
    title: "Your name",
    fields: [
      { name: "family_name", label: "Family name (last name)" },
      { name: "given_name", label: "Given name (first name)" },
      { name: "middle_name", label: "Middle name" },
    ],
  },
  {
    title: "Your numbers",
    fields: [
      { name: "a_number", label: "A-Number", hint: "9 digits, e.g. A-012-345-678" },
      { name: "uscis_account_number", label: "USCIS Online Account Number", hint: "12 digits" },
      { name: "ssn", label: "Social Security number", hint: "9 digits, e.g. 123-45-6789" },
    ],
  },
  {
    title: "Your birth and citizenship",
    fields: [
      { name: "date_of_birth", label: "Date of birth", type: "date" },
      { name: "city_of_birth", label: "City or town of birth" },
      { name: "state_of_birth", label: "State or province of birth", hint: 'Type "N/A" if there is none' },
      { name: "country_of_birth", label: "Country of birth" },
      { name: "country_of_citizenship", label: "Country of citizenship", hint: 'Type "stateless" if none' },
    ],
  },
  {
    title: "Your U.S. mailing address",
    fields: [
      { name: "street", label: "Street number and name" },
      { name: "city", label: "City or town" },
      { name: "state", label: "State", hint: "2 letters, e.g. UT", width: "short" },
      { name: "zip_code", label: "ZIP code", hint: "5 digits", width: "short" },
    ],
  },
  {
    title: "How to reach you",
    fields: [
      { name: "daytime_phone", label: "Daytime phone number", hint: "10 digits" },
      { name: "mobile_phone", label: "Mobile phone number", hint: "10 digits (optional)" },
      { name: "email", label: "Email address", type: "email", hint: "Optional" },
    ],
  },
];

const EMPTY = Object.fromEntries(PROFILE_FIELDS.map((name) => [name, null])) as ProfileDetails;

export function ProfilePanel({ onSessionExpired }: { onSessionExpired: () => void }) {
  const [details, setDetails] = useState<ProfileDetails>(EMPTY);
  const [saved, setSaved] = useState<ProfileDetails | null>(null); // what the server has; null while loading
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  const fail = useCallback((failure: unknown) => {
    if (failure instanceof ApiError && failure.status === 401) onSessionExpired();
    else setError(failure instanceof Error ? failure.message : "Something went wrong.");
  }, [onSessionExpired]);

  useEffect(() => {
    getProfile()
      .then((profile) => {
        setDetails(profile);
        setSaved(profile);
      })
      .catch(fail);
  }, [fail]);

  const hasSaved = saved !== null && Object.values(saved).some((value) => value !== null);
  const changed = saved !== null && PROFILE_FIELDS.some((name) => (details[name] ?? "") !== (saved[name] ?? ""));

  function update(name: ProfileField, value: string) {
    setDetails((current) => ({ ...current, [name]: value }));
    setNotice(null);
  }

  async function run(action: () => Promise<ProfileDetails>, done: string) {
    setPending(true);
    setError(null);
    setNotice(null);
    try {
      const profile = await action();
      setDetails(profile);
      setSaved(profile);
      setNotice(done);
    } catch (failure) {
      fail(failure);
    } finally {
      setPending(false);
    }
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    run(() => saveProfile(details), "Saved.");
  }

  function onDelete() {
    if (!window.confirm("Delete all your saved details? This can't be undone.")) return;
    run(async () => {
      await deleteProfile();
      return EMPTY;
    }, "Your saved details were deleted.");
  }

  return (
    <section className={styles.panel} aria-label="My details">
      <h2>My details</h2>
      <p className={styles.hint}>
        Save your details once, then download a blank Form I-765 with them already filled in. Finish the other
        items, then check it with <strong>Check a form</strong>. Everything is optional.
      </p>
      <p className={styles.demo} role="note">
        <strong>Demo only: use made-up details.</strong> This version stores them without encryption.
      </p>

      <form className={styles.form} onSubmit={onSubmit} autoComplete="off">
        {GROUPS.map((group) => (
          <fieldset key={group.title} className={styles.group} disabled={saved === null || pending}>
            <legend>{group.title}</legend>
            {group.fields.map((field) => (
              <label key={field.name} className={field.width === "short" ? styles.short : styles.field}>
                <span>{field.label}</span>
                <input
                  type={field.type ?? "text"}
                  value={details[field.name] ?? ""}
                  maxLength={100}
                  onChange={(event) => update(field.name, event.target.value)}
                />
                {field.hint && <small>{field.hint}</small>}
              </label>
            ))}
          </fieldset>
        ))}

        {error && <p className={styles.error} role="alert">{error}</p>}
        {notice && <p className={styles.notice} role="status">{notice}</p>}

        <div className={styles.actions}>
          <button className={styles.save} type="submit" disabled={!changed || pending}>
            {pending ? "Saving…" : "Save details"}
          </button>
          {hasSaved && !changed && (
            <a className={styles.download} href={FILLED_I765_URL} download>
              Download Form I-765 with my details
            </a>
          )}
          {hasSaved && (
            <button className={styles.delete} type="button" onClick={onDelete} disabled={pending}>
              Delete my details
            </button>
          )}
        </div>
        {hasSaved && changed && <p className={styles.small}>Save your changes to download the form with them.</p>}
      </form>
    </section>
  );
}
