import type { Metadata } from "next";
import { PrivacyView } from "@/components/PrivacyView";
import { privacyMetadata } from "@/lib/metadata";

export const metadata: Metadata = privacyMetadata("en");

export default function Page() {
  return <PrivacyView lang="en" />;
}