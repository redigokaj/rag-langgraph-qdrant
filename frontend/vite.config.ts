import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// The dev server forwards every /api/... request to FastAPI, so the browser only talks
// to one origin (no CORS problems). Change API_URL if the backend runs elsewhere.
const API_URL = process.env.API_URL || 'http://localhost:8888'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    host: true, // listen on 0.0.0.0 (needed inside Docker)
    port: 5173,
    proxy: { '/api': { target: API_URL, changeOrigin: true } },
  },
})
