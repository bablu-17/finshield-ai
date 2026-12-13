import type { NextConfig } from "next";

const rawBackendUrl =
  process.env.BACKEND_INTERNAL_URL || "http://127.0.0.1:8010";

const backendInternalUrl = rawBackendUrl.startsWith("http")
  ? rawBackendUrl
  : `http://${rawBackendUrl}`;

const nextConfig: NextConfig = {
  reactStrictMode: true,
  async rewrites() {
    return [
      {
        source: "/api/:path*",
        destination: `${backendInternalUrl}/api/:path*`,
      },
    ];
  },
};

export default nextConfig;
