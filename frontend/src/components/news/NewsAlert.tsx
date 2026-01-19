import { useEffect, useRef } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { AlertTriangle, ExternalLink, Check, X } from "lucide-react";
import { formatDistanceToNow } from "date-fns";
import { NewsItem } from "../../types/news";
import { useFeedback } from "../../hooks/useFeedback";
import { useNewsStore } from "../../stores/newsStore";
import { getSourceIcon } from "../../utils/sourceIcons";

interface NewsAlertProps {
  item: NewsItem;
}

export function NewsAlert({ item }: NewsAlertProps) {
  const { recordConfirm, recordDismiss, startTracking, stopTracking } = useFeedback();
  const { dismissAlert, confirmAlert, markAsRead } = useNewsStore();
  const startTimeRef = useRef(Date.now());

  const sourceInfo = getSourceIcon(item.source);

  // Start tracking when alert is shown
  useEffect(() => {
    startTracking(item.id);

    return () => {
      stopTracking(item.id);
    };
  }, [item.id, startTracking, stopTracking]);

  const handleConfirm = () => {
    recordConfirm(item.id);
    markAsRead(item.id);
    confirmAlert();
  };

  const handleDismiss = () => {
    recordDismiss(item.id);
    dismissAlert();
  };

  const handleOpenLink = () => {
    if (item.url) {
      window.open(item.url, "_blank", "noopener,noreferrer");
      markAsRead(item.id);
    }
  };

  return (
    <AnimatePresence>
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
        className="alert-popup"
        onClick={handleDismiss}
      >
        <motion.div
          initial={{ scale: 0.9, y: 20 }}
          animate={{ scale: 1, y: 0 }}
          exit={{ scale: 0.9, y: 20 }}
          className="alert-content"
          onClick={(e) => e.stopPropagation()}
        >
          {/* Header */}
          <div className="flex items-center gap-3 mb-4">
            <div className="p-2 rounded-lg bg-cyber-danger/20 text-cyber-danger animate-pulse-glow">
              <AlertTriangle className="w-6 h-6" />
            </div>
            <div>
              <h2 className="text-lg font-bold text-cyber-primary">
                HIGH PRIORITY ALERT
              </h2>
              <div className="flex items-center gap-2 text-sm text-cyber-text-muted">
                <span className={sourceInfo.color}>{sourceInfo.icon}</span>
                <span>{sourceInfo.name}</span>
                <span>•</span>
                <span>
                  {formatDistanceToNow(new Date(item.collected_at), {
                    addSuffix: true,
                  })}
                </span>
              </div>
            </div>
            <div className="ml-auto">
              <span className="score-badge score-high text-lg">
                {item.score.toFixed(1)}
              </span>
            </div>
          </div>

          {/* Content */}
          <div className="mb-6">
            <h3 className="text-xl font-semibold text-cyber-text-primary mb-3">
              {item.title}
            </h3>
            {item.summary && (
              <p className="text-cyber-text-secondary leading-relaxed">
                {item.summary}
              </p>
            )}
          </div>

          {/* Tags */}
          {item.tags.length > 0 && (
            <div className="flex flex-wrap gap-2 mb-6">
              {item.tags.map((tag) => (
                <span
                  key={tag}
                  className="px-3 py-1 rounded-full text-sm
                             bg-cyber-primary/10 text-cyber-primary
                             border border-cyber-primary/30"
                >
                  {tag}
                </span>
              ))}
            </div>
          )}

          {/* Actions */}
          <div className="flex flex-col sm:flex-row gap-3">
            {/* Open link */}
            {item.url && (
              <button
                onClick={handleOpenLink}
                className="touch-target flex-1 flex items-center justify-center gap-2
                           px-4 py-3 rounded-lg bg-cyber-surface border border-cyber-border
                           text-cyber-text-secondary hover:text-cyber-primary
                           hover:border-cyber-primary/50 transition-colors"
              >
                <ExternalLink className="w-5 h-5" />
                <span>Open Article</span>
              </button>
            )}

            {/* Dismiss */}
            <button
              onClick={handleDismiss}
              className="touch-target flex-1 flex items-center justify-center gap-2
                         px-4 py-3 rounded-lg bg-cyber-surface border border-cyber-border
                         text-cyber-text-muted hover:text-cyber-danger
                         hover:border-cyber-danger/50 transition-colors"
            >
              <X className="w-5 h-5" />
              <span>Dismiss</span>
            </button>

            {/* Confirm */}
            <button
              onClick={handleConfirm}
              className="touch-target flex-1 flex items-center justify-center gap-2
                         px-4 py-3 rounded-lg bg-cyber-primary/20 border border-cyber-primary
                         text-cyber-primary hover:bg-cyber-primary/30
                         shadow-glow transition-colors"
            >
              <Check className="w-5 h-5" />
              <span>Mark Important</span>
            </button>
          </div>
        </motion.div>
      </motion.div>
    </AnimatePresence>
  );
}
