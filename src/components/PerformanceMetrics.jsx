import React from 'react';
import { useChat } from '../hooks/useChat';

export const PerformanceMetrics = () => {
  const { performanceMetrics } = useChat();

  if (!performanceMetrics) {
    return (
      <div className="rounded-2xl p-4"
        style={{ background: 'rgba(255,255,255,0.6)', border: '1px solid var(--ui-panel-border)' }}>
        <p className="text-sm" style={{ color: 'var(--ink-dim)' }}>
          No timing yet. Ask a question to see how the answer was retrieved and spoken.
        </p>
      </div>
    );
  }

  const metrics = [
    { label: 'Speech → text', value: `${performanceMetrics.sttTime || '0.00'}s`,         color: 'var(--kz-sky)',        description: 'MangiSoz STT transcription' },
    { label: 'Legal search',  value: `${performanceMetrics.ragTime || '0.00'}s`,         color: 'var(--kz-gold)',       description: 'RAG: retrieve articles from KZ law index' },
    { label: 'Legal answer',  value: `${performanceMetrics.oylanTime}s`,                 color: 'var(--kz-sky-strong)', description: 'Groq / Oylan LLM response' },
    { label: 'Text → speech', value: `${performanceMetrics.mangiSozTime}s`,              color: 'var(--kz-gold-bright)',description: 'MangiSoz TTS (parallel halves)' },
    { label: 'Total',         value: `${performanceMetrics.totalTime}s`,                 color: 'var(--ink)',           description: 'End-to-end latency' },
  ];

  const pct = (v) => ((parseFloat(v) / parseFloat(performanceMetrics.totalTime)) * 100);

  const bars = [
    { key: 'STT',    value: performanceMetrics.sttTime,      color: 'var(--kz-sky)' },
    { key: 'Search', value: performanceMetrics.ragTime,      color: 'var(--kz-gold)' },
    { key: 'LLM',    value: performanceMetrics.oylanTime,    color: 'var(--kz-sky-strong)' },
    { key: 'TTS',    value: performanceMetrics.mangiSozTime, color: 'var(--kz-gold-bright)' },
  ];

  return (
    <div className="rounded-2xl p-4"
      style={{ background: 'rgba(255,255,255,0.6)', border: '1px solid var(--ui-panel-border)' }}>
      <div className="space-y-3">
        {metrics.map((metric, index) => (
          <div key={index} className="pb-3 last:pb-0"
            style={{ borderBottom: index < metrics.length - 1 ? '1px solid var(--ui-panel-border)' : 'none' }}>
            <div className="flex justify-between items-center mb-0.5">
              <span className="text-sm font-medium" style={{ color: 'var(--ink)' }}>{metric.label}</span>
              <span className="text-lg font-bold" style={{ color: metric.color }}>{metric.value}</span>
            </div>
            <p className="text-xs" style={{ color: 'var(--ink-mute)' }}>{metric.description}</p>
          </div>
        ))}
      </div>

      {/* Visual breakdown */}
      <div className="mt-4 pt-4" style={{ borderTop: '1px solid var(--ui-panel-border)' }}>
        <p className="text-[10px] uppercase tracking-widest mb-2" style={{ color: 'var(--ink-mute)' }}>Processing breakdown</p>
        <div className="space-y-2">
          {bars.map((bar) => (
            (bar.value > 0) && (
              <div key={bar.key} className="flex items-center gap-2">
                <div className="text-xs w-14" style={{ color: 'var(--ink-dim)' }}>{bar.key}</div>
                <div className="flex-1 h-2.5 rounded-full overflow-hidden" style={{ background: 'rgba(11,96,114,0.10)' }}>
                  <div className="h-full rounded-full transition-[width] duration-700"
                    style={{ width: `${pct(bar.value)}%`, background: bar.color }} />
                </div>
                <div className="text-xs w-10 text-right" style={{ color: 'var(--ink-dim)' }}>
                  {pct(bar.value).toFixed(0)}%
                </div>
              </div>
            )
          ))}
        </div>
      </div>
    </div>
  );
};
