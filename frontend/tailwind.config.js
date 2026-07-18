/** @type {import('tailwindcss').Config} */
export default {
  content: ["./overlay.html", "./settings.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      fontFamily: {
        mono: ["Geist Mono", "SF Mono", "Consolas", "monospace"],
        sans: ["Inter", "system-ui", "sans-serif"],
        code: ["Fira Code", "Consolas", "monospace"],
      },
    },
  },
  plugins: [],
};
