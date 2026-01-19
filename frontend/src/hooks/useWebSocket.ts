import { useEffect, useRef, useCallback } from "react";
import { useNewsStore } from "../stores/newsStore";
import { FeedbackSignal, NewsItem, WebSocketMessage } from "../types/news";

const WS_URL = import.meta.env.VITE_WS_URL || `ws://${window.location.host}/ws`;

const RECONNECT_DELAY = 3000;
const MAX_RECONNECT_ATTEMPTS = 10;
const PING_INTERVAL = 30000;

export function useWebSocket() {
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectAttemptsRef = useRef(0);
  const pingIntervalRef = useRef<number | null>(null);

  const { addItem, setConnected } = useNewsStore();

  const connect = useCallback(() => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      return;
    }

    console.log("[WS] Connecting to", WS_URL);

    const ws = new WebSocket(WS_URL);
    wsRef.current = ws;

    ws.onopen = () => {
      console.log("[WS] Connected");
      setConnected(true);
      reconnectAttemptsRef.current = 0;

      // Start ping interval
      pingIntervalRef.current = window.setInterval(() => {
        if (ws.readyState === WebSocket.OPEN) {
          ws.send(JSON.stringify({ type: "ping" }));
        }
      }, PING_INTERVAL);
    };

    ws.onmessage = (event) => {
      try {
        const message: WebSocketMessage = JSON.parse(event.data);

        switch (message.type) {
          case "news":
            // Add new news item
            addItem(message.payload as unknown as NewsItem);
            break;

          case "alert":
            // Alert is handled by the store when adding high-priority items
            console.log("[WS] Alert received:", message.payload);
            break;

          case "connected":
            console.log("[WS] Server acknowledged connection");
            break;

          case "feedback_ack":
            console.log("[WS] Feedback acknowledged:", message.payload);
            break;

          case "pong":
            // Heartbeat response
            break;

          case "error":
            console.error("[WS] Server error:", message.payload);
            break;

          default:
            console.log("[WS] Unknown message type:", message.type);
        }
      } catch (error) {
        console.error("[WS] Failed to parse message:", error);
      }
    };

    ws.onclose = (event) => {
      console.log("[WS] Disconnected:", event.code, event.reason);
      setConnected(false);

      // Clear ping interval
      if (pingIntervalRef.current) {
        clearInterval(pingIntervalRef.current);
        pingIntervalRef.current = null;
      }

      // Attempt reconnection
      if (reconnectAttemptsRef.current < MAX_RECONNECT_ATTEMPTS) {
        reconnectAttemptsRef.current++;
        console.log(
          `[WS] Reconnecting in ${RECONNECT_DELAY}ms (attempt ${reconnectAttemptsRef.current}/${MAX_RECONNECT_ATTEMPTS})`
        );
        setTimeout(connect, RECONNECT_DELAY);
      } else {
        console.error("[WS] Max reconnection attempts reached");
      }
    };

    ws.onerror = (error) => {
      console.error("[WS] Error:", error);
    };
  }, [addItem, setConnected]);

  const disconnect = useCallback(() => {
    if (pingIntervalRef.current) {
      clearInterval(pingIntervalRef.current);
      pingIntervalRef.current = null;
    }

    if (wsRef.current) {
      wsRef.current.close();
      wsRef.current = null;
    }

    setConnected(false);
  }, [setConnected]);

  const sendFeedback = useCallback((feedback: FeedbackSignal) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(
        JSON.stringify({
          type: "feedback",
          payload: {
            ...feedback,
            timestamp: feedback.timestamp || new Date().toISOString(),
          },
        })
      );
      return true;
    }
    return false;
  }, []);

  // Connect on mount, disconnect on unmount
  useEffect(() => {
    connect();

    return () => {
      disconnect();
    };
  }, [connect, disconnect]);

  return {
    isConnected: useNewsStore((state) => state.isConnected),
    sendFeedback,
    reconnect: connect,
  };
}
