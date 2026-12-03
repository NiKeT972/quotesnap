import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// Dev: UI on :5173, API calls to /api are proxied to FastAPI on :8000.
// Prod (Vercel): the UI calls VITE_API_BASE_URL directly (see src/lib/api.js).
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    proxy: { '/api': { target: 'http://127.0.0.1:8000', changeOrigin: true } },
  },
  build: { outDir: 'dist' },
})
