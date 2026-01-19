import { useCallback, useRef } from "react";
import { FeedbackSignal, FeedbackType } from "../types/news";

const API_URL = import.meta.env.VITE_API_URL || "/api";

interface FeedbackTracker {
  newsId: string;
  startTime: number;
  feedbackSent: boolean;
}

export function useFeedback() {
  const trackersRef = useRef<Map<string, FeedbackTracker>>(new Map());
  const pendingFeedbackRef = useRef<FeedbackSignal[]>([]);

  // Send feedback to the server
  const sendFeedback = useCallback(async (feedback: FeedbackSignal) => {
    try {
      const response = await fetch(`${API_URL}/feedback`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(feedback),
      });

      if (!response.ok) {
        throw new Error(`HTTP error: ${response.status}`);
      }

      return true;
    } catch (error) {
      console.error("Failed to send feedback:", error);
      // Queue for later retry
      pendingFeedbackRef.current.push(feedback);
      return false;
    }
  }, []);

  // Send batch feedback
  const sendBatchFeedback = useCallback(async () => {
    if (pendingFeedbackRef.current.length === 0) return;

    const batch = [...pendingFeedbackRef.current];
    pendingFeedbackRef.current = [];

    try {
      const response = await fetch(`${API_URL}/feedback/batch`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(batch),
      });

      if (!response.ok) {
        // Re-queue failed feedback
        pendingFeedbackRef.current = [...batch, ...pendingFeedbackRef.current];
      }
    } catch (error) {
      console.error("Failed to send batch feedback:", error);
      pendingFeedbackRef.current = [...batch, ...pendingFeedbackRef.current];
    }
  }, []);

  // Start tracking hover/read time
  const startTracking = useCallback((newsId: string) => {
    if (!trackersRef.current.has(newsId)) {
      trackersRef.current.set(newsId, {
        newsId,
        startTime: Date.now(),
        feedbackSent: false,
      });
    }
  }, []);

  // Stop tracking and send appropriate feedback
  const stopTracking = useCallback(
    (newsId: string) => {
      const tracker = trackersRef.current.get(newsId);
      if (!tracker || tracker.feedbackSent) return;

      const duration = Date.now() - tracker.startTime;

      // Determine feedback type based on duration
      let feedbackType: FeedbackType;
      if (duration >= 5000) {
        // 5+ seconds = read
        feedbackType = "read";
      } else if (duration >= 1000) {
        // 1-5 seconds = hover
        feedbackType = "hover";
      } else {
        // Less than 1 second, don't track
        trackersRef.current.delete(newsId);
        return;
      }

      tracker.feedbackSent = true;

      sendFeedback({
        news_id: newsId,
        feedback_type: feedbackType,
        duration_ms: duration,
      });

      // Clean up after a delay
      setTimeout(() => {
        trackersRef.current.delete(newsId);
      }, 60000); // Keep for 1 minute to prevent duplicate tracking
    },
    [sendFeedback]
  );

  // Record dismiss feedback
  const recordDismiss = useCallback(
    (newsId: string) => {
      const tracker = trackersRef.current.get(newsId);
      const duration = tracker ? Date.now() - tracker.startTime : 0;

      sendFeedback({
        news_id: newsId,
        feedback_type: "dismiss",
        duration_ms: duration,
      });

      trackersRef.current.delete(newsId);
    },
    [sendFeedback]
  );

  // Record confirm feedback
  const recordConfirm = useCallback(
    (newsId: string) => {
      const tracker = trackersRef.current.get(newsId);
      const duration = tracker ? Date.now() - tracker.startTime : 0;

      sendFeedback({
        news_id: newsId,
        feedback_type: "confirm",
        duration_ms: duration,
      });

      if (tracker) {
        tracker.feedbackSent = true;
      }
    },
    [sendFeedback]
  );

  // Record archive reopen feedback
  const recordArchiveReopen = useCallback(
    (newsId: string) => {
      sendFeedback({
        news_id: newsId,
        feedback_type: "archive_reopen",
      });
    },
    [sendFeedback]
  );

  return {
    startTracking,
    stopTracking,
    recordDismiss,
    recordConfirm,
    recordArchiveReopen,
    sendBatchFeedback,
  };
}
