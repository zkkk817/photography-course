export interface PhotoProgressState {
  completedLessons: string[];
  lastVisitedLesson: string;
  practiceDone: string[];
}

export interface MistakeRecord {
  lessonId: string;
  questionIndex: number;
  selectedIndex: number;
  updatedAt: string;
}

export interface BookmarksState {
  awards: string[];
  contests: string[];
  weekly: string[];
  columns: string[];
}

export type ChecklistState = Record<string, number[]>;

export const THEME_KEY = 'photo_learn_theme';
export const PROGRESS_KEY = 'photo_progress_v1';
export const MISTAKES_KEY = 'photo_mistakes_v1';
export const BOOKMARKS_KEY = 'photo_bookmarks_v1';
export const CHECKLIST_KEY = 'photo_checklist_v1';
export const STATE_EVENT = 'photo-state-changed';

function safeRead<T>(key: string, fallback: T): T {
  if (typeof window === 'undefined') return fallback;
  try {
    const raw = window.localStorage.getItem(key);
    if (!raw) return fallback;
    return JSON.parse(raw) as T;
  } catch {
    return fallback;
  }
}

function safeWrite<T>(key: string, value: T): void {
  if (typeof window === 'undefined') return;
  try {
    window.localStorage.setItem(key, JSON.stringify(value));
    window.dispatchEvent(new CustomEvent(STATE_EVENT, { detail: { key } }));
  } catch {
    // Ignore quota or private-mode errors gracefully
  }
}

export function getProgress(): PhotoProgressState {
  const data = safeRead<Partial<PhotoProgressState>>(PROGRESS_KEY, {});
  return {
    completedLessons: Array.isArray(data.completedLessons) ? data.completedLessons : [],
    lastVisitedLesson: typeof data.lastVisitedLesson === 'string' ? data.lastVisitedLesson : '',
    practiceDone: Array.isArray(data.practiceDone) ? data.practiceDone : [],
  };
}

export function setLastVisitedLesson(lessonId: string): void {
  const cur = getProgress();
  if (cur.lastVisitedLesson === lessonId) return;
  safeWrite(PROGRESS_KEY, { ...cur, lastVisitedLesson: lessonId });
}

export function markLessonCompleted(lessonId: string, completed = true): PhotoProgressState {
  const cur = getProgress();
  const set = new Set(cur.completedLessons);
  if (completed) set.add(lessonId);
  else set.delete(lessonId);
  const next: PhotoProgressState = { ...cur, completedLessons: Array.from(set) };
  safeWrite(PROGRESS_KEY, next);
  return next;
}

export function togglePracticeDone(lessonId: string): boolean {
  const cur = getProgress();
  const set = new Set(cur.practiceDone);
  let active = false;
  if (set.has(lessonId)) {
    set.delete(lessonId);
    active = false;
  } else {
    set.add(lessonId);
    active = true;
  }
  safeWrite(PROGRESS_KEY, { ...cur, practiceDone: Array.from(set) });
  return active;
}

export function getMistakes(): MistakeRecord[] {
  const data = safeRead<MistakeRecord[]>(MISTAKES_KEY, []);
  return Array.isArray(data) ? data : [];
}

export function upsertMistake(lessonId: string, questionIndex: number, selectedIndex: number): MistakeRecord[] {
  const list = getMistakes().filter(
    (m) => !(m.lessonId === lessonId && m.questionIndex === questionIndex)
  );
  list.push({
    lessonId,
    questionIndex,
    selectedIndex,
    updatedAt: new Date().toISOString(),
  });
  safeWrite(MISTAKES_KEY, list);
  return list;
}

export function removeMistake(lessonId: string, questionIndex: number): MistakeRecord[] {
  const list = getMistakes().filter(
    (m) => !(m.lessonId === lessonId && m.questionIndex === questionIndex)
  );
  safeWrite(MISTAKES_KEY, list);
  return list;
}

export function getBookmarks(): BookmarksState {
  const data = safeRead<Partial<BookmarksState>>(BOOKMARKS_KEY, {});
  return {
    awards: Array.isArray(data.awards) ? data.awards : [],
    contests: Array.isArray(data.contests) ? data.contests : [],
    weekly: Array.isArray(data.weekly) ? data.weekly : [],
    columns: Array.isArray(data.columns) ? data.columns : [],
  };
}

export function toggleBookmark(bucket: keyof BookmarksState, id: string): boolean {
  const cur = getBookmarks();
  const set = new Set(cur[bucket]);
  let active = false;
  if (set.has(id)) {
    set.delete(id);
    active = false;
  } else {
    set.add(id);
    active = true;
  }
  safeWrite(BOOKMARKS_KEY, { ...cur, [bucket]: Array.from(set) });
  return active;
}

export function getChecklistForLesson(lessonId: string): number[] {
  const all = safeRead<ChecklistState>(CHECKLIST_KEY, {});
  return Array.isArray(all[lessonId]) ? all[lessonId] : [];
}

export function setChecklistForLesson(lessonId: string, indices: number[]): void {
  const all = safeRead<ChecklistState>(CHECKLIST_KEY, {});
  all[lessonId] = indices;
  safeWrite(CHECKLIST_KEY, all);
}
