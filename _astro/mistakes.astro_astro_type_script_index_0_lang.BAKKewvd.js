import{S as h,e as q,r as E}from"./storage.7lk3FBFK.js";import{w as I}from"./url.C0tFZinR.js";const p=window.__QUIZ_BANK__||{},i=document.getElementById("mistakes-list"),y=document.getElementById("mistake-stage-filters");let v="ALL";const g=["A","B","C","D"];function a(t){return t.replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;")}function x(){if(!i)return;const t=q(),n=t.filter(e=>{const r=p[e.lessonId];return!r||!r.quiz[e.questionIndex]?!1:v==="ALL"||r.stage===v});if(t.length===0){i.innerHTML=`
          <div class="rounded-[var(--radius-md)] border border-dashed border-[var(--border-strong)] bg-[var(--bg-surface)] p-10 text-center space-y-3">
            <div class="text-base font-semibold text-[var(--text-primary)]">暂无错题记录，去挑战下一课自测吧</div>
            <p class="m-0 text-xs text-[var(--text-muted)]">在任意课程第 8 块提交自测后，答错的题目会自动收集到这里。</p>
            <a href="${I("/courses/0-1")}" class="inline-block rounded-[var(--radius-sm)] bg-[var(--accent-primary)] px-4 py-2 text-xs font-semibold text-[var(--text-inverse)] no-underline">
              前往系统课程 →
            </a>
          </div>`;return}if(n.length===0){i.innerHTML=`
          <div class="rounded-[var(--radius-md)] border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-8 text-center space-y-3">
            <div class="text-sm font-medium text-[var(--text-primary)]">当前筛选阶段暂无错题</div>
            <button type="button" id="reset-mistake-filter" class="rounded-[var(--radius-sm)] bg-[var(--accent-primary)] px-3.5 py-1.5 text-xs font-semibold text-[var(--text-inverse)] cursor-pointer">
              查看全部阶段 (${t.length})
            </button>
          </div>`,document.getElementById("reset-mistake-filter")?.addEventListener("click",()=>{k("ALL")});return}i.innerHTML=n.map(e=>{const r=p[e.lessonId],l=r.quiz[e.questionIndex];return`
            <div class="rounded-[var(--radius-md)] border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5 space-y-3.5" data-mistake-card="${e.lessonId}::${e.questionIndex}">
              <div class="flex flex-wrap items-center justify-between gap-2">
                <div class="flex items-center gap-2 text-xs">
                  <span class="rounded bg-[var(--accent-soft)] px-2 py-0.5 font-mono-tabular font-semibold text-[var(--accent-primary)]">${a(r.id)}</span>
                  <span class="font-medium text-[var(--text-secondary)]">${a(r.title)}</span>
                  <span class="text-[var(--text-muted)]">· 第 ${e.questionIndex+1} 题</span>
                </div>
                <span class="text-[11px] text-[var(--status-danger)]">上次误选：${g[e.selectedIndex]??"?"}</span>
              </div>

              <div class="text-[14.5px] font-semibold text-[var(--text-primary)]">${a(l.question)}</div>

              <div class="space-y-2">
                ${l.options.map((c,s)=>`
                  <button
                    type="button"
                    data-retry-opt="${s}"
                    class="flex w-full items-start gap-2.5 rounded-[var(--radius-sm)] border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-3.5 py-2.5 text-left text-[13.5px] text-[var(--text-secondary)] hover:border-[var(--border-strong)] hover:text-[var(--text-primary)] cursor-pointer transition-colors"
                  >
                    <span class="font-mono-tabular font-semibold text-[var(--text-muted)]">${g[s]}.</span>
                    <span>${a(c)}</span>
                  </button>`).join("")}
              </div>

              <div class="hidden rounded-[var(--radius-sm)] border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-3.5 py-2.5 text-[13px] text-[var(--text-secondary)]" data-mistake-feedback></div>
            </div>`}).join(""),i.querySelectorAll("[data-mistake-card]").forEach(e=>{const[r,l]=(e.dataset.mistakeCard||"").split("::"),c=Number(l),s=p[r]?.quiz[c];if(!s)return;const o=e.querySelector("[data-mistake-feedback]"),b=Array.from(e.querySelectorAll("[data-retry-opt]"));b.forEach(m=>{m.addEventListener("click",()=>{const f=Number(m.dataset.retryOpt),u=f===s.answerIndex;b.forEach(d=>{const L=Number(d.dataset.retryOpt);d.style.borderColor="",d.style.backgroundColor="",L===f&&(d.style.borderColor=u?"#45B37C":"#E05A5A",d.style.backgroundColor=u?"rgba(69,179,124,0.14)":"rgba(224,90,90,0.14)")}),o&&(o.classList.remove("hidden"),u?(o.innerHTML=`
                  <div class="flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <span class="font-semibold text-[var(--status-success)]">回答正确！</span>
                      <span class="ml-1">${a(s.explanation)}</span>
                    </div>
                    <button type="button" data-mastered-btn class="shrink-0 rounded-[var(--radius-sm)] bg-[var(--status-success)] px-3 py-1.5 text-xs font-semibold text-[var(--text-inverse)] cursor-pointer">
                      已掌握，移出错题本
                    </button>
                  </div>`,o.querySelector("[data-mastered-btn]")?.addEventListener("click",()=>{E(r,c)})):o.innerHTML=`<span class="font-semibold text-[var(--status-danger)]">还不对，再想想：</span> ${a(s.explanation)}`)})})})}function k(t){v=t,y?.querySelectorAll("[data-stage-filter]").forEach(n=>{const e=n.dataset.stageFilter===t;n.className=e?"rounded-full border border-[rgba(224,164,67,0.45)] bg-[var(--accent-soft)] px-3 py-1 text-xs font-medium text-[var(--accent-primary)] cursor-pointer":"rounded-full border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-3 py-1 text-xs text-[var(--text-secondary)] hover:text-[var(--text-primary)] cursor-pointer"}),x()}y?.querySelectorAll("[data-stage-filter]").forEach(t=>{t.addEventListener("click",()=>k(t.dataset.stageFilter||"ALL"))});x();window.addEventListener(h,x);
