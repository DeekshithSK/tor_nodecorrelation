import { useCallback, useState } from 'react';
import { Upload, File, X } from 'lucide-react';
import { motion } from 'framer-motion';
import Card from './ui/Card';
import { cn } from '@/lib/utils';

interface UploadBoxProps {
  title: string;
  description?: string;
  onUpload: (file: File) => Promise<void>;
  acceptedTypes?: string;
  disabled?: boolean;
}

export default function UploadBox({
  title,
  description,
  onUpload,
  acceptedTypes = '*/*',
  disabled = false,
}: UploadBoxProps) {
  const [file, setFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleFileSelect = useCallback(
    async (event: React.ChangeEvent<HTMLInputElement>) => {
      const selectedFile = event.target.files?.[0];
      if (!selectedFile) return;

      setFile(selectedFile);
      setError(null);
      setUploading(true);

      try {
        await onUpload(selectedFile);
      } catch (err: any) {
        setError(err.message || 'Upload failed');
      } finally {
        setUploading(false);
      }
    },
    [onUpload]
  );

  const handleRemove = useCallback(() => {
    setFile(null);
    setError(null);
  }, []);

  return (
    <Card className="p-6">
      <div className="space-y-4">
        <div>
          <h3 className="text-lg font-semibold mb-1">{title}</h3>
          {description && <p className="text-sm text-muted-foreground">{description}</p>}
        </div>

        {!file ? (
          <label
            className={cn(
              'flex flex-col items-center justify-center w-full h-32 border-2 border-dashed rounded-lg cursor-pointer',
              'hover:bg-accent/50 transition-colors',
              disabled && 'opacity-50 cursor-not-allowed'
            )}
          >
            <input
              type="file"
              className="hidden"
              accept={acceptedTypes}
              onChange={handleFileSelect}
              disabled={disabled || uploading}
            />
            <Upload className="w-8 h-8 mb-2 text-primary" />
            <p className="text-sm text-muted-foreground">
              Click to upload or drag and drop
            </p>
          </label>
        ) : (
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            className="flex items-center justify-between p-4 bg-secondary rounded-lg"
          >
            <div className="flex items-center gap-3">
              <File className="w-5 h-5 text-primary" />
              <div>
                <p className="text-sm font-medium">{file.name}</p>
                <p className="text-xs text-muted-foreground">
                  {(file.size / 1024).toFixed(2)} KB
                </p>
              </div>
            </div>
            {!uploading && (
              <button
                onClick={handleRemove}
                className="p-1 hover:bg-destructive/20 rounded transition-colors"
              >
                <X className="w-4 h-4" />
              </button>
            )}
          </motion.div>
        )}

        {uploading && (
          <div className="text-center text-sm text-muted-foreground">Uploading...</div>
        )}

        {error && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            className="text-sm text-destructive"
          >
            {error}
          </motion.div>
        )}
      </div>
    </Card>
  );
}

