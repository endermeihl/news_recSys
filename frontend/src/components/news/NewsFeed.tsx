import { AnimatePresence } from "framer-motion";
import { Inbox } from "lucide-react";
import { useNewsStore } from "../../stores/newsStore";
import { NewsCard } from "./NewsCard";

export function NewsFeed() {
  const { getFilteredItems } = useNewsStore();
  const items = getFilteredItems();

  if (items.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center h-64 text-cyber-text-muted">
        <Inbox className="w-16 h-16 mb-4 opacity-50" />
        <p className="text-lg">No news items</p>
        <p className="text-sm">Waiting for new updates...</p>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <AnimatePresence mode="popLayout">
        {items.map((item) => (
          <NewsCard key={item.id} item={item} />
        ))}
      </AnimatePresence>
    </div>
  );
}
