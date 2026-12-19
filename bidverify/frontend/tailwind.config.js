/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        navy: {
          900: '#0b1c36',
          800: '#102a52',
          700: '#1a3a6c',
        },
        tealx: {
          600: '#0d9488',
          500: '#14b8a6',
          50: '#f0fdfa',
        },
      },
    },
  },
  plugins: [],
}
