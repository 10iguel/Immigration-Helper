"use client";

import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";

import {
  ApiError,
  deleteProfile,
  FillableForm,
  filledFormUrl,
  getFillableForms,
  getProfile,
  PROFILE_FIELDS,
  ProfileDetails,
  ProfileField,
  saveProfile,
} from "@/lib/api";
import { FormPicker } from "./form-picker";
import styles from "./profile-panel.module.css";

type FieldSpec = {
  name: ProfileField;
  label: string;
  hint?: string;
  type?: "date" | "email";
  width?: "short";
  options?: [value: string, label: string][]; // a choice: shown as a drop-down
  showWhen?: Answer; // a follow-up, e.g. the other name once "Yes" is chosen
};

type Answer = [field: ProfileField, answer: string];

type Group = {
  title: string;
  fields: FieldSpec[];
  showWhen?: Answer; // e.g. the interpreter's details, once an interpreter is chosen
  hint?: string;
};

const YES_NO: [string, string][] = [["yes", "Yes"], ["no", "No"]];

// The interpreter's or preparer's own details: every form asks for the same ones.
function helperFields(role: "interpreter" | "preparer"): FieldSpec[] {
  const whose = role === "interpreter" ? "Interpreter's" : "Preparer's";
  return [
    { name: `${role}_family_name`, label: `${whose} family name` },
    { name: `${role}_given_name`, label: `${whose} given name` },
    { name: `${role}_business`, label: "Business or organization", hint: "If any" },
    { name: `${role}_street`, label: "Street number and name" },
    { name: `${role}_city`, label: "City or town" },
    { name: `${role}_state`, label: "State", hint: "2 letters, e.g. UT", width: "short" },
    { name: `${role}_zip_code`, label: "ZIP code", hint: "5 digits", width: "short" },
    { name: `${role}_phone`, label: "Daytime phone number", hint: "10 digits" },
    { name: `${role}_email`, label: "Email address", type: "email", hint: "If any" },
  ];
}

