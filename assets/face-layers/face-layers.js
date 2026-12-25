/* 專題頁：臉的老化，是一層一層發生的｜捲動視差
   每屏三層（背景 bg、主體 mid、前景 near）。捲動時像鏡頭往前推：背景幾乎不動、主體慢慢放大、前景從自己貼邊的角落放大推出畫面。
   全部是捲動進度 t 的純函數，可來回捲。手機關掉滑鼠視差；prefers-reduced-motion 全部不動。
   驗收用：?p=0..1 跳到整頁某個位置；?screenshot=1 圖和字型都好了把 body id 設成 screenshot-ready；?reducedMotion=1 當成減少動態。 */
(function () {
  var q = new URLSearchParams(location.search);
  var reduce = q.has("reducedMotion") || window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var fine = window.matchMedia("(pointer: fine)").matches && !reduce;
  var scenes = [].slice.call(document.querySelectorAll(".fl-scene"));
  var depth = document.querySelector(".fl-depth");
  var depthLinks = depth ? [].slice.call(depth.querySelectorAll("a")) : [];
  var mx = 0, my = 0, vw = 0, vh = 0, ticking = false;
  var OVER = 1.1;

  function clamp(v, a, b) { return Math.max(a, Math.min(b, v)); }

  function layout() {
    vw = document.documentElement.clientWidth;
    scenes.forEach(function (s) {
      var stage = s.querySelector(".fl-stage"), frame = s.querySelector(".fl-frame");
      vh = stage.clientHeight;
      var ar = parseFloat(s.getAttribute("data-ar")) || 16 / 9;
      var fw = Math.max(vw, vh * ar) * OVER, fh = fw / ar;
      var fx = vw <= 760 ? parseFloat(s.getAttribute("data-fx-m") || "0.5") : parseFloat(s.getAttribute("data-fx") || "0.5");
      var left = clamp(vw / 2 - fx * fw, vw - fw, 0);
      if (vw <= 760 && s.getAttribute("data-fit-m") === "width") {   // 手機：剖面和人都要看得到，只取畫面 0.28～0.96、貼在下方
        fw = vw / 0.68; fh = fw / ar; left = -0.28 * fw;
        frame.style.width = fw + "px"; frame.style.height = fh + "px"; frame.style.left = left + "px"; frame.style.top = (vh - fh + vh * 0.035) + "px";
        [].slice.call(s.querySelectorAll(".fl-mid,.fl-near")).forEach(function (el) { el._b = vw <= 760 ? el._bm : el._b0; });
        s._h = s.offsetHeight; s._top = s.getBoundingClientRect().top + window.scrollY; return;
      }
      frame.style.width = fw + "px"; frame.style.height = fh + "px";
      frame.style.left = left + "px"; frame.style.top = (vh - fh) / 2 + "px";
      [].slice.call(s.querySelectorAll(".fl-mid,.fl-near")).forEach(function (el) { el._b = vw <= 760 ? el._bm : el._b0; });
      s._h = s.offsetHeight; s._top = s.getBoundingClientRect().top + window.scrollY;
    });
  }

  function apply() {
    ticking = false;
    var y = window.scrollY, active = -1;
    scenes.forEach(function (s, i) {
      // t：這一屏頂端碰到視窗底＝0，這一屏底端離開視窗頂＝1
      var t = (y + vh - s._top) / (s._h + vh);
      var live = t > -0.05 && t < 1.05;
      s.classList.toggle("is-live", live);
      if (live && t > 0.25 && t < 0.85) active = i;
      if (!live) return;
      var bg = s.querySelector(".fl-bg"), mid = s.querySelector(".fl-mid"), near = s.querySelector(".fl-near"), title = s.querySelector(".fl-title");
      if (reduce) {   // 減少動態：只套靜態的基本大小，不跟著捲動動
        if (mid) mid.style.transform = "scale(" + mid._b + ")";
        if (near) near.style.transform = "scale(" + near._b + ")";
        return;
      }
      var k = clamp((t - 0.3) / 0.7, 0, 1);          // 釘住之後的推進量 0→1
      var px = fine ? mx : 0, py = fine ? my : 0;
      if (bg) bg.style.transform = "translate3d(" + (px * -6) + "px," + ((0.5 - t) * vh * 0.05 + py * -4) + "px,0) scale(" + (1 + k * 0.05) + ")";
      if (mid) mid.style.transform = "translate3d(" + (px * 10) + "px," + ((0.5 - t) * vh * 0.09 + py * 6) + "px,0) scale(" + mid._b * (1 + k * 0.1) + ")";
      if (near) near.style.transform = near.getAttribute("data-motion") === "gentle"
        ? "translate3d(" + (px * 16) + "px," + ((0.5 - t) * vh * 0.14 + py * 10) + "px,0) scale(" + near._b * (1 + k * 0.06) + ")"
        : "translate3d(" + (px * 22) + "px," + (py * 14) + "px,0) scale(" + near._b * (1 + k * k * 0.85) + ")";
      if (title) { title.style.transform = "translate3d(0," + (-k * vh * 0.22) + "px,0)"; title.style.opacity = String(clamp(1 - k * 1.6, 0, 1)); }
    });
    if (depth) {
      var lid = active >= 0 ? scenes[active].getAttribute("data-depth") : null;
      depth.classList.toggle("on", !!lid);
      depthLinks.forEach(function (a) { a.classList.toggle("on", a.getAttribute("data-depth") === lid); });
    }
  }

  function req() { if (!ticking) { ticking = true; requestAnimationFrame(apply); } }

  // near 層從它貼的那個角放大，邊緣永遠不會露出來
  scenes.forEach(function (s) {
    var n = s.querySelector(".fl-near"), m = s.querySelector(".fl-mid");
    if (n) { n.style.transformOrigin = n.getAttribute("data-origin") || "0% 100%"; n._b0 = parseFloat(n.getAttribute("data-base") || "1"); n._bm = parseFloat(n.getAttribute("data-base-m") || n._b0); }
    if (m) { m.style.transformOrigin = m.getAttribute("data-origin") || "72% 100%"; m._b0 = parseFloat(m.getAttribute("data-base") || "1"); m._bm = parseFloat(m.getAttribute("data-base-m") || m._b0); }
  });

  window.addEventListener("scroll", req, { passive: true });
  window.addEventListener("resize", function () { layout(); req(); });
  if (fine) window.addEventListener("pointermove", function (e) {
    mx = e.clientX / window.innerWidth - 0.5; my = e.clientY / window.innerHeight - 0.5; req();
  }, { passive: true });

  layout();
  if (q.has("p")) {
    var p = clamp(parseFloat(q.get("p")) || 0, 0, 1);
    window.scrollTo({ top: p * (document.documentElement.scrollHeight - window.innerHeight), behavior: "instant" });
  }
  apply();
  window.addEventListener("load", function () { layout(); apply(); });

  // 後面幾屏的大圖先在背景解碼，捲到時不閃白
  setTimeout(function () {
    [].slice.call(document.querySelectorAll(".fl-l")).forEach(function (img) {
      if (img.loading === "lazy") { img.loading = "eager"; }
      if (img.decode) img.decode().catch(function () {});
    });
  }, 1200);

  if (q.has("screenshot")) {
    var first = [].slice.call(document.querySelectorAll(".fl-scene .fl-l"));
    Promise.all(first.map(function (img) {
      return img.complete && img.naturalWidth ? 1 : new Promise(function (r) { img.addEventListener("load", r); img.addEventListener("error", r); setTimeout(r, 8000); });
    }).concat([document.fonts ? document.fonts.ready : 1])).then(function () {
      layout(); apply();
      requestAnimationFrame(function () { requestAnimationFrame(function () { document.body.id = "screenshot-ready"; }); });
    });
  }
})();
