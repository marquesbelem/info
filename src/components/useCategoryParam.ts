"use client";

import { useEffect, useRef, useState } from "react";

export const toSlug = (text: string) =>
  text
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");

/** Keeps the selected category in sync with a URL query param (e.g. ?projects=web). */
export function useCategoryParam(
  param: string,
  categories: string[],
  allLabel: string,
  hash: string,
) {
  const [cat, setCat] = useState(allLabel);
  const ready = useRef(false);

  useEffect(() => {
    const read = () => {
      const raw = new URLSearchParams(window.location.search).get(param);
      const found = raw ? categories.find((c) => toSlug(c) === toSlug(raw)) : undefined;
      setCat(found ?? allLabel);
    };
    read();
    ready.current = true;
    window.addEventListener("popstate", read);
    return () => window.removeEventListener("popstate", read);
  }, [param, categories, allLabel]);

  useEffect(() => {
    if (!ready.current) return;
    const url = new URL(window.location.href);
    if (cat === allLabel) {
      url.searchParams.delete(param);
    } else {
      url.searchParams.set(param, toSlug(cat));
      if (!url.hash) url.hash = hash;
    }
    const next = url.pathname + url.search + url.hash;
    const current = window.location.pathname + window.location.search + window.location.hash;
    if (next !== current) window.history.replaceState(null, "", next);
  }, [cat, allLabel, param, hash]);

  return [cat, setCat] as const;
}
