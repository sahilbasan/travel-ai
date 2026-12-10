/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        lime: { DEFAULT: '#76FA4E', hover: '#65e83d' },
        forest: '#112214',
        moss: '#4A5D4E',
        canvas: '#F4F9EC',
        line: '#DCE8CA',
        sage: { from: '#C2DC86', to: '#B5D376' },
      },
      fontFamily: { sans: ['"Plus Jakarta Sans"', 'Inter', 'system-ui', 'sans-serif'] },
    },
  },
  plugins: [],
}
