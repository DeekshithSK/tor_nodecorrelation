import { useState, useCallback } from 'react';
import { useApi } from './useApi';
import { useWebSocketContext } from '@/contexts/WebSocketContext';

export function useCorrelation() {
  const { request, loading, error } = useApi();
  const { lastMessage, isConnected } = useWebSocketContext();
  // Load correlation ID from localStorage on mount
  const [correlationId, setCorrelationId] = useState<number | null>(() => {
    const saved = localStorage.getItem('lastCorrelationId');
    return saved ? parseInt(saved) : null;
  });

  const uploadEntryFlow = useCallback(
    async (file: File) => {
      const formData = new FormData();
      formData.append('file', file);
      const response = await request('post', '/flow/upload-entry', {}, formData);
      return response;
    },
    [request]
  );

  const uploadExitFlow = useCallback(
    async (file: File) => {
      const formData = new FormData();
      formData.append('file', file);
      const response = await request('post', '/flow/upload-exit', {}, formData);
      return response;
    },
    [request]
  );

  const runCorrelation = useCallback(
    async (entryFlowId: number, exitFlowId: number) => {
      const response = await request(
        'post',
        `/flow/run-correlation?entry_flow_id=${entryFlowId}&exit_flow_id=${exitFlowId}`
      );
      if (response?.correlation_id) {
        setCorrelationId(response.correlation_id);
        localStorage.setItem('lastCorrelationId', response.correlation_id.toString());
      }
      return response;
    },
    [request]
  );

  const getResults = useCallback(
    async (id: number) => {
      const response = await request('get', `/flow/get-results?id=${id}`);
      return response;
    },
    [request]
  );

  return {
    uploadEntryFlow,
    uploadExitFlow,
    runCorrelation,
    getResults,
    correlationId,
    loading,
    error,
    lastMessage,
    isConnected,
  };
}

