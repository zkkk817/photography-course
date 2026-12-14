const EXTERNAL_SCHEME_RE = /^[a-zA-Z][a-zA-Z\d+\-.]*:/;

/**
 * Normalize Vite/Astro BASE_URL so it always starts and ends with "/".
 */
export function getBasePath(): string {
  const raw = (import.meta.env.BASE_URL || '/').trim();
  if (!raw || raw === '/') return '/';
  const withLead = raw.startsWith('/') ? raw : `/${raw}`;
  return withLead.endsWith('/') ? withLead : `${withLead}/`;
}

/**
 * Prepend the configured site base path to root-relative internal URLs.
 * Leaves external URLs, protocol-relative URLs, hashes, and query strings untouched.
 */
export function withBase(input?: string | null): string {
  if (!input) return '';
  const path = input.trim();
  if (!path) return '';

  if (
    path.startsWith('#') ||
    path.startsWith('?') ||
    path.startsWith('//') ||
    EXTERNAL_SCHEME_RE.test(path)
  ) {
    return path;
  }

  const base = getBasePath();
  if (base === '/') {
    return path.startsWith('/') ? path : `/${path}`;
  }

  const baseNoTrailing = base.slice(0, -1);
  if (
    path === baseNoTrailing ||
    path.startsWith(base) ||
    path.startsWith(`${baseNoTrailing}?`) ||
    path.startsWith(`${baseNoTrailing}#`)
  ) {
    return path;
  }

  if (path === '/') {
    return base;
  }

  const clean = path.startsWith('/') ? path.slice(1) : path;
  return `${base}${clean}`;
}
