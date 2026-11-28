import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  base: "./",
  server: { port: 5199, strictPort: false },
  build: {
    outDir: "dist",
    emptyOutDir: true,
    target: "chrome110",
    assetsDir: "assets",
    sourcemap: false,
  },
});