// Grouped as on USCIS forms. Hints show the format, with made-up examples. Which forms use each field comes from the
// API, so a field shows only when a chosen form asks for it (or when every form does).
const GROUPS: Group[] = [
  {
    title: "Your name",
    fields: [
      { name: "family_name", label: "Family name (last name)" },
      { name: "given_name", label: "Given name (first name)" },
      { name: "middle_name", label: "Middle name" },
    ],
  },
  {
    title: "Other names you've used",
    hint: "Every other name: maiden name, nicknames, aliases. Add any more on the form itself.",
    fields: [
      {
        name: "used_other_names", label: "Have you ever used another name?", options: [
          ["no", 'No (the form gets "N/A")'], ["yes", "Yes"],
        ],
      },
      { name: "other_family_name", label: "Other family name", showWhen: ["used_other_names", "yes"] },
      { name: "other_given_name", label: "Other given name", showWhen: ["used_other_names", "yes"] },
      { name: "other_middle_name", label: "Other middle name", showWhen: ["used_other_names", "yes"] },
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
    title: "About you",
    fields: [
      { name: "date_of_birth", label: "Date of birth", type: "date" },
      { name: "sex", label: "Sex", options: [["female", "Female"], ["male", "Male"]] },
      {
        name: "marital_status", label: "Marital status", options: [
          ["single", "Single, never married"], ["married", "Married"], ["divorced", "Divorced"],
          ["widowed", "Widowed"], ["separated", "Legally separated"], ["annulled", "Marriage annulled"],
        ],
      },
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
      {
        name: "mailing_is_physical", label: "Do you also live at this address?", options: [
          ["yes", "Yes"], ["no", "No, I live somewhere else"],
        ],
      },
    ],
  },
  {
    title: "Where you live (physical address)",
    showWhen: ["mailing_is_physical", "no"],
    fields: [
      { name: "physical_street", label: "Street number and name" },
      { name: "physical_city", label: "City or town" },
      { name: "physical_state", label: "State", hint: "2 letters, e.g. UT", width: "short" },
      { name: "physical_zip_code", label: "ZIP code", hint: "5 digits", width: "short" },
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
  {
    title: "Your passport and last arrival",
    fields: [
      { name: "passport_number", label: "Passport number" },
      { name: "passport_country", label: "Country that issued your passport" },
      { name: "passport_expiration", label: "Passport expiration date", type: "date" },
      { name: "last_arrival_date", label: "Date of your last arrival", type: "date" },
      { name: "last_arrival_city", label: "City of your last arrival", hint: "e.g. Miami" },
      { name: "last_arrival_state", label: "State", hint: "2 letters, e.g. FL", width: "short" },
      { name: "i94_number", label: "I-94 number", hint: "11 characters, from i94.cbp.dhs.gov" },
      { name: "status_at_last_arrival", label: "Status at your last arrival", hint: "e.g. B-2 visitor, F-1 student" },
      { name: "current_status", label: "Current immigration status", hint: "e.g. B-2 visitor, parolee" },
    ],
  },
  {
    title: "Form I-765 questions",
    fields: [
      {
        name: "reason_for_applying", label: "Reason for applying (Part 1)", options: [
          ["initial", "Initial permission to work"],
          ["replacement", "Replacement or correction (not USCIS error)"],
          ["renewal", "Renewal"],
        ],
      },
      { name: "eligibility_category", label: "Eligibility category", hint: "e.g. (c)(9) or (a)(12)" },
      { name: "filed_i765_before", label: "Have you filed Form I-765 before?", options: YES_NO },
    ],
  },
  {
    title: "Form I-130 questions",
    fields: [
      {
        name: "filing_for", label: "Who you're filing for", options: [
          ["spouse", "My spouse"], ["parent", "My parent"], ["sibling", "My brother or sister"], ["child", "My child"],
        ],
      },
      {
        name: "petitioner_status", label: "You are a", options: [
          ["us_citizen", "U.S. citizen"], ["permanent_resident", "Lawful permanent resident"],
        ],
      },
    ],
  },
  {
    title: "Your statement: who helped with the form",
    fields: [
      {
        name: "form_reader", label: "Who read the form?", options: [
          ["myself", "I did, in English"], ["interpreter", "An interpreter"],
        ],
      },
      {
        name: "prepared_by", label: "Who filled it in?", options: [
          ["myself", "I did"], ["preparer", "A preparer"],
        ],
      },
    ],
  },
  {
    title: "Your interpreter",
    showWhen: ["form_reader", "interpreter"],
    hint: "The interpreter signs the form too.",
    fields: [
      { name: "interpreter_language", label: "Language they read it to you in", hint: "e.g. Spanish" },
      ...helperFields("interpreter"),
    ],
  },
  {
    title: "Your preparer",
    showWhen: ["prepared_by", "preparer"],
    hint: "The person who filled in the form for you, not an interpreter. They sign the form too.",
    fields: helperFields("preparer"),
  },
];

const EMPTY = Object.fromEntries(PROFILE_FIELDS.map((name) => [name, null])) as ProfileDetails;
const CHOSEN_KEY = "clearpath.myDetailsForms"; // which forms this browser chose; not personal data

export function ProfilePanel({ onSessionExpired }: { onSessionExpired: () => void }) {
  const [details, setDetails] = useState<ProfileDetails>(EMPTY);
  const [saved, setSaved] = useState<ProfileDetails | null>(null); // what the server has; null while loading
  const [forms, setForms] = useState<FillableForm[]>([]);
  const [chosen, setChosen] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  const fail = useCallback((failure: unknown) => {
    if (failure instanceof ApiError && failure.status === 401) onSessionExpired();
    else setError(failure instanceof Error ? failure.message : "Something went wrong.");
  }, [onSessionExpired]);

  useEffect(() => {
    Promise.all([getProfile(), getFillableForms()])
      .then(([profile, fillable]) => {
        const known = new Set(fillable.map((form) => form.form));
        setForms(fillable);
        setChosen(JSON.parse(localStorage.getItem(CHOSEN_KEY) ?? "[]").filter((form: string) => known.has(form)));
        setDetails(profile);
        setSaved(profile);
      })
      .catch(fail);
  }, [fail]);

  // Fields every form asks for always show; the others show when a chosen form asks for them.
  const usedBy = useMemo(() => {
    const map = new Map<ProfileField, string[]>();
    for (const form of forms) for (const name of form.details) map.set(name, [...(map.get(name) ?? []), form.form]);
    return map;
  }, [forms]);
  const isShown = (name: ProfileField) => {
    const using = usedBy.get(name) ?? [];
    return using.length === forms.length || using.some((form) => chosen.includes(form));
  };
  const chosenForms = forms.filter((form) => chosen.includes(form.form));
  const isAnswered = (when?: Answer) => !when || details[when[0]] === when[1];

  const hasSaved = saved !== null && Object.values(saved).some((value) => value !== null);
  const changed = saved !== null && PROFILE_FIELDS.some((name) => (details[name] ?? "") !== (saved[name] ?? ""));

  function toggleForm(form: string) {
    const next = chosen.includes(form) ? chosen.filter((other) => other !== form) : [...chosen, form];
    setChosen(next);
    localStorage.setItem(CHOSEN_KEY, JSON.stringify(next));
  }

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
        Save your details once, then download the blank forms with them already filled in. Finish the other items,
        then check each form with <strong>Check a form</strong>. Everything is optional.
      </p>
      <p className={styles.demo} role="note">
        <strong>Demo only: use made-up details.</strong> This version stores them without encryption.
      </p>

      <div className={styles.picker}>
        <FormPicker forms={forms} chosen={chosen} onToggle={toggleForm} disabled={saved === null} />
        <small className={styles.small}>
          {chosen.length === 0
            ? "The details below are on every form. Choose your forms to see the questions only they ask."
            : "Details for forms you don't choose stay saved; they're just hidden."}
        </small>
      </div>
      {chosenForms.filter((form) => form.note).map((form) => (
        <p key={form.form} className={styles.note} role="note">{form.note}</p>
      ))}

      <form className={styles.form} onSubmit={onSubmit} autoComplete="off">
        {GROUPS.map((group) => {
          const shown = group.fields.filter((field) => isShown(field.name) && isAnswered(field.showWhen));
          if (shown.length === 0 || !isAnswered(group.showWhen)) return null;
          return (
            <fieldset key={group.title} className={styles.group} disabled={saved === null || pending}>
              <legend>{group.title}</legend>
              {group.hint && <p className={styles.groupHint}>{group.hint}</p>}
              {shown.map((field) => (
                <label key={field.name} className={field.width === "short" ? styles.short : styles.field}>
                  <span>
                    {field.label}
                    {(usedBy.get(field.name)?.length ?? 0) < forms.length && (
                      <em className={styles.tag}>{usedBy.get(field.name)?.join(", ")}</em>
                    )}
                  </span>
                  {field.options ? (
                    <select value={details[field.name] ?? ""} onChange={(event) => update(field.name, event.target.value)}>
                      <option value="">Not saved</option>
                      {field.options.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
                    </select>
                  ) : (
                    <input
                      type={field.type ?? "text"}
                      value={details[field.name] ?? ""}
                      maxLength={100}
                      onChange={(event) => update(field.name, event.target.value)}
                    />
                  )}
                  {field.hint && <small>{field.hint}</small>}
                </label>
              ))}
            </fieldset>
          );
        })}

        {error && <p className={styles.error} role="alert">{error}</p>}
        {notice && <p className={styles.notice} role="status">{notice}</p>}

        <div className={styles.actions}>
          <button className={styles.save} type="submit" disabled={!changed || pending}>
            {pending ? "Saving…" : "Save details"}
          </button>
          {hasSaved && !changed && chosenForms.map((form) => (
            <a key={form.form} className={styles.download} href={filledFormUrl(form.form)} download>
              Download Form {form.form}
            </a>
          ))}
          {hasSaved && (
            <button className={styles.delete} type="button" onClick={onDelete} disabled={pending}>
              Delete my details
            </button>
          )}
        </div>
        {hasSaved && changed && <p className={styles.small}>Save your changes to download your forms with them.</p>}
        {hasSaved && !changed && chosen.length === 0 && (
          <p className={styles.small}>Choose your forms above to download them with your details.</p>
        )}
      </form>
    </section>
  );
}
