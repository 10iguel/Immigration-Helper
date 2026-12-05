"use client";

import "pdfjs-dist/web/pdf_viewer.css";

import { Ref, useEffect, useImperativeHandle, useRef } from "react";
import type { PDFDocumentProxy } from "pdfjs-dist";
import type { EventBus, PDFViewer } from "pdfjs-dist/web/pdf_viewer.mjs";

import styles from "./pdf-form-viewer.module.css";

// Fields to outline in the document, by their name in the PDF (e.g. "Page2[0].Line7_AlienNumber[0]").
export type FieldMark = { fields: string[]; severity: "error" | "warning" };

export type PdfFormHandle = {
  save: () => Promise<Uint8Array<ArrayBuffer>>; // the PDF with everything typed into it so far
  show: (fields: string[]) => void; // scrolls to the first field and highlights them
};

type FieldObject = { id: string; page: number; rect: number[] };

type Props = {
  file: File;
  marks: FieldMark[];
  onEdited: () => void; // the first time something is typed in or ticked
  onError: (message: string) => void;
  ref: Ref<PdfFormHandle>;
};

// The PDF is opened and filled in here, in the browser: it's sent to the server only when it's checked, and the
// server doesn't keep it.
export function PdfFormViewer({ file, marks, onEdited, onError, ref }: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const viewerRef = useRef<HTMLDivElement>(null);
  const documentRef = useRef<PDFDocumentProxy | null>(null);
  const pdfViewerRef = useRef<PDFViewer | null>(null);
  const fieldsRef = useRef<Map<string, FieldObject[]>>(new Map());
  const marksRef = useRef(marks);
  const callbacksRef = useRef({ onEdited, onError });

  useEffect(() => {
    callbacksRef.current = { onEdited, onError };
  }, [onEdited, onError]);

  useEffect(() => {
    marksRef.current = marks;
    if (containerRef.current) markFields(containerRef.current, fieldsRef.current, marks);
  }, [marks]);

  useEffect(() => {
    const stop = new AbortController(); // aborted when the file changes or the viewer goes away
    const container = containerRef.current!;
    // Pages can finish drawing after the viewer closed; there's nothing left to mark then.
    const mark = () => {
      if (!stop.signal.aborted) markFields(container, fieldsRef.current, marksRef.current);
    };
    open(file, container, viewerRef.current!, stop.signal)
      .then((opened) => {
        if (!opened) return; // closed before the PDF finished loading
        const { pdf, viewer, eventBus } = opened;
        documentRef.current = pdf;
        pdfViewerRef.current = viewer;
        // Typed as null in pdf.js, but it's the hook pdf.js calls when a field is first changed.
        (pdf.annotationStorage as unknown as { onSetModified: () => void }).onSetModified =
          () => callbacksRef.current.onEdited();
        eventBus.on("annotationlayerrendered", mark);
        return pdf.getFieldObjects().then((fields) => {
          fieldsRef.current = byShortName(fields as Map<string, FieldObject[]> | null);
          mark();
        });
      })
      .catch((error) => {
        if (stop.signal.aborted) return; // closing interrupted the loading; nothing to report
        console.error("The PDF viewer failed", error);
        callbacksRef.current.onError("This PDF couldn't be shown. You can still check it.");
      });
    return () => {
      stop.abort();
      documentRef.current = null;
      pdfViewerRef.current = null;
    };
  }, [file]);

  useImperativeHandle(ref, () => ({
    async save() {
      if (!documentRef.current) throw new Error("The form is still loading.");
      return documentRef.current.saveDocument();
    },
    show(fields: string[]) {
      const found = fields.flatMap((name) => fieldsRef.current.get(name) ?? []);
      if (found.length === 0 || !pdfViewerRef.current) return;
      const [first] = found;
      const [left, , , top] = first.rect;
      pdfViewerRef.current.scrollPageIntoView({
        pageNumber: first.page + 1,
        destArray: [null, { name: "XYZ" }, left - 40, top + 60, null],
        ignoreDestinationZoom: true,
      });
      highlightWhenShown(containerRef.current!, found.map((field) => field.id));
    },
  }));

  return (
    <div ref={containerRef} className={styles.container}>
      <div ref={viewerRef} className="pdfViewer" />
    </div>
  );
}

