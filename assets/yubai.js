// 蘇菲餘白｜全站動態：頁首變色、首頁輪播、捲動淡入、視差、短片點播、文章閱讀進度。
// 系統開「減少動態」時只保留功能、不跑動畫。
(() => {
  const root = document.documentElement;
  const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  root.classList.add("y-js");
  root.classList.toggle("still", still);

  // 頁首：離開首屏後變實底
  const header = document.querySelector(".site-header");
  if (header) {
    const onScroll = () => header.classList.toggle("scrolled", window.scrollY > 40 || header.classList.contains("menu-open"));
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    // 手機版「選單」：展開時頁首改實底，點選單外、按 Esc 都會收起
    const btn = header.querySelector(".y-menu-btn");
    if (btn) {
      const setOpen = (open) => {
        header.classList.toggle("menu-open", open);
        btn.setAttribute("aria-expanded", String(open));
        btn.textContent = open ? "關閉" : "選單";
        onScroll();
      };
      btn.addEventListener("click", () => setOpen(!header.classList.contains("menu-open")));
      document.addEventListener("click", (e) => { if (!header.contains(e.target)) setOpen(false); });
      document.addEventListener("keydown", (e) => { if (e.key === "Escape") setOpen(false); });
    }
  }

  // 首頁 Hero 輪播
  const slides = [...document.querySelectorAll(".hero-media .slide")];
  if (!still && slides.length > 1) {
    let i = 0;
    setInterval(() => {
      slides[i].classList.remove("on");
      i = (i + 1) % slides.length;
      slides[i].classList.add("on");
    }, 6500);
  }

  // 內頁也加淡入（首頁的 .reveal 已寫在 HTML）
  document.querySelectorAll(".letter-item, .topic-card, .faq-list article, .service-list article, .letter-cta, .page-portrait")
    .forEach((el, i) => { el.classList.add("reveal"); el.style.setProperty("--d", `${(i % 3) * 80}ms`); });

  const items = document.querySelectorAll(".reveal");
  if (still || !("IntersectionObserver" in window)) {
    items.forEach((el) => el.classList.add("in"));
  } else {
    const vh = window.innerHeight || 900;
    const io = new IntersectionObserver((entries) => {
      entries.forEach((e) => {
        if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); }
      });
    }, { rootMargin: "120px 0px 120px 0px", threshold: 0.01 });
    items.forEach((el) => {
      const r = el.getBoundingClientRect();
      if (r.top < vh + 120) el.classList.add("in");
      else io.observe(el);
    });
    setTimeout(() => items.forEach((el) => el.classList.add("in")), 1600);
  }

  // 文章裡的循環動畫：快捲到才載封面圖和影片，不跟主圖搶網路
  const clips = document.querySelectorAll("video[data-lazy]");
  const playClip = (v) => {
    if (v.dataset.poster) { v.poster = v.dataset.poster; v.removeAttribute("data-poster"); }
    v.preload = "auto";
    v.autoplay = true;
    const p = v.play();
    if (p) p.catch(() => { v.controls = true; });
  };
  if (!("IntersectionObserver" in window)) {
    clips.forEach(playClip);
  } else if (clips.length) {
    const near = new IntersectionObserver((entries) => {
      entries.forEach((e) => { if (e.isIntersecting) { near.unobserve(e.target); playClip(e.target); } });
    }, { rootMargin: "600px 0px" });
    // 等整頁（主圖）載完才開始看，開頁那一刻不搶
    if (document.readyState === "complete") clips.forEach((v) => near.observe(v));
    else window.addEventListener("load", () => clips.forEach((v) => near.observe(v)));
  }

  // 視差
  const para = [...document.querySelectorAll("[data-parallax]")];
  // 文章閱讀進度
  const body = document.querySelector(".letter-body");
  let bar = null;
  if (body) {
    bar = document.createElement("div");
    bar.className = "y-progress";
    document.body.appendChild(bar);
  }
  if ((!still && para.length) || bar) {
    let ticking = false;
    const update = () => {
      const vh = window.innerHeight;
      if (!still) {
        para.forEach((el) => {
          const r = el.parentElement.getBoundingClientRect();
          if (r.bottom < 0 || r.top > vh) return;
          const shift = ((r.top + r.height / 2) - vh / 2) * -0.08;
          el.style.transform = `translate3d(0, ${shift.toFixed(1)}px, 0) scale(1.12)`;
        });
      }
      if (bar) {
        const r = body.getBoundingClientRect();
        const total = r.height - vh * 0.6;
        const p = Math.min(1, Math.max(0, (-r.top + vh * 0.3) / (total > 0 ? total : 1)));
        bar.style.transform = `scaleX(${p.toFixed(3)})`;
      }
      ticking = false;
    };
    update();
    window.addEventListener("scroll", () => { if (!ticking) { ticking = true; requestAnimationFrame(update); } }, { passive: true });
    window.addEventListener("resize", update, { passive: true });
  }

  // 短片：點了才載入播放，同時只播一支
  document.querySelectorAll(".video").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (btn.querySelector("video")) return;
      document.querySelectorAll(".video video").forEach((v) => v.pause());
      const v = document.createElement("video");
      v.src = btn.dataset.src;
      v.controls = true;
      v.playsInline = true;
      v.autoplay = true;
      btn.classList.add("playing");
      btn.appendChild(v);
      v.addEventListener("play", () => {
        document.querySelectorAll(".video video").forEach((o) => { if (o !== v) o.pause(); });
      });
    });
  });

  // YouTube 短影片：頁面上只有縮圖，點了才換成 youtube-nocookie 播放器（不拖慢首屏）；沒有 JS 時就是連到 YouTube 的連結
  document.querySelectorAll("a.y-yt[data-yt]").forEach((a) => {
    const id = a.dataset.yt;
    if (!/^[\w-]{11}$/.test(id)) return;
    a.addEventListener("click", (e) => {
      if (e.metaKey || e.ctrlKey || e.shiftKey) return;
      e.preventDefault();
      const box = document.createElement("div");
      box.className = "y-yt";
      const f = document.createElement("iframe");
      f.src = `https://www.youtube-nocookie.com/embed/${id}?autoplay=1&playsinline=1&rel=0`;
      f.title = a.getAttribute("aria-label") || "YouTube 影片";
      f.allow = "accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share";
      f.allowFullscreen = true;
      box.appendChild(f);
      a.replaceWith(box);
    });
  });

  // 文章列表：搜尋＋主題篩選＋大圖/小圖（記住讀者上次選的版面）
  const toolbar = document.querySelector(".y-toolbar");
  const list = document.querySelector(".letter-list.y-cards");
  if (toolbar && list) {
    const cards = [...list.querySelectorAll(".y-card")];
    const hay = cards.map((c) => c.textContent.toLowerCase());
    const hayChip = hay.map((h) => h.replaceAll("超音波", ""));  // 腹部超音波是檢查，不算「電波・音波」
    const input = toolbar.querySelector("input");
    const chips = [...toolbar.querySelectorAll(".y-chips button")];
    const views = [...toolbar.querySelectorAll(".y-view button")];
    const count = toolbar.querySelector(".y-count");
    let chip = "";
    const apply = () => {
      const q = input.value.trim().toLowerCase();
      const keys = chip ? chip.toLowerCase().split("|") : [];
      let shown = 0;
      cards.forEach((c, i) => {
        const ok = (!q || hay[i].includes(q)) && (!keys.length || keys.some((k) => hayChip[i].includes(k)));
        c.hidden = !ok;
        if (ok) { shown += 1; c.classList.add("in"); }
      });
      count.textContent = q || chip ? `找到 ${shown} 篇` : `共 ${cards.length} 篇`;
    };
    input.addEventListener("input", apply);
    chips.forEach((b) => b.addEventListener("click", () => {
      chips.forEach((o) => o.setAttribute("aria-pressed", String(o === b)));
      chip = b.dataset.k;
      apply();
    }));
    const setView = (v) => {
      list.classList.toggle("is-list", v === "list");
      views.forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.view === v)));
    };
    let saved = null;
    try { saved = localStorage.getItem("yubai-view"); } catch (e) { /* 無痕模式 */ }
    setView(saved || (window.matchMedia("(max-width: 900px)").matches ? "list" : "grid"));
    views.forEach((b) => b.addEventListener("click", () => {
      setView(b.dataset.view);
      try { localStorage.setItem("yubai-view", b.dataset.view); } catch (e) { /* 無痕模式 */ }
    }));
    // 支援 URL ?q= 參數（對應 WebSite SearchAction 結構化資料）
    try {
      const qParam = new URLSearchParams(location.search).get("q");
      if (qParam) input.value = qParam.trim();
    } catch (e) { /* ignore */ }
    apply();
  }

  // 文章頁底部「繼續看」：上一篇／下一篇＋最新文章左右滑
  const me = document.currentScript || document.querySelector('script[src*="assets/yubai.js"]');
  if (me && /\/letters\/(?!index\.html$)[^/]+\.html$/.test(location.pathname)) {
    const root = new URL("../", me.src);
    const here = decodeURIComponent(location.pathname.split("/").pop());
    const esc = (s) => s.replace(/[&<>"]/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[ch]));
    fetch(new URL("letters/articles.json", root)).then((r) => r.ok ? r.json() : []).then((all) => {
      const i = all.findIndex((a) => a.f === here);
      if (!all.length) return;
      const url = (a) => new URL(`letters/${a.f}`, root).href;
      const newer = i > 0 ? all[i - 1] : null;
      const older = i >= 0 && i < all.length - 1 ? all[i + 1] : null;
      const pick = all.filter((a, k) => k !== i && a !== newer && a !== older).slice(0, 8);
      const card = (a) => `<a href="${url(a)}"><figure>${a.i ? `<img src="${new URL(a.i, root).href}"${a.p ? ` style="object-position:${esc(a.p)}"` : ""} alt="${esc(a.t)}" loading="lazy" decoding="async" />` : ""}</figure><small>No.${a.n}</small><b>${esc(a.t)}</b></a>`;
      const pn = (a, cls, label) => a ? `<a class="${cls}" href="${url(a)}"><small>${label}</small><b>${esc(a.t)}</b></a>` : "<span></span>";
      const sec = document.createElement("section");
      sec.className = "y-more";
      sec.setAttribute("aria-label", "繼續看");
      sec.innerHTML = `<div class="y-more-inner"><div class="y-more-head"><h2>繼續看</h2><a href="${new URL("letters/", root).href}">看全部 ${all.length} 篇 →</a></div>`
        + ((newer || older) && !document.querySelector(".y-pn-static") ? `<div class="y-pn">${pn(older, "prev", "← 上一篇")}${pn(newer, "next", "下一篇 →")}</div>` : "")
        + `<div class="y-rail">${pick.map(card).join("")}</div></div>`;
      const main = document.querySelector("main");
      (main || document.body).appendChild(sec);
    }).catch(() => { /* 抓不到清單就不顯示，不影響閱讀 */ });

    // 文章頁底部「這篇相關的好物」：只在文章內容跟商品標籤對得上時才出現（資料＝picks.json，由 affiliate_sync.py 產）
    fetch(new URL("picks.json", root)).then((r) => r.ok ? r.json() : null).then((pk) => {
      if (!pk || !pk.products || !pk.products.length) return;
      const body = document.querySelector(".letter-body") || document.querySelector("main");
      const text = ((document.querySelector("h1") || {}).textContent || "") + " " + (body ? body.textContent.slice(0, 4000) : "");
      const scored = pk.products.map((p) => ({ p, s: p.tags.filter((t) => text.includes(t)).length })).filter((x) => x.s >= 2)
        .sort((a, b) => b.s - a.s).slice(0, 3);
      if (!scored.length) return;
      const page = encodeURIComponent(here.slice(0, 80));
      const card = ({ p }) => `<a class="y-pk" href="${p.go}?c=art&p=${page}" rel="sponsored noopener" target="_blank"><small>${esc(p.category)}・${esc(p.price)}</small><b>${esc(p.name)}</b><span>${esc(p.why)}</span><em>到蝦皮看 →</em></a>`;
      const sec = document.createElement("section");
      sec.className = "y-picks";
      sec.setAttribute("aria-label", "這篇相關的好物");
      sec.innerHTML = `<div class="y-more-inner"><div class="y-more-head"><h2>這篇相關的好物</h2><a href="${new URL("picks.html", root).href}">蘇菲私藏清單 →</a></div>`
        + `<div class="y-pk-grid">${scored.map(card).join("")}</div><p class="y-pk-note">${esc(pk.disclosure)}</p></div>`;
      const main = document.querySelector("main") || document.body;
      main.insertBefore(sec, main.querySelector(".y-more"));
    }).catch(() => { /* 抓不到清單就不顯示 */ });
  }

  // 2026-12-08：統一轉換與閱讀事件回報（僅在 data/analytics.json 啟用對應 GA4／Meta Pixel／Clarity 時派送）
  const track = (name, params = {}) => {
    try {
      if (typeof window.gtag === "function") window.gtag("event", name, params);
      if (typeof window.fbq === "function") {
        const std = { line_cta_click: "Lead", consult_builder_generate: "InitiateCheckout", affiliate_pick_click: "ViewContent" }[name];
        if (std) window.fbq("track", std, params);
        else window.fbq("trackCustom", name, params);
      }
      if (typeof window.clarity === "function") window.clarity("event", name);
    } catch (e) { /* 追蹤失敗絕不影響互動 */ }
  };
  window.yubaiTrack = track;

  document.addEventListener("click", (e) => {
    const a = e.target && e.target.closest ? e.target.closest("a[href]") : null;
    if (!a) return;
    const href = a.getAttribute("href") || "";
    if (href.startsWith("https://line.me/")) {
      const loc = a.classList.contains("y-line-fab") ? "fab"
        : a.classList.contains("nav-cta") ? "header"
        : a.closest(".letter-cta") ? "article_cta"
        : a.closest("#consult-builder") ? "consult_builder"
        : a.closest(".check") ? "home_checklist"
        : a.closest("footer") ? "footer" : "body";
      track("line_cta_click", { location: loc, page: location.pathname });
    } else if (a.rel && a.rel.includes("sponsored")) {
      track("affiliate_pick_click", { href, page: location.pathname });
    } else if (a.matches("a.y-yt[data-yt]")) {
      track("video_play", { video_id: a.dataset.yt, page: location.pathname });
    }
  });

  // 高意圖閱讀里程碑（文章頁捲動達 75% 觸發一次，供再行銷受眾分群）
  if (body) {
    let sent75 = false;
    window.addEventListener("scroll", () => {
      if (sent75) return;
      const r = body.getBoundingClientRect();
      const progress = (-r.top + window.innerHeight * 0.5) / Math.max(1, r.height);
      if (progress >= 0.75) {
        sent75 = true;
        track("article_read_75", { page: location.pathname });
      }
    }, { passive: true });
  }

  // 諮詢頁 30 秒問題整理器（#consult-builder）
  const builder = document.getElementById("consult-builder");
  if (builder) {
    const BANK = {
      laxity: [
        "我目前主要是表層皮膚鬆弛、深層筋膜支撐下降，還是脂肪位移？",
        "這個光電／拉提儀器有台灣衛福部醫療器材許可證字號嗎？這次建議的發數與能量分層怎麼規劃？",
        "預期改善是「緊實感」還是「明顯位移拉提」？多久會看到變化、合理維持期是多久？",
        "如果我有臉頰偏瘦或凹陷傾向，怎麼避免打完變得更凹？"
      ],
      volume: [
        "我想改善的凹陷（法令紋／淚溝／頰凹）是骨骼支撐不足、脂肪流失，還是上方組織下垂造成的陰影？",
        "這次建議的填充材質（玻尿酸／膠原增生劑）品牌與劑型是什麼？打在哪一層、預計劑量多少？",
        "如果術後出現移位、結節、血管壓迫或覺得太飽滿，有沒有可逆的降解或處理流程？",
        "這筆報價是單支價格還是完整方案？之後補打頻率與總預算大概如何估算？"
      ],
      muscle: [
        "我想改善的紋路或輪廓，屬於動態肌肉用力還是靜態深紋？肉毒能改善的比例大約多少？",
        "這次施打的品牌、稀釋比例與預計單位數（U）是多少？可以現場確認原廠瓶身嗎？",
        "怎麼避免施打後出現壓眉、笑起來僵硬或兩邊不對稱？若不對稱的回診微調原則是什麼？",
        "效果大約多久出來、維持 4–6 個月後需不需要調整劑量？"
      ],
      skin: [
        "我目前的暗沉、斑點、毛孔或痘疤屬於哪一種型態（表層色素、真皮斑、血管紅印還是凹洞）？",
        "建議的雷射／水光／換膚儀器與成分有合法核准嗎？單次與完整療程間隔怎麼安排？",
        "術後反黑、起水泡、過敏或爆痘的機率高嗎？夜間或假日若不舒服該聯絡誰？",
        "術後第一週的防曬、清潔與停用保養品清單有哪些？"
      ],
      glp1: [
        "以我目前的 BMI、腰圍與健檢數字（血糖／肝腎功能／甲狀腺病史），是否真的符合處方減重用藥適應症？",
        "如果快速減重，我該怎麼設定每週減重上限與蛋白質攝取，避免肌肉流失與臉部快速凹陷？",
        "用藥期間常見的腸胃副作用與停藥標準是什麼？停針後體重維持與飲食策略怎麼銜接？",
        "如果未來真的出現臉頰凹陷或鬆弛，應該在體重穩定多久後再評估醫美療程？"
      ],
      dispute: [
        "我可以先向診所申請完整病歷影本、術前術後照片、知情同意書與逐項收費明細嗎？",
        "目前的不良反應是正常恢復期還是併發症？需要由專科醫師（皮膚科／整形外科／眼科）立即評估嗎？",
        "若是預付課程或分期爭議，契約上的適用範圍、履約保障與解約退費計算方式為何？",
        "除了與診所協商外，當地衛生局醫事爭議調解、消保官或食藥署不良反應通報的流程怎麼啟動？"
      ]
    };
    const BUDGET_Q = {
      conservative: "我的預算偏保守，請先幫我排出「最優先處理的一件事」，不要一次疊加太多品項。",
      balanced: "這個報價是單次體驗還是完整療程總價？回診、麻醉、修復藥膏或術後用品是否另計？",
      comprehensive: "如果做複合式規劃，請幫我寫出分階段順序與間隔時間，避免同一天疊加過多風險。"
    };
    const DOWNTIME_Q = {
      none: "我幾乎不能有明顯瘀青或結痂，這個做法術後隔天上妝與見人的實際狀態會如何？",
      short: "我可以接受 3–7 天輕微紅腫或結痂，請給我具體的術後照護時間表與禁忌清單。",
      flexible: "我可以安排較長恢復期，若與非侵入式相比，這個選項在風險與持久度上的真正差異是什麼？"
    };
    const outList = builder.querySelector(".y-builder-out ol");
    const status = builder.querySelector(".y-builder-status");
    const copyBtn = builder.querySelector("[data-copy-qs]");
    let currentLines = [];
    const render = (fireTrack) => {
      const concern = (builder.querySelector('input[name="concern"]:checked') || {}).value || "laxity";
      const budget = (builder.querySelector('input[name="budget"]:checked') || {}).value || "balanced";
      const downtime = (builder.querySelector('input[name="downtime"]:checked') || {}).value || "short";
      currentLines = [...(BANK[concern] || BANK.laxity).slice(0, 3), BUDGET_Q[budget], DOWNTIME_Q[downtime]];
      outList.innerHTML = currentLines.map((q) => `<li>${q}</li>`).join("");
      if (status) status.textContent = "";
      if (fireTrack) track("consult_builder_generate", { concern, budget, downtime });
    };
    builder.addEventListener("change", () => render(true));
    if (copyBtn) {
      copyBtn.addEventListener("click", () => {
        const text = "【蘇菲餘白｜我的診間必問清單】\n" + currentLines.map((q, i) => `${i + 1}. ${q}`).join("\n");
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(text).then(() => {
            if (status) status.textContent = "已複製 5 句專屬問句，可以直接貼到備忘錄或 LINE！";
          }).catch(() => {
            if (status) status.textContent = "請直接截圖上方 5 句清單帶進診間。";
          });
        } else if (status) {
          status.textContent = "請直接截圖上方 5 句清單帶進診間。";
        }
        track("consult_builder_copy", { count: currentLines.length });
      });
    }
    render(false);
  }
})();

