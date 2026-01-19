import { useEffect } from "react";
import { useWebSocket } from "./hooks/useWebSocket";
import { useNewsStore } from "./stores/newsStore";
import { Header } from "./components/layout/Header";
import { NewsTicker } from "./components/news/NewsTicker";
import { NewsFeed } from "./components/news/NewsFeed";
import { NewsAlert } from "./components/news/NewsAlert";
import { Sidebar } from "./components/layout/Sidebar";

const API_URL = import.meta.env.VITE_API_URL || "/api";

export function App() {
  const { isConnected } = useWebSocket();
  const { addItems, currentAlert } = useNewsStore();

  // Fetch initial news on mount
  useEffect(() => {
    async function fetchInitialNews() {
      try {
        const response = await fetch(`${API_URL}/news?limit=50&hours=24`);
        if (response.ok) {
          const data = await response.json();
          addItems(data.items);
        }
      } catch (error) {
        console.error("Failed to fetch initial news:", error);
      }
    }

    fetchInitialNews();
  }, [addItems]);

  return (
    <div className="min-h-screen flex flex-col bg-cyber-bg">
      {/* Scanline overlay effect */}
      <div className="scanline-overlay fixed inset-0 z-50 pointer-events-none" />

      {/* Header with connection status */}
      <Header isConnected={isConnected} />

      {/* News Ticker */}
      <NewsTicker />

      {/* Main content */}
      <div className="flex-1 flex overflow-hidden">
        {/* News Feed */}
        <main className="flex-1 overflow-y-auto p-4 md:p-6">
          <NewsFeed />
        </main>

        {/* Sidebar (hidden on mobile, toggleable) */}
        <Sidebar />
      </div>

      {/* Alert popup for high-priority news */}
      {currentAlert && <NewsAlert item={currentAlert} />}
    </div>
  );
}
