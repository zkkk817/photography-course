import { defineCollection, z } from 'astro:content';
import { glob } from 'astro/loaders';

const courses = defineCollection({
  loader: glob({ pattern: '**/*.mdx', base: './src/content/courses' }),
  schema: z.object({
    id: z.string(),
    order: z.number(),
    stage: z.string(),
    stageTitle: z.string(),
    title: z.string(),
    subtitle: z.string(),
    summary: z.string(),
    readingTime: z.string(),
    difficulty: z.string(),
    mvp: z.boolean().default(true),
    updatedAt: z.string(),
    prerequisites: z.array(z.string()).default([]),
    cover: z.object({
      src: z.string(),
      alt: z.string(),
      photographer: z.string(),
      source: z.string(),
      sourceUrl: z.string(),
      license: z.string(),
    }),
    keyTakeaways: z.array(z.string()).min(1),
    exif: z.object({
      focalLength: z.string(),
      aperture: z.string(),
      shutterSpeed: z.string(),
      iso: z.string(),
      wbOrEv: z.string(),
      cameraOrMetering: z.string(),
      rationale: z.array(z.string()).default([]),
    }),
    beforeAfter: z.object({
      beforeSrc: z.string(),
      afterSrc: z.string(),
      beforeLabel: z.string(),
      afterLabel: z.string(),
      steps: z.array(z.string()).default([]),
    }),
    exercise: z.object({
      title: z.string(),
      task: z.string(),
      acceptanceCriteria: z.array(z.string()).default([]),
    }),
    selfCheck: z.array(
      z.object({
        symptom: z.string(),
        step: z.string(),
        fix: z.string(),
      })
    ),
    quiz: z.array(
      z.object({
        question: z.string(),
        options: z.array(z.string()),
        answerIndex: z.number(),
        explanation: z.string(),
      })
    ),
    glossaryTerms: z.array(z.string()).default([]),
  }),
});

const glossary = defineCollection({
  loader: glob({ pattern: '**/*.mdx', base: './src/content/glossary' }),
  schema: z.object({
    term: z.string(),
    en: z.string(),
    slug: z.string(),
    category: z.string(),
    shortDef: z.string(),
    relatedLessons: z.array(z.string()).default([]),
    updatedAt: z.string(),
  }),
});

export const collections = { courses, glossary };
