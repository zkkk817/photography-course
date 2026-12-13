export type CountdownTier = 'urgent' | 'warning' | 'normal';

export function getLocalTodayIso(now: Date = new Date()): string {
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, '0');
  const d = String(now.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

export function diffCalendarDays(deadlineIso: string, todayIso: string): number {
  const dm = /^(\d{4})-(\d{2})-(\d{2})$/.exec(deadlineIso);
  const tm = /^(\d{4})-(\d{2})-(\d{2})$/.exec(todayIso);
  if (!dm || !tm) return -1;
  const dUtc = Date.UTC(Number(dm[1]), Number(dm[2]) - 1, Number(dm[3]));
  const tUtc = Date.UTC(Number(tm[1]), Number(tm[2]) - 1, Number(tm[3]));
  return Math.round((dUtc - tUtc) / 86_400_000);
}

export function getCountdownDisplay(daysRemaining: number, compact = false): {
  text: string;
  tier: CountdownTier;
  badgeClass: string;
} {
  const tier: CountdownTier =
    daysRemaining <= 7 ? 'urgent' : daysRemaining <= 30 ? 'warning' : 'normal';
  const text =
    daysRemaining === 0
      ? '今日截稿'
      : compact
      ? `剩 ${String(daysRemaining).padStart(2, '0')} 天`
      : `剩余 ${String(daysRemaining).padStart(2, '0')} 天`;
  const badgeClass =
    tier === 'urgent'
      ? 'border-[rgba(224,90,90,0.45)] bg-[rgba(224,90,90,0.14)] text-[var(--status-danger)]'
      : tier === 'warning'
      ? 'border-[rgba(229,169,60,0.45)] bg-[rgba(229,169,60,0.14)] text-[var(--status-warning)]'
      : 'border-[var(--border-subtle)] bg-[var(--bg-elevated)] text-[var(--text-secondary)]';
  return { text, tier, badgeClass };
}

export function watchLocalDateChange(onChange: (nextIso: string) => void): () => void {
  if (typeof window === 'undefined') return () => {};
  let lastIso = getLocalTodayIso();
  let midnightTimer: number | undefined;

  const scheduleNextMidnight = () => {
    window.clearTimeout(midnightTimer);
    const now = new Date();
    const nextMidnight = new Date(
      now.getFullYear(),
      now.getMonth(),
      now.getDate() + 1,
      0,
      0,
      0,
      200
    );
    const delay = Math.min(Math.max(200, nextMidnight.getTime() - now.getTime()), 86_400_500);
    midnightTimer = window.setTimeout(() => {
      check();
      scheduleNextMidnight();
    }, delay);
  };

  const check = () => {
    const curIso = getLocalTodayIso();
    if (curIso !== lastIso) {
      lastIso = curIso;
      onChange(curIso);
      scheduleNextMidnight();
    }
  };

  scheduleNextMidnight();
  const intervalId = window.setInterval(check, 30_000);
  const onVis = () => {
    if (document.visibilityState === 'visible') check();
  };
  document.addEventListener('visibilitychange', onVis);
  window.addEventListener('focus', check);

  return () => {
    window.clearTimeout(midnightTimer);
    window.clearInterval(intervalId);
    document.removeEventListener('visibilitychange', onVis);
    window.removeEventListener('focus', check);
  };
}
