import { create } from "zustand";
import { NewsItem, NewsPriority } from "../types/news";

interface NewsState {
  // News items
  items: NewsItem[];
  highPriorityItems: NewsItem[];

  // Alerts
  currentAlert: NewsItem | null;
  alertQueue: NewsItem[];

  // Filters
  selectedSource: string | null;
  minScore: number;
  showArchived: boolean;

  // Connection
  isConnected: boolean;
  lastUpdate: Date | null;

  // Actions
  addItem: (item: NewsItem) => void;
  addItems: (items: NewsItem[]) => void;
  markAsRead: (id: string) => void;
  archiveItem: (id: string) => void;
  unarchiveItem: (id: string) => void;

  // Alert actions
  showNextAlert: () => void;
  dismissAlert: () => void;
  confirmAlert: () => void;

  // Filter actions
  setSelectedSource: (source: string | null) => void;
  setMinScore: (score: number) => void;
  setShowArchived: (show: boolean) => void;

  // Connection actions
  setConnected: (connected: boolean) => void;

  // Computed
  getFilteredItems: () => NewsItem[];
}

const MAX_ITEMS = 500;

export const useNewsStore = create<NewsState>((set, get) => ({
  // Initial state
  items: [],
  highPriorityItems: [],
  currentAlert: null,
  alertQueue: [],
  selectedSource: null,
  minScore: 0,
  showArchived: false,
  isConnected: false,
  lastUpdate: null,

  // Add a single news item
  addItem: (item: NewsItem) => {
    set((state) => {
      // Check for duplicates
      if (state.items.some((i) => i.id === item.id)) {
        return state;
      }

      const newItems = [item, ...state.items].slice(0, MAX_ITEMS);
      const newHighPriority = item.priority === "high"
        ? [item, ...state.highPriorityItems].slice(0, 50)
        : state.highPriorityItems;

      // Add to alert queue if high priority and not already showing
      const newAlertQueue =
        item.priority === "high"
          ? [...state.alertQueue, item]
          : state.alertQueue;

      // Show alert if none currently showing
      const shouldShowAlert =
        item.priority === "high" && state.currentAlert === null;

      return {
        items: newItems,
        highPriorityItems: newHighPriority,
        alertQueue: shouldShowAlert ? state.alertQueue : newAlertQueue,
        currentAlert: shouldShowAlert ? item : state.currentAlert,
        lastUpdate: new Date(),
      };
    });
  },

  // Add multiple items (from initial load)
  addItems: (items: NewsItem[]) => {
    set((state) => {
      const existingIds = new Set(state.items.map((i) => i.id));
      const newItems = items.filter((i) => !existingIds.has(i.id));

      return {
        items: [...newItems, ...state.items].slice(0, MAX_ITEMS),
        highPriorityItems: [...newItems, ...state.items]
          .filter((i) => i.priority === "high")
          .slice(0, 50),
        lastUpdate: new Date(),
      };
    });
  },

  // Mark item as read
  markAsRead: (id: string) => {
    set((state) => ({
      items: state.items.map((item) =>
        item.id === id ? { ...item, is_read: true } : item
      ),
    }));
  },

  // Archive item
  archiveItem: (id: string) => {
    set((state) => ({
      items: state.items.map((item) =>
        item.id === id ? { ...item, is_archived: true } : item
      ),
    }));
  },

  // Unarchive item
  unarchiveItem: (id: string) => {
    set((state) => ({
      items: state.items.map((item) =>
        item.id === id ? { ...item, is_archived: false } : item
      ),
    }));
  },

  // Show next alert from queue
  showNextAlert: () => {
    set((state) => {
      const [next, ...rest] = state.alertQueue;
      return {
        currentAlert: next || null,
        alertQueue: rest,
      };
    });
  },

  // Dismiss current alert
  dismissAlert: () => {
    const { showNextAlert } = get();
    set({ currentAlert: null });
    // Show next alert after a brief delay
    setTimeout(showNextAlert, 300);
  },

  // Confirm current alert (mark as important)
  confirmAlert: () => {
    const { currentAlert, markAsRead, showNextAlert } = get();
    if (currentAlert) {
      markAsRead(currentAlert.id);
    }
    set({ currentAlert: null });
    setTimeout(showNextAlert, 300);
  },

  // Set source filter
  setSelectedSource: (source: string | null) => {
    set({ selectedSource: source });
  },

  // Set minimum score filter
  setMinScore: (score: number) => {
    set({ minScore: score });
  },

  // Set show archived
  setShowArchived: (show: boolean) => {
    set({ showArchived: show });
  },

  // Set connection status
  setConnected: (connected: boolean) => {
    set({ isConnected: connected });
  },

  // Get filtered items
  getFilteredItems: () => {
    const { items, selectedSource, minScore, showArchived } = get();

    return items.filter((item) => {
      if (!showArchived && item.is_archived) return false;
      if (selectedSource && item.source !== selectedSource) return false;
      if (item.score < minScore) return false;
      return true;
    });
  },
}));
