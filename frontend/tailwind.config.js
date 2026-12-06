/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        navy: {
          950: '#0a1628',
          900: '#0f213d',
          800: '#163159',
          700: '#1e4276',
          600: '#275696',
        },
        teal: {
          700: '#0f5c5c',
          600: '#137373',
          500: '#188f8f',
          50: '#effafa',
        }
      }
    },
  },
  plugins: [],
}
