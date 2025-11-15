import axios, { AxiosError } from 'axios';

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

const api = axios.create({
  baseURL: API_URL,
  headers: {
    'Content-Type': 'application/json',
  },
  timeout: 15000, // 15 second timeout for all requests
  withCredentials: false, // Don't send credentials for CORS
});

// Request interceptor to handle FormData properly
api.interceptors.request.use((config) => {
  // If payload is FormData, remove Content-Type header to let axios set it with boundary
  if (config.data instanceof FormData) {
    delete config.headers['Content-Type'];
  }
  return config;
});

// Response interceptor for better error handling
api.interceptors.response.use(
  (response) => response,
  (error: AxiosError) => {
    // Enhanced error logging for debugging
    if (import.meta.env.DEV) {
      if (error.code === 'ECONNABORTED') {
        console.error('API Request timeout:', error.config?.url);
      } else if (error.code === 'ERR_NETWORK' || !error.response) {
        console.error('Network error - Backend may be down:', error.config?.url);
      } else {
        console.error('API Error:', error.response.status, error.config?.url, error.response.data);
      }
    }
    return Promise.reject(error);
  }
);

export default api;

