/**
 * Custom rehype plugin for course MDX files:
 * 1. Splits top-level content at <h2> boundaries into <div class="course-prose-fragment" data-section="N">.
 * 2. Strips duplicate raw cover image + caption in sec-1, sec-2, and sec-8 (rendered interactively from frontmatter).
 * 3. Handles BOTH HAST `element` and MDX `mdxJsxFlowElement`/`mdxJsxTextElement` nodes:
 *    - Normalizes camelCase SVG presentation attributes (textAnchor -> text-anchor, fontSize -> font-size, etc.)
 *      so Astro's HTML output renders SVG text alignment, stroke widths, and dashes accurately.
 *    - Enhances <figure> containing <svg> with class="lighting-diagram-figure" and data-lighting-diagram="true".
 * 4. Adds class="glossary-inline-link" to internal /glossary/... links.
 */

const SVG_ATTR_MAP = {
  fontSize: 'font-size',
  fontWeight: 'font-weight',
  fontFamily: 'font-family',
  fontStyle: 'font-style',
  textAnchor: 'text-anchor',
  dominantBaseline: 'dominant-baseline',
  alignmentBaseline: 'alignment-baseline',
  letterSpacing: 'letter-spacing',
  wordSpacing: 'word-spacing',
  strokeWidth: 'stroke-width',
  strokeDasharray: 'stroke-dasharray',
  strokeDashoffset: 'stroke-dashoffset',
  strokeLinecap: 'stroke-linecap',
  strokeLinejoin: 'stroke-linejoin',
  strokeMiterlimit: 'stroke-miterlimit',
  strokeOpacity: 'stroke-opacity',
  fillOpacity: 'fill-opacity',
  fillRule: 'fill-rule',
  clipRule: 'clip-rule',
  clipPath: 'clip-path',
  stopColor: 'stop-color',
  stopOpacity: 'stop-opacity',
  markerEnd: 'marker-end',
  markerStart: 'marker-start',
  markerMid: 'marker-mid',
  colorInterpolationFilters: 'color-interpolation-filters',
};

const SVG_TAGS = new Set([
  'svg',
  'g',
  'defs',
  'rect',
  'circle',
  'ellipse',
  'line',
  'polyline',
  'polygon',
  'path',
  'text',
  'tspan',
  'marker',
  'linearGradient',
  'radialGradient',
  'stop',
  'clipPath',
  'pattern',
]);

function isMdxJsx(node) {
  return node && (node.type === 'mdxJsxFlowElement' || node.type === 'mdxJsxTextElement');
}

function getTagName(node) {
  if (!node) return '';
  if (node.type === 'element') return node.tagName || '';
  if (isMdxJsx(node)) return node.name || '';
  return '';
}

function getText(node) {
  if (!node) return '';
  if (node.type === 'text') return node.value || '';
  if (Array.isArray(node.children)) {
    return node.children.map(getText).join('');
  }
  return '';
}

function hasTag(node, tagName) {
  if (!node) return false;
  if (getTagName(node) === tagName) return true;
  return Array.isArray(node.children) && node.children.some((c) => hasTag(c, tagName));
}

function isWhitespaceText(node) {
  return node && node.type === 'text' && !node.value.trim();
}

function isHr(node) {
  return getTagName(node) === 'hr';
}

function addClassToNode(node, cls) {
  if (node.type === 'element') {
    node.properties = node.properties || {};
    const existing = node.properties.className || [];
    const classes = Array.isArray(existing)
      ? existing
      : String(existing).split(/\s+/).filter(Boolean);
    if (!classes.includes(cls)) classes.push(cls);
    node.properties.className = classes;
    return;
  }
  if (isMdxJsx(node)) {
    node.attributes = Array.isArray(node.attributes) ? node.attributes : [];
    const clsAttr = node.attributes.find(
      (a) => a.type === 'mdxJsxAttribute' && (a.name === 'class' || a.name === 'className')
    );
    if (clsAttr) {
      clsAttr.name = 'class';
      const cur = typeof clsAttr.value === 'string' ? clsAttr.value : '';
      const parts = cur.split(/\s+/).filter(Boolean);
      if (!parts.includes(cls)) parts.push(cls);
      clsAttr.value = parts.join(' ');
    } else {
      node.attributes.push({ type: 'mdxJsxAttribute', name: 'class', value: cls });
    }
  }
}

function setDataAttrOnNode(node, name, value) {
  if (node.type === 'element') {
    node.properties = node.properties || {};
    node.properties[name] = value;
    return;
  }
  if (isMdxJsx(node)) {
    node.attributes = Array.isArray(node.attributes) ? node.attributes : [];
    const existing = node.attributes.find((a) => a.type === 'mdxJsxAttribute' && a.name === name);
    if (existing) {
      existing.value = value;
    } else {
      node.attributes.push({ type: 'mdxJsxAttribute', name, value });
    }
  }
}

