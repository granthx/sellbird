/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        canvas: '#201A1A',
        'canvas-deep': '#181313',
        parchment: '#EFEDE4',
        paper: '#FAF9F5',
        ink: '#442721',
        'ink-deep': '#3D3329',
        'ink-muted': '#8C655E',
        terracotta: '#774237',
        'terracotta-hover': '#5F342B',
        clay: '#C58066',
        rust: '#A05F47',
        stone: '#56524B',
        hairline: '#C7C3BD',
      },
      fontFamily: {
        serif: ['"Newsreader"', 'Georgia', 'Cambria', '"Times New Roman"', 'serif'],
        sans: ['"Geist"', 'system-ui', '-apple-system', 'BlinkMacSystemFont', '"Segoe UI"', 'sans-serif'],
        mono: ['"Geist Mono"', 'ui-monospace', 'SFMono-Regular', 'Menlo', 'Consolas', 'monospace'],
      },
      borderRadius: {
        sand: '6px',
      },
    },
  },
  plugins: [],
};
