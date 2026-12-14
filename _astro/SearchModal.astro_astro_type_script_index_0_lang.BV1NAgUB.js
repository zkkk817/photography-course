import{w as h}from"./url.C0tFZinR.js";(()=>{const t=document.getElementById("search-modal"),n=document.getElementById("search-input"),g=document.getElementById("search-close-btn"),s=document.getElementById("search-results"),l=document.getElementById("search-channel-tabs");if(!t||!n||!s||!l)return;let d=null,u="全部",m,c=null;const p=async()=>{if(d)return d;try{const r=await import(h("/pagefind/pagefind.js"));return typeof r.init=="function"&&await r.init(),d=r,d}catch{return null}},o=e=>e.replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;"),L=e=>o(e).replace(/"/g,"&quot;"),x=async()=>{const e=n.value.trim();if(!e){s.innerHTML=`
          <div class="py-10 text-center text-xs text-[var(--text-muted)]">
            输入关键词开始检索（如：曝光三角、直方图、人像、荷赛）
          </div>`;return}s.innerHTML='<div class="py-8 text-center text-xs text-[var(--text-muted)]">正在检索索引...</div>';const r=await p();if(!r){s.innerHTML=`
          <div class="rounded-[var(--radius-md)] border border-dashed border-[var(--border-strong)] bg-[var(--bg-elevated)] p-6 text-center">
            <div class="text-sm font-medium text-[var(--text-primary)]">Pagefind 搜索索引尚未生成</div>
            <p class="mt-1 mb-0 text-xs text-[var(--text-muted)]">当前可能处于开发预览模式，请先运行 <code>npm run build</code> 生成静态搜索索引后使用。</p>
          </div>`;return}const v=u!=="全部"?{filters:{频道:[u]}}:void 0,y=(await r.search(e,v)).results.slice(0,12);if(y.length===0){s.innerHTML=`
          <div class="rounded-[var(--radius-md)] border border-[var(--border-subtle)] bg-[var(--bg-elevated)] p-6 text-center space-y-3">
            <div class="text-sm font-medium text-[var(--text-primary)]">未找到与「${o(e)}」相关的结果</div>
            <p class="m-0 text-xs text-[var(--text-muted)]">尝试更换更简短的关键词，或切回「全部」频道。</p>
            <button type="button" id="search-clear-btn" class="rounded-[var(--radius-sm)] bg-[var(--accent-primary)] px-3.5 py-1.5 text-xs font-semibold text-[var(--text-inverse)] cursor-pointer">
              清空搜索与筛选
            </button>
          </div>`,document.getElementById("search-clear-btn")?.addEventListener("click",()=>{n.value="",f("全部"),n.focus()});return}const E=await Promise.all(y.map(a=>a.data()));s.innerHTML=E.map(a=>{const w=a.filters?.频道?.[0]||"站内内容",k=a.meta?.title||a.url;return`
            <a
              href="${L(h(a.url))}"
              class="block rounded-[var(--radius-sm)] border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-4 py-3 hover:border-[var(--accent-primary)] transition-colors"
            >
              <div class="flex items-center justify-between gap-2">
                <span class="text-[14px] font-semibold text-[var(--text-primary)]">${o(k)}</span>
                <span class="shrink-0 rounded-full bg-[var(--accent-soft)] px-2 py-0.5 text-[11px] text-[var(--accent-primary)]">${o(w)}</span>
              </div>
              <div class="mt-1 text-xs leading-relaxed text-[var(--text-secondary)] [&_mark]:bg-[var(--accent-soft)] [&_mark]:text-[var(--accent-primary)] [&_mark]:px-0.5 [&_mark]:rounded">
                ${a.excerpt||""}
              </div>
            </a>`}).join("")},f=e=>{u=e,l.querySelectorAll("[data-search-channel]").forEach(r=>{const v=r.dataset.searchChannel===e;r.className=`rounded-full px-3 py-1 text-xs font-medium cursor-pointer transition-colors ${v?"bg-[var(--accent-soft)] text-[var(--accent-primary)] border border-[var(--accent-primary)]":"bg-[var(--bg-elevated)] text-[var(--text-secondary)] border border-transparent hover:text-[var(--text-primary)]"}`}),x()},b=()=>{c=document.activeElement,t.classList.remove("hidden"),t.classList.add("flex"),document.body.style.overflow="hidden",p(),setTimeout(()=>n.focus(),10)},i=()=>{t.classList.add("hidden"),t.classList.remove("flex"),document.body.style.overflow="",c&&typeof c.focus=="function"&&c.focus(),c=null};l.querySelectorAll("[data-search-channel]").forEach(e=>{e.addEventListener("click",()=>{f(e.dataset.searchChannel||"全部")})}),n.addEventListener("input",()=>{window.clearTimeout(m),m=window.setTimeout(()=>{x()},160)}),g?.addEventListener("click",i),t.addEventListener("click",e=>{e.target===t&&i()}),document.querySelectorAll("[data-open-search]").forEach(e=>{e.addEventListener("click",b)}),window.addEventListener("keydown",e=>{(e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==="k"?(e.preventDefault(),t.classList.contains("hidden")?b():i()):e.key==="Escape"&&!t.classList.contains("hidden")&&(e.preventDefault(),i())})})();
