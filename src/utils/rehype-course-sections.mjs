/**
 * Custom rehype plugin for course MDX files:
 * 1. Splits top-level content at <h2> boundaries into <section class="course-section" id="sec-N" data-section="N">.
 * 2. Strips duplicate raw cover image + caption in sec-1 (rendered interactively from frontmatter.cover).
 * 3. Strips sec-2 (rendered as 3-column KeyTakeaways cards) and sec-8 (rendered interactively as Checklist + QuizCard without spoiling answers).
 * 4. Enhances <figure> containing <svg> with class="lighting-diagram-figure" and data-lighting-diagram="true".
 * 5. Adds class="glossary-inline-link" to internal /glossary/... links.
 */

function getText(node) {
  if (!node) return '';
  if (node.type === 'text') return node.value || '';
  if (Array.isArray(node.children)) {
    return node.children.map(getText).join('');
  }
  return '';
}

function hasTag(node, tagName) {
  if (!node || node.type !== 'element') return false;
  if (node.tagName === tagName) return true;
  return Array.isArray(node.children) && node.children.some((c) => hasTag(c, tagName));
}

function isWhitespaceText(node) {
  return node && node.type === 'text' && !node.value.trim();
}

function isHr(node) {
  return node && node.type === 'element' && node.tagName === 'hr';
}

function enhanceNodes(nodes) {
  for (const node of nodes) {
    if (!node || node.type !== 'element') continue;

    if (node.tagName === 'figure' && hasTag(node, 'svg')) {
      node.properties = node.properties || {};
      const existingClass = node.properties.className || [];
      const classes = Array.isArray(existingClass) ? existingClass : String(existingClass).split(/\s+/).filter(Boolean);
      if (!classes.includes('lighting-diagram-figure')) {
        classes.push('lighting-diagram-figure');
      }
      node.properties.className = classes;
      node.properties['data-lighting-diagram'] = 'true';
    }

    if (node.tagName === 'a' && typeof node.properties?.href === 'string' && node.properties.href.startsWith('/glossary/')) {
      node.properties = node.properties || {};
      const existingClass = node.properties.className || [];
      const classes = Array.isArray(existingClass) ? existingClass : String(existingClass).split(/\s+/).filter(Boolean);
      if (!classes.includes('glossary-inline-link')) {
        classes.push('glossary-inline-link');
      }
      node.properties.className = classes;
    }

    if (Array.isArray(node.children)) {
      enhanceNodes(node.children);
    }
  }
}

function cleanSectionOne(children) {
  // Remove leading h2, standalone cover image <p><img/></p>, and immediate italic caption <p><em>样片来源...</em></p>
  const out = [];
  let removedCoverImg = false;
  let removedCaption = false;

  for (let i = 0; i < children.length; i++) {
    const node = children[i];
    if (isWhitespaceText(node) || isHr(node)) continue;

    if (node.type === 'element' && node.tagName === 'h2') {
      continue; // Section heading is rendered by the Astro layout template
    }

    if (!removedCoverImg && node.type === 'element' && node.tagName === 'p' && hasTag(node, 'img')) {
      removedCoverImg = true;
      continue;
    }

    if (removedCoverImg && !removedCaption && node.type === 'element' && node.tagName === 'p') {
      const txt = getText(node).trim();
      if (txt.startsWith('样片来源') || txt.includes('Unsplash')) {
        removedCaption = true;
        continue;
      }
    }

    out.push(node);
  }
  return out;
}

function stripLeadingHeadingAndTrailingHr(children) {
  const out = [];
  for (const node of children) {
    if (isWhitespaceText(node) || isHr(node)) continue;
    if (node.type === 'element' && node.tagName === 'h2') continue;
    out.push(node);
  }
  return out;
}

export default function rehypeCourseSections() {
  return (tree, file) => {
    const filePath = (file?.history?.[0] || file?.path || '').replace(/\\/g, '/');
    const isCourse = filePath.includes('/content/courses/');

    enhanceNodes(tree.children || []);

    if (!isCourse) {
      return;
    }

    const sections = [];
    let current = null;

    for (const node of tree.children || []) {
      if (node.type === 'element' && node.tagName === 'h2') {
        if (current) sections.push(current);
        const text = getText(node).trim();
        const match = text.match(/^(\d+)\./);
        const secNum = match ? Number(match[1]) : sections.length + 1;
        current = {
          secNum,
          title: text.replace(/^\d+\.\s*/, ''),
          nodes: [node],
        };
      } else if (current) {
        current.nodes.push(node);
      } else if (!isWhitespaceText(node) && !isHr(node)) {
        // Keep any pre-h2 content (rare)
        sections.push({ secNum: 0, title: '', nodes: [node] });
      }
    }
    if (current) sections.push(current);

    const newChildren = [];
    for (const sec of sections) {
      // sec-2 (Key Takeaways) and sec-8 (Checklist + Quiz) are rendered interactively from frontmatter
      if (sec.secNum === 2 || sec.secNum === 8) {
        continue;
      }

      let bodyNodes =
        sec.secNum === 1
          ? cleanSectionOne(sec.nodes)
          : stripLeadingHeadingAndTrailingHr(sec.nodes);

      if (bodyNodes.length === 0) continue;

      newChildren.push({
        type: 'element',
        tagName: 'div',
        properties: {
          className: ['course-prose-fragment'],
          'data-section': String(sec.secNum),
        },
        children: bodyNodes,
      });
    }

    tree.children = newChildren;
  };
}
