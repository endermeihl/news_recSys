import { useNewsStore } from "../../stores/newsStore";
import { getSourceIcon } from "../../utils/sourceIcons";

export function NewsTicker() {
  const { items } = useNewsStore();

  // Get recent items for ticker
  const tickerItems = items.slice(0, 20);

  if (tickerItems.length === 0) {
    return null;
  }

  return (
    <div className="bg-cyber-surface/50 border-b border-cyber-border overflow-hidden">
      <div className="ticker-wrapper py-2">
        <div className="ticker-content flex items-center gap-8 px-4">
          {/* Duplicate items for seamless loop */}
          {[...tickerItems, ...tickerItems].map((item, index) => (
            <a
              key={`${item.id}-${index}`}
              href={item.url || "#"}
              target="_blank"
              rel="noopener noreferrer"
              className="flex items-center gap-2 text-sm whitespace-nowrap
                         text-cyber-text-secondary hover:text-cyber-primary
                         transition-colors shrink-0"
            >
              {/* Source icon */}
              <span className={`${getSourceIcon(item.source).color}`}>
                {getSourceIcon(item.source).icon}
              </span>

              {/* Score badge */}
              <span
                className={`score-badge ${
                  item.score >= 8
                    ? "score-high"
                    : item.score >= 6
                    ? "score-medium"
                    : "score-low"
                }`}
              >
                {item.score.toFixed(1)}
              </span>

              {/* Title */}
              <span className="max-w-xs truncate">{item.title}</span>
            </a>
          ))}
        </div>
      </div>
    </div>
  );
}
