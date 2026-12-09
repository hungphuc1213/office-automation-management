/** @type {import('next').NextConfig} */
const API_URL = (process.env.API_URL || "http://127.0.0.1:8000").replace(/\/$/, "");

const nextConfig = {
  reactStrictMode: true,
  devIndicators: false, // ẩn nút "N" của Next.js khi quay video
  compress: false, // để luồng realtime (SSE) không bị nén/đệm
  async rewrites() {
    // Web và API dùng chung 1 địa chỉ: trình duyệt gọi /api/... trên cổng web, Next chuyển tiếp sang API
    return [{ source: "/api/:path*", destination: `${API_URL}/api/:path*` }];
  },
};
export default nextConfig;