function normalizeSvgAttrs(node) {
  if (node.type === 'element' && node.properties) {
    for (const [camel, kebab] of Object.entries(SVG_ATTR_MAP)) {
      if (Object.prototype.hasOwnProperty.call(node.properties, camel)) {
        if (!Object.prototype.hasOwnProperty.call(node.properties, kebab)) {
          node.properties[kebab] = node.properties[camel];
        }
        delete node.properties[camel];
      }
    }
  }
  if (isMdxJsx(node) && Array.isArray(node.attributes)) {
    for (const attr of node.attributes) {
      if (attr.type === 'mdxJsxAttribute' && SVG_ATTR_MAP[attr.name]) {
        attr.name = SVG_ATTR_MAP[attr.name];
      }
    }
  }
}

const EXTERNAL_SCHEME_RE = /^[a-zA-Z][a-zA-Z\d+\-.]*:/;

function normalizeBase(raw) {
  const trimmed = (raw || '').trim();
  if (!trimmed || trimmed === '/') return '/';
  const withLead = trimmed.startsWith('/') ? trimmed : `/${trimmed}`;
  return withLead.endsWith('/') ? withLead : `${withLead}/`;
}

function prefixWithBase(rawUrl, base) {
  if (!rawUrl || typeof rawUrl !== 'string') return rawUrl;
  const path = rawUrl.trim();
  if (!path) return rawUrl;
  if (
    path.startsWith('#') ||
    path.startsWith('?') ||
    path.startsWith('//') ||
    EXTERNAL_SCHEME_RE.test(path)
  ) {
    return rawUrl;
  }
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
  if (path === '/') return base;
  const clean = path.startsWith('/') ? path.slice(1) : path;
  return `${base}${clean}`;
}

function enhanceNodes(nodes, base) {
  for (const node of nodes) {
    if (!node) continue;
    const tag = getTagName(node);

    if (tag === 'figure' && hasTag(node, 'svg')) {
      addClassToNode(node, 'lighting-diagram-figure');
      setDataAttrOnNode(node, 'data-lighting-diagram', 'true');
    }

    if (SVG_TAGS.has(tag)) {
      normalizeSvgAttrs(node);
    }

    if (tag === 'a') {
      if (node.type === 'element' && typeof node.properties?.href === 'string') {
        const origHref = node.properties.href;
        if (origHref.startsWith('/glossary/')) {
          addClassToNode(node, 'glossary-inline-link');
        }
        if (origHref.startsWith('/') && !origHref.startsWith('//')) {
          node.properties.href = prefixWithBase(origHref, base);
        }
      } else if (isMdxJsx(node) && Array.isArray(node.attributes)) {
        const hrefAttr = node.attributes.find(
          (a) => a.type === 'mdxJsxAttribute' && a.name === 'href' && typeof a.value === 'string'
        );
        if (hrefAttr) {
          const origHref = hrefAttr.value;
          if (origHref.startsWith('/glossary/')) {
            addClassToNode(node, 'glossary-inline-link');
          }
          if (origHref.startsWith('/') && !origHref.startsWith('//')) {
            hrefAttr.value = prefixWithBase(origHref, base);
          }
        }
      }
    }

    if (tag === 'img') {
      if (node.type === 'element' && typeof node.properties?.src === 'string') {
        const origSrc = node.properties.src;
        if (origSrc.startsWith('/') && !origSrc.startsWith('//')) {
          node.properties.src = prefixWithBase(origSrc, base);
        }
      } else if (isMdxJsx(node) && Array.isArray(node.attributes)) {
        const srcAttr = node.attributes.find(
          (a) => a.type === 'mdxJsxAttribute' && a.name === 'src' && typeof a.value === 'string'
        );
        if (srcAttr && srcAttr.value.startsWith('/') && !srcAttr.value.startsWith('//')) {
          srcAttr.value = prefixWithBase(srcAttr.value, base);
        }
      }
    }

    if (Array.isArray(node.children)) {
      enhanceNodes(node.children, base);
    }
  }
}

function cleanSectionOne(children) {
  const out = [];
  let removedCoverImg = false;
  let removedCaption = false;

  for (let i = 0; i < children.length; i++) {
    const node = children[i];
    if (isWhitespaceText(node) || isHr(node)) continue;
    if (getTagName(node) === 'h2') continue;

    if (!removedCoverImg && getTagName(node) === 'p' && hasTag(node, 'img')) {
      removedCoverImg = true;
      continue;
    }

    if (removedCoverImg && !removedCaption && getTagName(node) === 'p') {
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
    if (getTagName(node) === 'h2') continue;
    out.push(node);
  }
  return out;
}

export default function rehypeCourseSections(options = {}) {
  const base = normalizeBase(options.base || process.env.BASE_PATH || '/');
  return (tree, file) => {
    const filePath = (file?.history?.[0] || file?.path || '').replace(/\\/g, '/');
    const isCourse = filePath.includes('/content/courses/');

    enhanceNodes(tree.children || [], base);

    if (!isCourse) {
      return;
    }

    const sections = [];
    let current = null;

    for (const node of tree.children || []) {
      if (getTagName(node) === 'h2') {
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
        sections.push({ secNum: 0, title: '', nodes: [node] });
      }
    }
    if (current) sections.push(current);

    const newChildren = [];
    for (const sec of sections) {
      if (sec.secNum === 2 || sec.secNum === 8) {
        continue;
      }

      const bodyNodes =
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
