import localFont from "next/font/local";

const ubuntu = localFont({
  src: [
    { path: "./fonts/Ubuntu-Regular.ttf", weight: "400", style: "normal" },
    { path: "./fonts/Ubuntu-Bold.ttf", weight: "700", style: "normal" },
  ],
  variable: "--font-ubuntu",
  display: "swap",
});

const geist = localFont({
  src: "./fonts/GeistMono-Variable.woff2",
  weight: "100 900",
  style: "normal",
  variable: "--font-geist-mono",
  display: "swap",
});

export const fonts = { ubuntu, geist };
