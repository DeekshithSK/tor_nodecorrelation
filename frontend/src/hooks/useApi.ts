import { useState, useCallback } from 'react';
import api from '@/lib/api';

interface UseApiOptions {
  onSuccess?: (data: any) => void;
  onError?: (error: any) => void;
}

export function useApi<T = any>() {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<any>(null);
  const [data, setData] = useState<T | null>(null);

  const request = useCallback(
    async (
      method: 'get' | 'post' | 'put' | 'delete',
      url: string,
      options?: UseApiOptions,
      payload?: any
    ) => {
      setLoading(true);
      setError(null);

      try {
        let response;
        // For FormData, axios will automatically set Content-Type with boundary
        // No need to set headers manually

        if (method === 'get') {
          response = await api.get(url);
        } else if (method === 'post') {
          response = await api.post(url, payload);
        } else if (method === 'put') {
          response = await api.put(url, payload);
        } else {
          response = await api.delete(url);
        }

        setData(response.data);
        options?.onSuccess?.(response.data);
        return response.data;
      } catch (err: any) {
        setError(err.response?.data || err.message);
        options?.onError?.(err);
        throw err;
      } finally {
        setLoading(false);
      }
    },
    []
  );

  return { data, loading, error, request };
}

