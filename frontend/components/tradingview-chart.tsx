"use client";

interface TradingViewChartProps {
  symbol: string;
  interval?: string;
}

export function TradingViewChart({ symbol, interval = "D" }: TradingViewChartProps) {
  const upper = symbol.toUpperCase();
  const resolved = upper.includes(":") ? upper : `NASDAQ:${upper}`;
  const src = `https://s.tradingview.com/widgetembed/?symbol=${encodeURIComponent(
    resolved
  )}&interval=${interval}&hidesidetoolbar=1&hidetoptoolbar=1&theme=dark&locale=en`;

  return (
    <div className="chart-frame">
      <iframe title={`TradingView ${symbol}`} src={src} width="100%" height="100%" />
    </div>
  );
}

