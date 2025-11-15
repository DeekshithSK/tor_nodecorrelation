import { useState, useEffect, useCallback } from 'react';
import api from '@/lib/api';

export function useHealthCheck() {
  const [isHealthy, setIsHealthy] = useState<boolean | null>(null);
  const [isChecking, setIsChecking] = useState(true);

  const checkHealth = useCallback(async () => {
    try {
      setIsChecking(true);
      const response = await api.get('/health', { 
        timeout: 5000,
        validateStatus: (status) => status < 500, // Accept 2xx, 3xx, 4xx as valid responses
      });
      const isHealthyStatus = response.status === 200 && response.data?.status === 'healthy';
      setIsHealthy(isHealthyStatus);
      
      if (import.meta.env.DEV && !isHealthyStatus) {
        console.warn('Health check failed:', response.status, response.data);
      }
    } catch (error: any) {
      setIsHealthy(false);
      if (import.meta.env.DEV) {
        if (error.code === 'ECONNABORTED') {
          console.error('Health check timeout - Backend may be slow or unresponsive');
        } else if (error.code === 'ERR_NETWORK') {
          console.error('Health check network error - Backend may be down at', api.defaults.baseURL);
        } else {
          console.error('Health check error:', error.message);
        }
      }
    } finally {
      setIsChecking(false);
    }
  }, []);

  useEffect(() => {
    checkHealth();
    // Check health every 10 seconds
    const interval = setInterval(checkHealth, 10000);
    return () => clearInterval(interval);
  }, [checkHealth]);

  return { isHealthy, isChecking, checkHealth };
}

