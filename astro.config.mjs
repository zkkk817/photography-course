import { defineConfig } from 'astro/config';
import mdx from '@astrojs/mdx';
import tailwindcss from '@tailwindcss/vite';
import rehypeCourseSections from './src/utils/rehype-course-sections.mjs';

function normalizeBase(raw) {
  const trimmed = (raw || '').trim();
  if (!trimmed || trimmed === '/') return '/';
  const withLead = trimmed.startsWith('/') ? trimmed : `/${trimmed}`;
  return withLead.endsWith('/') ? withLead : `${withLead}/`;
}

const base = normalizeBase(process.env.BASE_PATH);
const site = process.env.SITE_URL?.trim() || undefined;

export default defineConfig({
  ...(site ? { site } : {}),
  base,
  output: 'static',
  integrations: [mdx()],
  markdown: {
    rehypePlugins: [[rehypeCourseSections, { base }]],
  },
  vite: {
    plugins: [tailwindcss()],
  },
});
