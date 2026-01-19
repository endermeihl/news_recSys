import { Flame, Github, Rss, TrendingUp, Newspaper } from "lucide-react";
import { NewsSource } from "../types/news";

interface SourceIconInfo {
  icon: React.ReactNode;
  color: string;
  name: string;
}

export function getSourceIcon(source: NewsSource): SourceIconInfo {
  switch (source) {
    case "hackernews":
      return {
        icon: <Flame className="w-4 h-4" />,
        color: "text-orange-500",
        name: "Hacker News",
      };
    case "github":
      return {
        icon: <Github className="w-4 h-4" />,
        color: "text-white",
        name: "GitHub",
      };
    case "weibo":
      return {
        icon: <TrendingUp className="w-4 h-4" />,
        color: "text-red-500",
        name: "Weibo",
      };
    case "bloomberg":
    case "reuters":
      return {
        icon: <Newspaper className="w-4 h-4" />,
        color: "text-blue-400",
        name: source === "bloomberg" ? "Bloomberg" : "Reuters",
      };
    case "cailian":
      return {
        icon: <TrendingUp className="w-4 h-4" />,
        color: "text-yellow-500",
        name: "Cailian",
      };
    case "rss":
    default:
      return {
        icon: <Rss className="w-4 h-4" />,
        color: "text-cyber-primary",
        name: "RSS",
      };
  }
}
