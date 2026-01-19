import { Wifi, WifiOff, Settings } from "lucide-react";
import { format } from "date-fns";
import { useNewsStore } from "../../stores/newsStore";

interface HeaderProps {
  isConnected: boolean;
}

export function Header({ isConnected }: HeaderProps) {
  const { lastUpdate, items } = useNewsStore();

  return (
    <header className="glass border-b border-cyber-border sticky top-0 z-40 pt-safe-top">
      <div className="px-4 md:px-6 py-3 flex items-center justify-between">
        {/* Logo */}
        <div className="flex items-center gap-3">
          <h1 className="text-xl md:text-2xl font-bold text-gradient">
            NEWS::RECSYS
          </h1>
          <span className="hidden md:inline text-cyber-text-muted text-sm font-mono">
            v0.1.0
          </span>
        </div>

        {/* Status */}
        <div className="flex items-center gap-4">
          {/* Item count */}
          <div className="hidden sm:flex items-center gap-2 text-sm text-cyber-text-secondary">
            <span className="font-mono">{items.length}</span>
            <span>items</span>
          </div>

          {/* Last update */}
          {lastUpdate && (
            <div className="hidden md:block text-sm text-cyber-text-muted font-mono">
              {format(lastUpdate, "HH:mm:ss")}
            </div>
          )}

          {/* Connection status */}
          <div
            className={`flex items-center gap-2 px-3 py-1.5 rounded-full text-sm font-medium ${
              isConnected
                ? "bg-cyber-success/20 text-cyber-success"
                : "bg-cyber-danger/20 text-cyber-danger"
            }`}
          >
            {isConnected ? (
              <>
                <Wifi className="w-4 h-4" />
                <span className="hidden sm:inline">LIVE</span>
              </>
            ) : (
              <>
                <WifiOff className="w-4 h-4" />
                <span className="hidden sm:inline">OFFLINE</span>
              </>
            )}
          </div>

          {/* Settings button */}
          <button className="touch-target text-cyber-text-secondary hover:text-cyber-primary transition-colors">
            <Settings className="w-5 h-5" />
          </button>
        </div>
      </div>
    </header>
  );
}
