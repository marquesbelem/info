import type { Metadata } from "next";
import { PrivacyView } from "@/components/PrivacyView";
import { privacyMetadata } from "@/lib/metadata";

export const metadata: Metadata = privacyMetadata("pt");

export default function Page() {
  return <PrivacyView lang="pt" />;
}