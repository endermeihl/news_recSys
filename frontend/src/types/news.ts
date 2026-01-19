export type NewsSource =
  | "hackernews"
  | "bloomberg"
  | "reuters"
  | "cailian"
  | "weibo"
  | "github"
  | "rss";

export type NewsPriority = "high" | "medium" | "low";

export type FeedbackType =
  | "dismiss"
  | "hover"
  | "read"
  | "confirm"
  | "archive_reopen";

export interface NewsItem {
  id: string;
  source: NewsSource;
  title: string;
  summary: string | null;
  url: string | null;
  author: string | null;
  published_at: string;
  collected_at: string;
  score: number;
  priority: NewsPriority;
  score_breakdown: Record<string, number>;
  simhash: string | null;
  is_duplicate: boolean;
  duplicate_of: string | null;
  tags: string[];
  language: string;
  extra: Record<string, unknown>;
  is_read: boolean;
  is_archived: boolean;
}

export interface FeedbackSignal {
  news_id: string;
  feedback_type: FeedbackType;
  duration_ms?: number;
  timestamp?: string;
}

export interface WebSocketMessage {
  type: "news" | "alert" | "connected" | "feedback_ack" | "error" | "pong";
  payload: Record<string, unknown>;
  timestamp: string;
}

export interface NewsListResponse {
  items: NewsItem[];
  total: number;
  has_more: boolean;
}
