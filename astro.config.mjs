import { defineConfig } from 'astro/config';
import mdx from '@astrojs/mdx';
import tailwindcss from '@tailwindcss/vite';
import rehypeCourseSections from './src/utils/rehype-course-sections.mjs';

export default defineConfig({
  output: 'static',
  integrations: [mdx()],
  markdown: {
    rehypePlugins: [rehypeCourseSections],
  },
  vite: {
    plugins: [tailwindcss()],
  },
});
