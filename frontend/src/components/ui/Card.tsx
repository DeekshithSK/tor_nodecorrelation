import { HTMLAttributes, forwardRef } from 'react';
import { cn } from '@/lib/utils';

interface CardProps extends HTMLAttributes<HTMLDivElement> {}

const Card = forwardRef<HTMLDivElement, CardProps>(({ className, ...props }, ref) => {
  return (
    <div
      ref={ref}
      className={cn(
        'glass rounded-lg border p-6 shadow-lg',
        className
      )}
      {...props}
    />
  );
});

Card.displayName = 'Card';

export default Card;

