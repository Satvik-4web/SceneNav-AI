import { cp } from 'node:fs/promises'
import { resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

const publicAssets = fileURLToPath(new URL('./public', import.meta.url))
const archivedJobs = resolve(publicAssets, 'data/jobs')
const gatewayBuild = process.env.SCENAV_RELEASE_BUILD === '1'

export default defineConfig(({ command }) => ({
  plugins: [
    react(),
    {
      name: 'showcase-assets',
      apply: 'build',
      async writeBundle({ dir }) {
        if (!gatewayBuild) {
          await cp(publicAssets, dir, {
            recursive: true,
            filter: source => source !== archivedJobs,
          })
        }
      },
    },
  ],
  publicDir: command === 'serve' ? 'public' : false,
  test: {
    environment: 'jsdom',
    globals: true,
  },
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8005',
        changeOrigin: true,
      },
      '/health': {
        target: 'http://127.0.0.1:8005',
        changeOrigin: true,
      },
    },
  },
  preview: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8005',
        changeOrigin: true,
      },
      '/health': {
        target: 'http://127.0.0.1:8005',
        changeOrigin: true,
      },
    },
  },
}))
