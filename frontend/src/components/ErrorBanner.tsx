import React from 'react';
import { AlertCircle } from 'lucide-react';

export const ErrorBanner: React.FC<{ message: string; onDismiss?: () => void }> = ({
  message,
  onDismiss,
}) => (
  <div className="bg-rose-50 border border-rose-200 text-rose-800 rounded-xl px-4 py-3 flex items-center justify-between gap-3 text-sm">
    <div className="flex items-center gap-2.5">
      <AlertCircle className="w-4 h-4 text-rose-600 shrink-0" />
      <span>{message}</span>
    </div>
    {onDismiss && (
      <button
        onClick={onDismiss}
        className="text-xs font-medium text-rose-700 hover:text-rose-900 underline"
      >
        Dismiss
      </button>
    )}
  </div>
);
