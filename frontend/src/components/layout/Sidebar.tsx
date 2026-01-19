import { useState } from "react";
import { ChevronLeft, ChevronRight, Filter, Star, Archive } from "lucide-react";
import { useNewsStore } from "../../stores/newsStore";
import { NewsTimeline } from "../news/NewsTimeline";

const SOURCES = [
  { id: "hackernews", name: "Hacker News", color: "text-orange-500" },
  { id: "github", name: "GitHub", color: "text-white" },
  { id: "weibo", name: "Weibo", color: "text-red-500" },
  { id: "rss", name: "RSS Feeds", color: "text-blue-400" },
  { id: "cailian", name: "Cailian", color: "text-yellow-500" },
];

export function Sidebar() {
  const [isOpen, setIsOpen] = useState(false);
  const {
    selectedSource,
    setSelectedSource,
    minScore,
    setMinScore,
    showArchived,
    setShowArchived,
    highPriorityItems,
  } = useNewsStore();

  return (
    <>
      {/* Toggle button (visible on mobile) */}
      <button
        onClick={() => setIsOpen(!isOpen)}
        className="fixed right-0 top-1/2 -translate-y-1/2 z-30 md:hidden
                   touch-target bg-cyber-surface border border-cyber-border
                   border-r-0 rounded-l-lg text-cyber-text-secondary
                   hover:text-cyber-primary hover:border-cyber-primary/50
                   transition-colors"
      >
        {isOpen ? (
          <ChevronRight className="w-5 h-5" />
        ) : (
          <ChevronLeft className="w-5 h-5" />
        )}
      </button>

      {/* Sidebar panel */}
      <aside
        className={`
          fixed md:relative right-0 top-0 h-full z-20
          w-80 max-w-[85vw] md:w-72 lg:w-80
          glass border-l border-cyber-border
          transform transition-transform duration-300 ease-in-out
          ${isOpen ? "translate-x-0" : "translate-x-full md:translate-x-0"}
          flex flex-col pt-safe-top pb-safe-bottom
        `}
      >
        {/* Filters section */}
        <div className="p-4 border-b border-cyber-border">
          <h2 className="flex items-center gap-2 text-lg font-semibold text-cyber-text-primary mb-4">
            <Filter className="w-5 h-5 text-cyber-primary" />
            Filters
          </h2>

          {/* Source filter */}
          <div className="mb-4">
            <label className="text-sm text-cyber-text-secondary mb-2 block">
              Source
            </label>
            <div className="flex flex-wrap gap-2">
              <button
                onClick={() => setSelectedSource(null)}
                className={`px-3 py-1.5 rounded-lg text-sm transition-colors ${
                  selectedSource === null
                    ? "bg-cyber-primary/20 text-cyber-primary border border-cyber-primary/50"
                    : "bg-cyber-surface text-cyber-text-secondary hover:text-cyber-text-primary"
                }`}
              >
                All
              </button>
              {SOURCES.map((source) => (
                <button
                  key={source.id}
                  onClick={() => setSelectedSource(source.id)}
                  className={`px-3 py-1.5 rounded-lg text-sm transition-colors ${
                    selectedSource === source.id
                      ? "bg-cyber-primary/20 text-cyber-primary border border-cyber-primary/50"
                      : `bg-cyber-surface ${source.color} hover:opacity-80`
                  }`}
                >
                  {source.name}
                </button>
              ))}
            </div>
          </div>

          {/* Score filter */}
          <div className="mb-4">
            <label className="text-sm text-cyber-text-secondary mb-2 block">
              Min Score: <span className="font-mono text-cyber-primary">{minScore.toFixed(1)}</span>
            </label>
            <input
              type="range"
              min="0"
              max="10"
              step="0.5"
              value={minScore}
              onChange={(e) => setMinScore(parseFloat(e.target.value))}
              className="w-full h-2 bg-cyber-border rounded-lg appearance-none cursor-pointer
                         [&::-webkit-slider-thumb]:appearance-none [&::-webkit-slider-thumb]:w-4
                         [&::-webkit-slider-thumb]:h-4 [&::-webkit-slider-thumb]:rounded-full
                         [&::-webkit-slider-thumb]:bg-cyber-primary [&::-webkit-slider-thumb]:shadow-glow"
            />
          </div>

          {/* Show archived toggle */}
          <label className="flex items-center gap-3 cursor-pointer">
            <input
              type="checkbox"
              checked={showArchived}
              onChange={(e) => setShowArchived(e.target.checked)}
              className="w-5 h-5 rounded bg-cyber-surface border-cyber-border
                         text-cyber-primary focus:ring-cyber-primary focus:ring-offset-0"
            />
            <span className="flex items-center gap-2 text-sm text-cyber-text-secondary">
              <Archive className="w-4 h-4" />
              Show Archived
            </span>
          </label>
        </div>

        {/* High priority section */}
        <div className="p-4 border-b border-cyber-border">
          <h2 className="flex items-center gap-2 text-lg font-semibold text-cyber-text-primary mb-3">
            <Star className="w-5 h-5 text-cyber-warning" />
            High Priority
            <span className="ml-auto text-sm font-mono text-cyber-warning">
              {highPriorityItems.length}
            </span>
          </h2>
          <div className="max-h-48 overflow-y-auto space-y-2">
            {highPriorityItems.slice(0, 5).map((item) => (
              <div
                key={item.id}
                className="text-sm text-cyber-text-secondary line-clamp-2
                           hover:text-cyber-text-primary cursor-pointer transition-colors"
              >
                {item.title}
              </div>
            ))}
            {highPriorityItems.length === 0 && (
              <div className="text-sm text-cyber-text-muted italic">
                No high-priority items
              </div>
            )}
          </div>
        </div>

        {/* Timeline */}
        <div className="flex-1 overflow-y-auto">
          <NewsTimeline />
        </div>
      </aside>

      {/* Backdrop for mobile */}
      {isOpen && (
        <div
          className="fixed inset-0 bg-black/50 z-10 md:hidden"
          onClick={() => setIsOpen(false)}
        />
      )}
    </>
  );
}
