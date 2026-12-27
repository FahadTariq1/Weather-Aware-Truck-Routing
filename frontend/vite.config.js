import { defineConfig, loadEnv } from 'vite'

export default defineConfig(({ mode }) => {
  // Vite only exposes VITE_ prefixed names automatically.
  const { VITE } = loadEnv(mode, process.cwd(), 'VITE')
  return {
    define: { 'import.meta.env.VITE': JSON.stringify(VITE || '') },
  }
})
