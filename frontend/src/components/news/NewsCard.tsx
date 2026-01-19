import { useState, useRef, useEffect } from "react";
import { motion } from "framer-motion";
import {
  ExternalLink,
  Check,
  X,
  Archive,
  Clock,
  Tag,
} from "lucide-react";
import { formatDistanceToNow } from "date-fns";
import { NewsItem } from "../../types/news";
import { useFeedback } from "../../hooks/useFeedback";
import { useNewsStore } from "../../stores/newsStore";
import { getSourceIcon } from "../../utils/sourceIcons";

interface NewsCardProps {
  item: NewsItem;
}

export function NewsCard({ item }: NewsCardProps) {
  const [isHovered, setIsHovered] = useState(false);
  const { startTracking, stopTracking, recordConfirm, recordDismiss } = useFeedback();
  const { markAsRead, archiveItem } = useNewsStore();
  const hoverTimeoutRef = useRef<number | null>(null);

  const sourceInfo = getSourceIcon(item.source);

  // Track hover time for feedback
  useEffect(() => {
    if (isHovered) {
      hoverTimeoutRef.current = window.setTimeout(() => {
        startTracking(item.id);
      }, 500); // Start tracking after 500ms hover
    } else {
      if (hoverTimeoutRef.current) {
        clearTimeout(hoverTimeoutRef.current);
      }
      stopTracking(item.id);
    }

    return () => {
      if (hoverTimeoutRef.current) {
        clearTimeout(hoverTimeoutRef.current);
      }
    };
  }, [isHovered, item.id, startTracking, stopTracking]);

  const handleConfirm = () => {
    recordConfirm(item.id);
    markAsRead(item.id);
  };

  const handleDismiss = () => {
    recordDismiss(item.id);
    archiveItem(item.id);
  };

  const handleOpenLink = () => {
    if (item.url) {
      window.open(item.url, "_blank", "noopener,noreferrer");
      markAsRead(item.id);
    }
  };

  return (
    <motion.article
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, x: -100 }}
      className={`cyber-card p-4 ${
        item.is_read ? "opacity-60" : ""
      } ${item.priority === "high" ? "border-cyber-primary/50 shadow-glow" : ""}`}
      onMouseEnter={() => setIsHovered(true)}
      onMouseLeave={() => setIsHovered(false)}
    >
      {/* Header */}
      <div className="flex items-start justify-between gap-3 mb-2">
        {/* Source and score */}
        <div className="flex items-center gap-2">
          <span className={`${sourceInfo.color}`}>{sourceInfo.icon}</span>
          <span className="text-xs text-cyber-text-muted">{sourceInfo.name}</span>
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
        </div>

        {/* Time */}
        <div className="flex items-center gap-1 text-xs text-cyber-text-muted shrink-0">
          <Clock className="w-3 h-3" />
          <span>
            {formatDistanceToNow(new Date(item.collected_at), { addSuffix: true })}
          </span>
        </div>
      </div>

      {/* Title */}
      <h3 className="text-base md:text-lg font-medium text-cyber-text-primary mb-2 line-clamp-2">
        {item.title}
      </h3>

      {/* Summary */}
      {item.summary && (
        <p className="text-sm text-cyber-text-secondary mb-3 line-clamp-2">
          {item.summary}
        </p>
      )}

      {/* Tags */}
      {item.tags.length > 0 && (
        <div className="flex flex-wrap gap-1 mb-3">
          {item.tags.slice(0, 4).map((tag) => (
            <span
              key={tag}
              className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full
                         text-xs bg-cyber-border text-cyber-text-muted"
            >
              <Tag className="w-3 h-3" />
              {tag}
            </span>
          ))}
        </div>
      )}

      {/* Actions */}
      <div className="flex items-center gap-2 pt-2 border-t border-cyber-border">
        {/* Open link */}
        {item.url && (
          <button
            onClick={handleOpenLink}
            className="touch-target flex items-center gap-2 px-3 py-2 rounded-lg
                       text-sm text-cyber-text-secondary hover:text-cyber-primary
                       hover:bg-cyber-primary/10 transition-colors"
          >
            <ExternalLink className="w-4 h-4" />
            <span className="hidden sm:inline">Open</span>
          </button>
        )}

        {/* Spacer */}
        <div className="flex-1" />

        {/* Confirm (mark as important) */}
        <button
          onClick={handleConfirm}
          className="touch-target flex items-center gap-1 px-3 py-2 rounded-lg
                     text-sm text-cyber-success hover:bg-cyber-success/10
                     transition-colors"
        >
          <Check className="w-4 h-4" />
          <span className="hidden sm:inline">Important</span>
        </button>

        {/* Archive/Dismiss */}
        <button
          onClick={handleDismiss}
          className="touch-target flex items-center gap-1 px-3 py-2 rounded-lg
                     text-sm text-cyber-text-muted hover:text-cyber-danger
                     hover:bg-cyber-danger/10 transition-colors"
        >
          <Archive className="w-4 h-4" />
          <span className="hidden sm:inline">Archive</span>
        </button>
      </div>
    </motion.article>
  );
}
