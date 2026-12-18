import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// https://vite.dev/config/
export default defineConfig({
  // Monaco ships a vendored sanitizer. Use the audited npm copy in the editor bundle.
  resolve: { alias: { './dompurify/dompurify.js': 'dompurify' } },
  worker: { format: 'es' },
  plugins: [
    tailwindcss(),
    react(),
  ],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
})
