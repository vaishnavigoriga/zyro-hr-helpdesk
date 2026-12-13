import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// During development, any request starting with /api is forwarded to FastAPI.
// This way the React code never needs to know the backend address.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: { "/api": "http://127.0.0.1:8000" },
  },
});
