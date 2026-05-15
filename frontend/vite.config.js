import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Proxy /api/* to the Flask backend on :5000 so we can call fetch('/api/process')
// without worrying about CORS or hardcoded URLs.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://localhost:5000',
        changeOrigin: true,
      },
    },
  },
})
