import { Header } from "./Header";
import { Footer } from "./Footer";
import { getData } from "@/lib/data";
import { AUTHOR, type Lang } from "@/lib/site";

const content = {
  pt: {
    title: "Política de Privacidade",
    updated: "Última atualização: 16/12/2026",
    sections: [
      {
        h: "Quem é responsável",
        p: `Este site é um portfólio pessoal mantido por ${AUTHOR.name}. Para falar sobre seus dados, use o LinkedIn ou o GitHub listados abaixo.`,
      },
      {
        h: "Quais dados são coletados",
        p: "O site não possui formulários, contas de usuário nem comentários, e não coleta nome, e-mail ou outros dados pessoais diretamente. Dados de navegação são coletados apenas pelas ferramentas de analytics descritas abaixo.",
      },
      {
        h: "Analytics",
        list: [
          "Vercel Analytics: mede visitas de forma agregada, sem cookies de rastreamento.",
          "Vercel Speed Insights: mede desempenho de carregamento (Core Web Vitals) de forma agregada, sem cookies de rastreamento.",
          "Google Analytics 4 (quando ativado): mede páginas visitadas, dispositivo e origem do acesso. Só funciona se você clicar em “Aceitar” no aviso de cookies.",
        ],
      },
      {
        h: "Cookies e armazenamento local",
        list: [
          "lgpd_consent: guarda sua escolha sobre analytics, no seu navegador.",
          "theme: guarda sua preferência de modo claro ou escuro, no seu navegador.",
          "Cookies do Google Analytics: criados somente após você aceitar.",
        ],
      },
      {
        h: "Base legal e seus direitos",
        p: "O analytics do Google é tratado com base no seu consentimento (LGPD, art. 7º, I), que você pode recusar ou mudar a qualquer momento. Nos termos da LGPD, você pode solicitar acesso, correção ou exclusão de dados, e revogar o consentimento.",
      },
      {
        h: "Como mudar sua escolha",
        p: "Limpe os dados do site no seu navegador (isso apaga o item lgpd_consent) e o aviso de cookies aparecerá novamente na próxima visita.",
      },
      {
        h: "Links externos",
        p: "O site contém links para LinkedIn, GitHub, YouTube e outros sites. Cada um tem sua própria política de privacidade.",
      },
    ],
    contact: "Contato",
  },
  en: {
    title: "Privacy Policy",
    updated: "Last updated: 2026-12-16",
    sections: [
      {
        h: "Who is responsible",
        p: `This site is a personal portfolio maintained by ${AUTHOR.name}. To ask about your data, use the LinkedIn or GitHub profiles listed below.`,
      },
      {
        h: "What data is collected",
        p: "The site has no forms, user accounts or comments, and does not directly collect names, e-mail addresses or other personal data. Browsing data is collected only by the analytics tools described below.",
      },
      {
        h: "Analytics",
        list: [
          "Vercel Analytics: measures visits in aggregate, without tracking cookies.",
          "Vercel Speed Insights: measures page load performance (Core Web Vitals) in aggregate, without tracking cookies.",
          "Google Analytics 4 (when enabled): measures pages visited, device and traffic source. It only runs if you click “Accept” on the cookie notice.",
        ],
      },
      {
        h: "Cookies and local storage",
        list: [
          "lgpd_consent: stores your analytics choice in your browser.",
          "theme: stores your light or dark mode preference in your browser.",
          "Google Analytics cookies: created only after you accept.",
        ],
      },
      {
        h: "Legal basis and your rights",
        p: "Google analytics is processed based on your consent (Brazilian LGPD, art. 7, I), which you may refuse or change at any time. Under the LGPD you may request access, correction or deletion of data, and withdraw consent.",
      },
      {
        h: "How to change your choice",
        p: "Clear this site's data in your browser (this removes the lgpd_consent item) and the cookie notice will appear again on your next visit.",
      },
      {
        h: "External links",
        p: "The site links to LinkedIn, GitHub, YouTube and other sites. Each has its own privacy policy.",
      },
    ],
    contact: "Contact",
  },
} as const;

export function PrivacyView({ lang }: { lang: Lang }) {
  const { t } = getData(lang);
  const c = content[lang];

  return (
    <>
      <Header lang={lang} t={t} current="privacy" />
      <main id="conteudo" className="mx-auto max-w-3xl px-4 py-16">
        <h1 className="font-display text-4xl leading-tight sm:text-5xl">{c.title}</h1>
        <p className="mt-4 text-sm text-muted">{c.updated}</p>
        {c.sections.map((s) => (
          <section key={s.h} className="mt-10">
            <h2 className="text-2xl font-bold">{s.h}</h2>
            {"p" in s && <p className="mt-3 text-muted">{s.p}</p>}
            {"list" in s && (
              <ul className="mt-3 list-disc space-y-2 pl-6 text-muted">
                {s.list.map((i) => (
                  <li key={i}>{i}</li>
                ))}
              </ul>
            )}
          </section>
        ))}
        <section className="mt-10">
          <h2 className="text-2xl font-bold">{c.contact}</h2>
          <ul className="mt-3 list-disc space-y-2 pl-6 text-muted">
            <li>
              <a className="underline" href={AUTHOR.linkedin} rel="noopener noreferrer">
                LinkedIn
              </a>
            </li>
            <li>
              <a className="underline" href={AUTHOR.github} rel="noopener noreferrer">
                GitHub
              </a>
            </li>
          </ul>
        </section>
      </main>
      <Footer t={t} />
    </>
  );
}