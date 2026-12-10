/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        // Rebranded Deep Forest Obsidian (replaces legacy navy tokens cleanly)
        navy: {
          950: '#0b1612',
          900: '#10221c',
          800: '#173229',
          700: '#1f4539',
          600: '#295b4b',
        },
        // Rebranded CleanTech Emerald & Solar Accent (replaces legacy muted teal)
        teal: {
          700: '#047857',
          600: '#059669',
          500: '#10b981',
          300: '#6ee7b7',
          50: '#ecfdf5',
        },
        solar: {
          600: '#d97706',
          500: '#f59e0b',
          50: '#fffbeb',
        }
      }
    },
  },
  plugins: [],
}
