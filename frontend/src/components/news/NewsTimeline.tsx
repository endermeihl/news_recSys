import { useMemo } from "react";
import { format, isToday, isYesterday, startOfDay } from "date-fns";
import { Clock } from "lucide-react";
import { useNewsStore } from "../../stores/newsStore";
import { getSourceIcon } from "../../utils/sourceIcons";

export function NewsTimeline() {
  const { items } = useNewsStore();

  // Group items by date
  const groupedItems = useMemo(() => {
    const groups = new Map<string, typeof items>();

    items.forEach((item) => {
      const date = startOfDay(new Date(item.collected_at));
      const key = date.toISOString();

      if (!groups.has(key)) {
        groups.set(key, []);
      }
      groups.get(key)!.push(item);
    });

    // Sort groups by date (newest first) and limit items per group
    return Array.from(groups.entries())
      .sort((a, b) => new Date(b[0]).getTime() - new Date(a[0]).getTime())
      .slice(0, 7) // Last 7 days
      .map(([dateStr, groupItems]) => ({
        date: new Date(dateStr),
        items: groupItems.slice(0, 10), // Max 10 items per day
        total: groupItems.length,
      }));
  }, [items]);

  const formatDateHeader = (date: Date) => {
    if (isToday(date)) return "Today";
    if (isYesterday(date)) return "Yesterday";
    return format(date, "MMM d");
  };

  if (groupedItems.length === 0) {
    return (
      <div className="p-4 text-center text-cyber-text-muted">
        <Clock className="w-8 h-8 mx-auto mb-2 opacity-50" />
        <p className="text-sm">No timeline data</p>
      </div>
    );
  }

  return (
    <div className="p-4">
      <h2 className="flex items-center gap-2 text-lg font-semibold text-cyber-text-primary mb-4">
        <Clock className="w-5 h-5 text-cyber-accent" />
        Timeline
      </h2>

      <div className="space-y-4">
        {groupedItems.map(({ date, items: dayItems, total }) => (
          <div key={date.toISOString()}>
            {/* Date header */}
            <div className="flex items-center justify-between mb-2">
              <span className="text-sm font-medium text-cyber-primary">
                {formatDateHeader(date)}
              </span>
              <span className="text-xs text-cyber-text-muted">
                {total} items
              </span>
            </div>

            {/* Timeline items */}
            <div className="relative pl-4 border-l border-cyber-border space-y-2">
              {dayItems.map((item) => {
                const sourceInfo = getSourceIcon(item.source);
                return (
                  <div
                    key={item.id}
                    className="relative group cursor-pointer"
                  >
                    {/* Timeline dot */}
                    <div
                      className={`absolute -left-[21px] w-2 h-2 rounded-full
                                  ${
                                    item.priority === "high"
                                      ? "bg-cyber-danger"
                                      : item.priority === "medium"
                                      ? "bg-cyber-warning"
                                      : "bg-cyber-border"
                                  }`}
                    />

                    {/* Item content */}
                    <div
                      className="p-2 rounded hover:bg-cyber-surface/50 transition-colors"
                    >
                      <div className="flex items-center gap-2 mb-1">
                        <span className={`${sourceInfo.color} opacity-70`}>
                          {sourceInfo.icon}
                        </span>
                        <span className="text-xs text-cyber-text-muted">
                          {format(new Date(item.collected_at), "HH:mm")}
                        </span>
                        <span
                          className={`text-xs font-mono ${
                            item.score >= 8
                              ? "text-cyber-primary"
                              : item.score >= 6
                              ? "text-cyber-accent"
                              : "text-cyber-text-muted"
                          }`}
                        >
                          {item.score.toFixed(1)}
                        </span>
                      </div>
                      <p
                        className="text-sm text-cyber-text-secondary line-clamp-1
                                   group-hover:text-cyber-text-primary transition-colors"
                      >
                        {item.title}
                      </p>
                    </div>
                  </div>
                );
              })}

              {/* Show more indicator */}
              {total > dayItems.length && (
                <div className="pl-2 text-xs text-cyber-text-muted">
                  +{total - dayItems.length} more
                </div>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
