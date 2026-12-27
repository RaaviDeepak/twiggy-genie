/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        cream: "#FFFBF5",
        plum: {
          50: "#F5F0FF",
          100: "#EDE4FF",
          600: "#5B21B6",
          700: "#4C1D95",
          800: "#3B0764",
          900: "#2E0249",
        },
        saffron: {
          50: "#FFF7ED",
          100: "#FFEDD5",
          500: "#F97316",
          600: "#EA580C",
        },
      },
      fontFamily: {
        sans: ["Plus Jakarta Sans", "Inter", "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
};
