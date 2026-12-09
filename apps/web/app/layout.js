import "./globals.css";

export const metadata = {
  title: "AI Office — Control Tower",
  description: "1 người quản lý điều hành nhiều phòng ban nhờ AI agent (bản demo, dữ liệu giả lập)",
};

export default function RootLayout({ children }) {
  return (
    <html lang="vi">
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link href="https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;600;700&display=swap" rel="stylesheet" />
      </head>
      <body>{children}</body>
    </html>
  );
}