// Loads the PDF, then shows it; null if `signal` was aborted first. Aborting later closes the viewer and the PDF.
async function open(file: File, container: HTMLDivElement, viewerElement: HTMLDivElement, signal: AbortSignal) {
  const pdfjs = await import("pdfjs-dist");
  pdfjs.GlobalWorkerOptions.workerSrc = new URL("pdfjs-dist/build/pdf.worker.min.mjs", import.meta.url).toString();
  // The viewer module reads the core library from this global.
  (globalThis as { pdfjsLib?: unknown }).pdfjsLib = pdfjs;
  const { EventBus, PDFLinkService, PDFViewer } = await import("pdfjs-dist/web/pdf_viewer.mjs");

  // The USCIS forms also hold an XFA copy of the form; the regular form fields are the ones ClearPath reads.
  const loading = pdfjs.getDocument({ data: new Uint8Array(await file.arrayBuffer()), enableXfa: false });
  const pdf = await loading.promise;
  if (signal.aborted) {
    await loading.destroy();
    return null;
  }

  const eventBus: EventBus = new EventBus();
  const linkService = new PDFLinkService({ eventBus });
  // `abortSignal` stops the viewer watching the page's size; pdf.js reads it, but its types leave it out.
  const options = {
    container, viewer: viewerElement, eventBus, linkService, annotationMode: pdfjs.AnnotationMode.ENABLE_FORMS,
    abortSignal: signal,
  };
  const viewer = new PDFViewer(options);
  linkService.setViewer(viewer);
  // The form fills the width of its area, also after the window is resized.
  const fitWidth = () => {
    viewer.currentScaleValue = "page-width";
  };
  eventBus.on("pagesinit", fitWidth);
  const resizing = new ResizeObserver(() => {
    const shown = container.clientWidth > 0; // 0 while another panel is open and this one is hidden
    if (shown && viewer.pagesCount > 0 && viewer.currentScaleValue === "page-width") fitWidth();
  });
  resizing.observe(container);
  signal.addEventListener("abort", () => resizing.disconnect(), { once: true });
  viewer.setDocument(pdf);
  linkService.setDocument(pdf);
  signal.addEventListener("abort", async () => {
    // The viewer asks for every page as soon as it gets the PDF; destroying the PDF before those answers arrive
    // makes pdf.js fail with "Transport destroyed", so wait for them first.
    await viewer.pagesPromise?.catch(() => undefined);
    viewer.setDocument(null);
    linkService.setDocument(null);
    await loading.destroy();
  }, { once: true });
  return { pdf, viewer, eventBus };
}

// pdf.js names fields in full ("form1[0].Page2[0]...."); ClearPath leaves out the form's own top-level name.
function byShortName(fields: Map<string, FieldObject[]> | null): Map<string, FieldObject[]> {
  const result = new Map<string, FieldObject[]>();
  for (const [name, objects] of fields ?? []) {
    result.set(name.slice(name.indexOf(".") + 1), objects);
  }
  return result;
}

function markFields(container: HTMLElement, fields: Map<string, FieldObject[]>, marks: FieldMark[]) {
  container.querySelectorAll(`.${styles.error}, .${styles.warning}`).forEach((element) =>
    element.classList.remove(styles.error, styles.warning));
  const errorsLast = [...marks.filter((mark) => mark.severity !== "error"), ...marks.filter((mark) => mark.severity === "error")];
  for (const mark of errorsLast) { // a field with an error and a warning is shown as an error
    for (const name of mark.fields) {
      for (const field of fields.get(name) ?? []) {
        const element = container.querySelector(`[data-annotation-id="${field.id}"]`);
        element?.classList.remove(styles.error, styles.warning);
        element?.classList.add(mark.severity === "error" ? styles.error : styles.warning);
      }
    }
  }
}

// Pages are drawn when they scroll into view, so the fields may appear a moment after scrolling.
function highlightWhenShown(container: HTMLElement, ids: string[], triesLeft = 20) {
  const elements = ids.flatMap((id) => [...container.querySelectorAll<HTMLElement>(`[data-annotation-id="${id}"]`)]);
  if (elements.length === 0) {
    if (triesLeft > 0) setTimeout(() => highlightWhenShown(container, ids, triesLeft - 1), 100);
    return;
  }
  for (const element of elements) {
    element.classList.remove(styles.focused);
    void element.offsetWidth; // restart the animation
    element.classList.add(styles.focused);
  }
  elements[0].querySelector<HTMLElement>("input, textarea, select")?.focus({ preventScroll: true });
}
