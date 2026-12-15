"use client";

import Script from "next/script";
import { useEffect, useState } from "react";
import { GoogleAnalytics } from "@next/third-parties/google";
import Link from "next/link";
import { paths, type Lang } from "@/lib/site";

const GA_ID = process.env.NEXT_PUBLIC_GA_ID;
const KEY = "lgpd_consent";

type Gtag = (...args: unknown[]) => void;

const copy = {
  pt: {
    text: "Uso cookies de analytics para entender o uso do site.",
    accept: "Aceitar",
    essential: "Apenas essenciais",
    policy: "Privacidade",
  },
  en: {
    text: "I use analytics cookies to understand site usage.",
    accept: "Accept",
    essential: "Essential only",
    policy: "Privacy",
  },
} as const;

const consentScript = `window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments)}
var s=null;try{s=localStorage.getItem('${KEY}')}catch(e){}
var v=s==='granted'?'granted':'denied';
gtag('consent','default',{ad_storage:v,ad_user_data:v,ad_personalization:v,analytics_storage:v,wait_for_update:500});`;

export function ConsentAnalytics({ lang }: { lang: Lang }) {
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    if (!GA_ID) return;
    try {
      if (!localStorage.getItem(KEY)) setVisible(true);
    } catch {}
  }, []);

  if (!GA_ID) return null;

  const choose = (choice: "granted" | "denied") => {
    try {
      localStorage.setItem(KEY, choice);
    } catch {}
    (window as unknown as { gtag?: Gtag }).gtag?.("consent", "update", {
      analytics_storage: choice,
      ad_storage: choice,
      ad_user_data: choice,
      ad_personalization: choice,
    });
    setVisible(false);
  };

  const t = copy[lang];

  return (
    <>
      <Script id="consent-default" strategy="afterInteractive">
        {consentScript}
      </Script>
      <GoogleAnalytics gaId={GA_ID} />
      {visible && (
        <div
          role="dialog"
          aria-label="Cookies"
          className="fixed bottom-4 right-4 z-50 max-w-xs rounded-xl border border-line bg-surface p-4 text-sm shadow-lg"
        >
          <p className="mb-3">
            {t.text}{" "}
            <Link href={paths.privacy(lang)} className="underline">
              {t.policy}
            </Link>
          </p>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => choose("granted")}
              className="rounded-lg bg-accent px-3 py-1.5 font-semibold text-accent-fg"
            >
              {t.accept}
            </button>
            <button
              type="button"
              onClick={() => choose("denied")}
              className="rounded-lg border border-line px-3 py-1.5"
            >
              {t.essential}
            </button>
          </div>
        </div>
      )}
    </>
  );
}
