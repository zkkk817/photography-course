import{S as g,b as x,e as h}from"./storage.7lk3FBFK.js";import{w as _}from"./url.C0tFZinR.js";import{w as v,g as C,d as E,a as w}from"./contest-date.ClmjK-CQ.js";function l(a){return a.replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;")}function y(){const a=window.__HOME_CONTESTS__||[],o=document.getElementById("home-upcoming-contests"),d=document.getElementById("home-contests-total"),s=document.getElementById("home-contests-footer-count");if(!o)return;const m=C(),n=a.map(t=>({...t,days:E(t.deadline,m)})).filter(t=>t.days>=0).sort((t,i)=>t.days-i.days);if(d&&(d.textContent=`全部赛事 (${n.length}) →`),s&&(s.textContent=String(n.length)),n.length===0){o.innerHTML=`
          <div class="py-8 text-center text-xs text-[var(--text-muted)]">
            当前暂无进行中赛事，请运行 <code>py -3 scripts/fetch_contests.py</code>。
          </div>`;return}o.innerHTML=n.slice(0,6).map(t=>{const i=w(t.days,!0),u=t.fee_type==="free"?"免费":t.entry_fee==="未获取"?"费用未获取":t.entry_fee,c=t.title_zh||t.name;return`
            <a
              href="${l(t.official_url)}"
              target="_blank"
              rel="noopener noreferrer"
              class="flex items-center justify-between gap-3 py-3 no-underline group transition-colors"
            >
              <div class="min-w-0">
                <div class="text-[14px] font-semibold leading-snug break-words text-[var(--text-primary)] group-hover:text-[var(--accent-primary)] transition-colors">${l(c)}</div>
                <div class="mt-0.5 flex items-center gap-2 text-[11.5px] text-[var(--text-muted)]">
                  <span>${l(t.region)}</span>
                  <span>·</span>
                  <span class="font-mono-tabular">${l(t.deadline)}</span>
                  <span>·</span>
                  <span>${l(u)}</span>
                </div>
              </div>
              <span class="shrink-0 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold font-mono-tabular ${i.badgeClass}">
                ${l(i.text)}
              </span>
            </a>`}).join("")}function p(){const a=window.__HOME_MVP_ORDER__||[],o=window.__HOME_MVP_META__||{},{completedLessons:d,lastVisitedLesson:s}=x(),m=h(),n=new Set(d.filter(e=>a.includes(e))),t=document.getElementById("home-progress-count"),i=document.getElementById("home-mistake-count"),u=document.getElementById("home-mistakes-btn-count"),c=document.getElementById("home-continue-btn");t&&(t.textContent=String(n.size)),i&&(i.textContent=String(m.length)),u&&(u.textContent=String(m.length));const r=(s&&o[s]&&!n.has(s)?s:a.find(e=>!n.has(e)))||a[0];c&&r&&o[r]&&(c.href=_(`/courses/${r}`),c.textContent=n.size===0&&!s?`从 ${r} ${o[r].title}开始 →`:n.size===a.length?`复习课程：${r} ${o[r].title} →`:`继续学习：${r} ${o[r].title} →`),document.querySelectorAll("[data-lesson-status]").forEach(e=>{const f=e.dataset.lessonStatus||"";n.has(f)?(e.textContent="已完成",e.style.color="var(--status-success)",e.style.borderColor="var(--status-success)",e.style.backgroundColor="rgba(69,179,124,0.12)"):s===f?(e.textContent="学习中",e.style.color="var(--accent-primary)",e.style.borderColor="var(--accent-primary)",e.style.backgroundColor="var(--accent-soft)"):(e.textContent="待学",e.style.color="",e.style.borderColor="",e.style.backgroundColor="")})}y();p();v(()=>{y()});window.addEventListener(g,p);window.addEventListener("storage",p);
