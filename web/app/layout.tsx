import type { Metadata } from "next";
import { Bricolage_Grotesque, Figtree, Noto_Nastaliq_Urdu } from "next/font/google";
import "./globals.css";
import Nav from "./nav";

const body = Figtree({ variable: "--font-body", subsets: ["latin"] });
const head = Bricolage_Grotesque({ variable: "--font-head", subsets: ["latin"] });
const nastaliq = Noto_Nastaliq_Urdu({ variable: "--font-nastaliq", subsets: ["arabic"], weight: "500" });

export const metadata: Metadata = {
  title: "AidNexus",
  description: "A trust layer for disaster relief: verified needs, every team alerted, proof of delivery.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={`${body.variable} ${head.variable} ${nastaliq.variable} h-full antialiased`}
    >
      <body className="min-h-full flex flex-col font-sans">
        <Nav />
        {children}
      </body>
    </html>
  );
}
