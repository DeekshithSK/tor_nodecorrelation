import { useEffect, useRef, useState, useCallback } from 'react';

type WebSocketEvent = {
  event: string;
  timestamp: string;
  data?: any;
  message?: string;
};

const WS_URL = import.meta.env.VITE_WS_URL || 'ws://localhost:8000';

export function useWebSocket(path: string = '/ws/correlation') {
  const [isConnected, setIsConnected] = useState(false);
  const [lastMessage, setLastMessage] = useState<WebSocketEvent | null>(null);
  const [messages, setMessages] = useState<WebSocketEvent[]>([]);
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const reconnectAttemptsRef = useRef(0);

  const connect = useCallback(() => {
    try {
      const ws = new WebSocket(`${WS_URL}${path}`);
      wsRef.current = ws;

      ws.onopen = () => {
        setIsConnected(true);
        reconnectAttemptsRef.current = 0; // Reset on successful connection
        if (import.meta.env.DEV) {
          console.log('WebSocket connected');
        }
      };

      ws.onmessage = (event) => {
        try {
          const data: WebSocketEvent = JSON.parse(event.data);
          setLastMessage(data);
          setMessages((prev) => [...prev, data]);
        } catch (err) {
          console.error('Error parsing WebSocket message:', err);
        }
      };

      ws.onerror = (error) => {
        // Only log errors in development and suppress connection errors
        // Connection errors are expected when backend is not running
        setIsConnected(false);
        // Don't log to console to reduce noise - connection state is handled by onclose
      };

      ws.onclose = (event) => {
        setIsConnected(false);
        
        // Only reconnect if it wasn't a clean close or if it was an unexpected close
        // 1000 = normal closure, 1005 = no status received (browser close)
        // 1006 = abnormal closure (connection lost)
        // Don't reconnect if it's a normal browser/page close
        if (event.code === 1006 || (event.code !== 1000 && event.code !== 1005)) {
          // Increment reconnection attempts
          reconnectAttemptsRef.current += 1;
          
          // Exponential backoff: 3s, 6s, 12s, 24s, max 30s
          const maxAttempts = 10;
          if (reconnectAttemptsRef.current < maxAttempts) {
            const delay = Math.min(30000, 3000 * Math.pow(2, Math.min(reconnectAttemptsRef.current - 1, 4)));
            reconnectTimeoutRef.current = setTimeout(() => {
              connect();
            }, delay);
          }
        }
      };
    } catch (err) {
      console.error('Error connecting WebSocket:', err);
    }
  }, [path]);

  useEffect(() => {
    connect();

    return () => {
      if (reconnectTimeoutRef.current) {
        clearTimeout(reconnectTimeoutRef.current);
      }
      if (wsRef.current) {
        wsRef.current.close();
      }
    };
  }, [connect]);

  const sendMessage = useCallback((message: string) => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(message);
    }
  }, []);

  return {
    isConnected,
    lastMessage,
    messages,
    sendMessage,
  };
}