/* 「下載這張圖」計數（2026-12-16）：只送 GA4，只帶圖檔名和頁面；不送 Facebook */
document.addEventListener("click", (e) => {
  const a = e.target.closest && e.target.closest("a.y-dl");
  if (!a || typeof window.gtag !== "function") return;
  window.gtag("event", "image_download", { image_file: a.getAttribute("download"), image_page: location.pathname });
});

/* 手機讀文章時，浮動 LINE 鈕不蓋內文（2026-12-16）：往下讀收起來，往回滑出現一下，離開內文就一直在 */
(() => {
  const fab = document.querySelector(".y-line-fab"), body = document.querySelector("article.letter-body");
  if (!fab || !body || !window.matchMedia) return;
  const phone = window.matchMedia("(max-width: 640px)");
  let last = window.scrollY, timer = 0;
  const off = (v) => fab.classList.toggle("y-fab-off", v);
  const reading = () => { const r = body.getBoundingClientRect(); return r.top < window.innerHeight - 90 && r.bottom > window.innerHeight; };
  const move = () => {
    const y = window.scrollY, up = y < last - 3, down = y > last + 3;
    if (!phone.matches || !reading()) { clearTimeout(timer); off(false); }
    else if (up) { off(false); clearTimeout(timer); timer = setTimeout(() => { if (phone.matches && reading()) off(true); }, 2500); }
    else if (down) { clearTimeout(timer); off(true); }
    if (up || down) last = y;
  };
  window.addEventListener("scroll", move, { passive: true });
  window.addEventListener("load", () => { if (phone.matches && reading()) off(true); });
})();
