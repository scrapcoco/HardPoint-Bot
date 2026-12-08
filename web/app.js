const tg = window.Telegram?.WebApp;
const state = {
  league: null,
  activeView: null,
  previousView: null,
  leagueStandingTab: "",
  selectedLeagueFormat: "5x5",
  liveFmt: "5x5",
  liveRefreshTimer: null,
  myLeagueTeamIds: [],
  liveViewer: { isAdmin: false, captainTeamIds: [] },
  lastInGroup: {},
  myTgId: null,
};

const homeUsernameNode = document.querySelector("#home-username");
const statusNode = document.querySelector("#status");
const clubLoginInput = document.querySelector("#club-login");
const saveLoginButton = document.querySelector("#save-login-button");
const homeView = document.querySelector("#home-view");
const storyView = document.querySelector("#story-view");
const leagueView = document.querySelector("#league-view");
const liveView = document.querySelector("#live-view");
const clubView = document.querySelector("#club-view");
const navClub = document.querySelector("#nav-club");
const liveContent = document.querySelector("#live-content");
const liveTab5x5 = document.querySelector("#live-tab-5x5");
const liveTab2x2 = document.querySelector("#live-tab-2x2");
const navHome = document.querySelector("#nav-home");
const navSeries = document.querySelector("#nav-series");
const subnav = document.querySelector("#subnav");
const leagueRoleNode = document.querySelector("#league-role");
const leagueXpNode = document.querySelector("#league-xp");
const leagueNextTitle = document.querySelector("#league-next-title");
const leagueNextNote = document.querySelector("#league-next-note");
const leagueNextButton = document.querySelector("#league-next-button");
const leagueTabs = document.querySelectorAll(".league-tabs button");
const leagueSections = document.querySelectorAll(".league-section");
const leagueMyTeamNode = document.querySelector("#league-my-team");
const leagueTeamsList = document.querySelector("#league-teams-list");
const leagueStandingsTabs = document.querySelector("#league-standings-tabs");
const leagueStandingsMeta = document.querySelector("#league-standings-meta");
const leagueStandingsList = document.querySelector("#league-standings-list");
const leaguePendingList = document.querySelector("#league-pending-list");
const leagueAdminPanel = document.querySelector("#league-admin-panel");
const leagueAdminEmpty = document.querySelector("#league-admin-empty");
const leagueRegisterFaceit = document.querySelector("#league-register-faceit");
const faceitVerifyStatus = document.querySelector("#faceit-verify-status");
const leagueRegisterButton = document.querySelector("#league-register-button");
const leagueJoinCodeInput = document.querySelector("#league-join-code");
const leagueJoinButton = document.querySelector("#league-join-button");
const leagueJoinNote = document.querySelector("#league-join-note");
const leagueTeamName = document.querySelector("#league-team-name");
const leagueCreateTeamButton = document.querySelector("#league-create-team-button");
const leagueInviteSheet = document.querySelector("#league-invite-sheet");
const leagueInviteClose = document.querySelector("#league-invite-close");
const leagueInviteCodeNode = document.querySelector("#league-invite-code");
const leagueCopyCodeButton = document.querySelector("#league-copy-code-button");
const leagueShareCodeButton = document.querySelector("#league-share-code-button");
const seriesFormatButtons = document.querySelectorAll("[data-series-format]");
const faceitHubBanner = document.querySelector("#faceit-hub-banner");

const ALL_VIEWS = [homeView, storyView, clubView, leagueView, liveView];
state.activeView = homeView;

function setStatus(msg) { statusNode.textContent = msg || ""; }
function authHeaders() { return { "X-Telegram-Init-Data": tg?.initData || "" }; }
async function api(path) {
  const r = await fetch(path, { headers: authHeaders() });
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}
async function postApi(path, payload) {
  const r = await fetch(path, { method: "POST", headers: { ...authHeaders(), "Content-Type": "application/json" }, body: JSON.stringify(payload) });
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}
function errorMessage(error, fallback) {
  const text = String(error?.message || "");
  try { return JSON.parse(text).message || fallback; } catch { /* not JSON */ }
  const m = text.match(/^\d{3}: (.+)$/s);
  return m && !/^(Bad Request|Internal Server Error)$/.test(m[1].trim()) ? m[1].trim() : fallback;
}
function initialsFor(v) {
  const c = String(v || "HP").replace("@", "").trim();
  const p = c.split(/\s+/).filter(Boolean);
  return p.length >= 2 ? `${p[0][0]}${p[1][0]}`.toUpperCase() : c.slice(0, 2).toUpperCase() || "HP";
}
function escapeHtml(v) {
  return String(v).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", "\"": "&quot;", "'": "&#39;" }[c]));
}

// Translate a phrase that never reaches the screen (share texts); see i18n.js.
const T = text => window.hpI18n?.t(text) ?? text;
// ── NAV ──
function showView(view, options = {}) {
  if (state.activeView && state.activeView !== view && !options.skipHistory) state.previousView = state.activeView;
  state.activeView = view;
  ALL_VIEWS.forEach(v => v && v.classList.toggle("is-active", v === view));
  const group = groupOf(view);
  if (view !== storyView) state.lastInGroup[group.key] = view;  // the Home tab always returns to the home screen
  if (tg?.BackButton) { if (view === storyView) tg.BackButton.show(); else tg.BackButton.hide(); }
  syncViewVideos();
  document.body.dataset.section = group.key;
  document.querySelectorAll(".bottom-nav .nav-btn").forEach(b => b.classList.toggle("is-current", b.dataset.group === group.key));
  renderSubnav(group, view);
  window.scrollTo({ top: 0 });
  if (view === liveView) loadLiveBracket();
  else stopLiveRefresh();
}
// ── NAV GROUPS: 4 bottom tabs, sub-tabs inside Турниры and Профиль ──
const NAV_GROUPS = [
  { key: "home", views: [[homeView, "Главная"]] },
  { key: "club", views: [[clubView, "Клуб"]] },
  { key: "tournaments", views: [[leagueView, "Турнир", "overview"], [leagueView, "Заявка", "register"], [liveView, "LIVE"], [leagueView, "Таблица", "table"], [leagueView, "Админ", "admin", "admin"]] },
];
function groupOf(view) { return NAV_GROUPS.find(g => g.views.some(([v]) => v === view)) || NAV_GROUPS[0]; }
function renderSubnav(group, active) {
  if (!subnav) return;
  if (group.views.length < 2) { subnav.hidden = true; subnav.innerHTML = ""; return; }
  subnav.hidden = false;
  const isAdmin = document.body.classList.contains("has-league-admin");
  subnav.innerHTML = group.views.map(([v, label, sec, only], i) => {
    if (only === "admin" && !isAdmin) return "";
    const current = v === active && (!sec || sec === (state.leagueSection || "overview"));
    return `<button type="button" class="subnav-btn${current ? " is-current" : ""}" data-subview="${i}">${label}</button>`;
  }).join("");
  subnav.querySelector(".is-current")?.scrollIntoView({ block: "nearest", inline: "center" });
  subnav.onclick = e => {
    const b = e.target.closest("[data-subview]"); if (!b) return;
    const [v, , sec] = group.views[Number(b.dataset.subview)];
    if (sec) state.leagueSection = sec;
    showView(v);
    if (sec) showLeagueSection(sec);
    tg?.HapticFeedback?.selectionChanged();
  };
}
function openGroup(key) {
  const group = NAV_GROUPS.find(g => g.key === key);
  showView(state.lastInGroup[key] || group.views[0][0]);
}

// Bot buttons open the app with ?view=series / ?view=live etc.
function initialViewFromLocation() {
  const params = new URLSearchParams(window.location.search);
  const view = String(params.get("view") || tg?.initDataUnsafe?.start_param || "").toLowerCase();
  const map = { club: clubView, prices: clubView, series: leagueView, league: leagueView, live: liveView };
  return map[view] || null;
}
function showInitialView() {
  const view = initialViewFromLocation();
  if (view) showView(view, { skipHistory: true });
}

// ── CLUB (prices, hours, contacts) ──
const clubState = { data: null, tab: 0 };
function openExternal(url) {
  if (!url) return;
  if (/^https:\/\/t\.me\//.test(url) && tg?.openTelegramLink) tg.openTelegramLink(url);
  else if (tg?.openLink) tg.openLink(url);
  else window.open(url, "_blank", "noopener");
}
function clubStatusText(status) {
  if (!status || !status.known) return { open: false, title: "Клуб HardPoint", sub: "Цены, часы работы, адрес" };
  if (status.openNow) return { open: true, title: `Открыто до ${status.closesAt}`, sub: "Цены, часы работы, адрес" };
  if (status.opensAt) return { open: false, title: `Откроемся в ${status.opensAt}`, sub: `Сегодня ${status.today}` };
  return { open: false, title: "Сейчас закрыто", sub: status.today ? `Сегодня ${status.today}` : "Цены, часы работы, адрес" };
}
function priceChips(price) {
  // "STD 45 zł · VIP 50 zł" -> two chips; plain "17 zł" -> one chip
  return String(price || "").split("·").map(p => p.trim()).filter(Boolean).map((part, i) => {
    const m = part.match(/^(STD|VIP)\s+(.+)$/i);
    const main = i === 0 ? " is-main" : "";
    return m ? `<span class="club-price${main}"><b>${escapeHtml(m[1].toUpperCase())}</b>${escapeHtml(m[2])}</span>`
             : `<span class="club-price${main}">${escapeHtml(part)}</span>`;
  }).join("") || `<span class="club-price">уточняйте</span>`;
}
function renderClubPrices() {
  const sections = clubState.data?.priceSections || [];
  const tabs = document.querySelector("#club-price-tabs");
  const list = document.querySelector("#club-price-list");
  if (!sections.length) { tabs.innerHTML = ""; list.innerHTML = `<p class="club-section-note">Цены скоро появятся</p>`; return; }
  if (clubState.tab >= sections.length) clubState.tab = 0;
  tabs.innerHTML = sections.map((s, i) => `<button class="club-tab${i === clubState.tab ? " is-active" : ""}" type="button" role="tab" data-club-tab="${i}">${escapeHtml(stripEmoji(s.title))}</button>`).join("");
  const section = sections[clubState.tab];
  const offers = bestOffers(sections, clubState.tab);
  list.innerHTML = (section.note ? `<p class="club-section-note">${escapeHtml(section.note)}</p>` : "") +
    `<div class="price-tiles">${section.items.map((item, i) => priceTile(item, offers.extra[i])).join("")}</div>`;
}
function firstNumber(text) { const m = String(text || "").replace(",", ".").match(/\d+(?:\.\d+)?/); return m ? Number(m[0]) : null; }
// Best offer per section, like in the stories: biggest saving vs the hourly price (packs),
// or the lowest price per day (unlimited passes). Returns per-item {best, line}.
function bestOffers(sections, index) {
  const section = sections[index];
  const extra = section.items.map(() => ({}));
  if (index === 0 || section.items.length < 2) return { extra };
  const hourly = sections[0]?.items || [];
  const isPs5 = /ps5/i.test(section.title);
  const base = firstNumber((hourly.find(it => /ps5/i.test(it.title) === isPs5) || hourly[0] || {}).price);
  let bestIdx = -1, bestScore = -Infinity;
  section.items.forEach((item, i) => {
    const price = firstNumber(item.price);
    if (price == null) return;
    const hours = (String(item.title).match(/(\d+)\s*час/) || [])[1];
    const days = (String(item.title).match(/(\d+)\s*(?:дн|день|дня)/) || [])[1];
    if (hours && base && Number(hours) > 1) {
      const save = Math.round(Number(hours) * base - price);
      if (save > 0) { extra[i].line = `экономия ${save} zł`; if (save > bestScore) { bestScore = save; bestIdx = i; } }
    } else if (days) {
      const perDay = price / Number(days);
      extra[i].line = `≈ ${Math.round(perDay)} zł / день`;
      if (-perDay > bestScore) { bestScore = -perDay; bestIdx = i; }
    }
  });
  if (bestIdx >= 0) extra[bestIdx].best = true;
  return { extra };
}
function stripEmoji(text) {
  return String(text || "").replace(/[\p{Extended_Pictographic}\uFE0F\u200D]/gu, "").trim();
}
// One price tile: name on top, big number(s) below ("STD 45 zł · VIP 50 zł" -> two numbers).
function priceTile(item, extra = {}) {
  const raw = item.unit ? `${item.price}/${item.unit === "час" ? "ч" : item.unit}` : String(item.price || "");
  const parts = raw.split("·").map(x => x.trim()).filter(Boolean);
  const values = parts.map(part => {
    const tier = part.match(/^(STD|VIP)\s+(.+)$/i);
    const rest = tier ? tier[2] : part;
    const num = rest.match(/^(\d+(?:[.,]\d+)?)\s*(.*)$/);
    return `<span class="price-val">${tier ? `<em>${escapeHtml(tier[1].toUpperCase())}</em>` : ""}<b>${escapeHtml(num ? num[1] : rest)}</b>${num && num[2] ? `<small>${escapeHtml(num[2])}</small>` : ""}</span>`;
  }).join("") || `<span class="price-val"><small>уточняйте</small></span>`;
  return `<div class="price-tile${extra.best ? " is-best" : ""}">${extra.best ? `<span class="price-badge">Лучшее предложение</span>` : ""}<span class="price-name">${escapeHtml(stripEmoji(item.title))}</span>${item.note ? `<span class="price-note">${escapeHtml(item.note)}</span>` : ""}<span class="price-vals">${values}</span>${extra.line ? `<span class="price-save">${escapeHtml(extra.line)}</span>` : ""}</div>`;
}
function splitPromo(p) {
  const i = p.indexOf(": ");
  return i > 0 ? [p.slice(0, i), p.slice(i + 2)] : [p, "Подробнее в разделе Клуб"];
}
// Team logo if the captain uploaded one, otherwise the team icon.
const TEAM_ICON = `<svg viewBox="0 0 24 24"><circle cx="9" cy="8.5" r="3.2"/><path d="M3 19.5a6 6 0 0 1 12 0"/><path d="M15.5 5.6a3.2 3.2 0 0 1 0 5.8M18 14a6 6 0 0 1 3 5.5"/></svg>`;
function teamIcon(team) {
  return team?.logoUrl
    ? `<span class="home-row-icon team-logo"><img src="${escapeHtml(team.logoUrl)}" alt="" loading="lazy"></span>`
    : `<span class="home-row-icon">${TEAM_ICON}</span>`;
}
function rowIcon(paths) { return `<span class="home-row-icon"><svg viewBox="0 0 24 24">${paths}</svg></span>`; }
// ── HOME: club right now, prices, promos, tournament countdown ──
function renderHomeClub(data) {
  const st = data.status || {};
  const pill = document.querySelector("#home-open-pill");
  pill.textContent = !st.known ? "Клуб HardPoint" : st.openNow ? `Открыто до ${st.closesAt}` : st.opensAt ? `Откроемся в ${st.opensAt}` : "Сейчас закрыто";
  pill.classList.toggle("is-open", Boolean(st.openNow));
  pill.classList.toggle("is-closed", Boolean(st.known && !st.openNow));
  document.querySelector("#home-address").textContent = data.address || "";
  const route = document.querySelector("#home-route");
  route.hidden = !data.mapUrl; route.onclick = () => openExternal(data.mapUrl);
  const call = document.querySelector("#home-call");
  call.hidden = !data.phone; call.onclick = () => { window.location.href = `tel:${String(data.phone).replace(/\s+/g, "")}`; };
  // Thin line only while a permanent promo (Happy Hours) is running; hides itself when it ends.
  const hp = data.homePromo;
  const strip = document.querySelector("#home-promo-strip");
  clearTimeout(renderHomeClub.timer);
  strip.hidden = !hp;
  if (!hp) return;
  document.querySelector("#home-promo-title").textContent = hp.title;
  document.querySelector("#home-promo-price").textContent = hp.short || "";
  strip.querySelector(".promo-strip-sep").hidden = !hp.short;
  const left = Date.parse(hp.endsAt) - Date.now();
  if (left > 0) renderHomeClub.timer = setTimeout(() => { strip.hidden = true; }, left);
  else strip.hidden = true;
}
// Cover story: season announcement. Before the start date it counts days to the start,
// after it — time to the next weekly bracket.
function renderHomeSeries() {
  const season = clubState.data?.season;
  const startsAt = season?.startsAt ? Date.parse(season.startsAt) : NaN;
  const beforeStart = startsAt > Date.now();
  document.querySelector("#home-season-title").textContent = season?.title || "";
  const [y, mo, d] = (season?.starts || "").split("-");
  // Ticking timer: to the season start, after it — to the next weekly bracket.
  let target = beforeStart ? startsAt : Date.parse(state.nextBracketAt || "");
  if (Number.isNaN(target)) target = nextMonday4am().getTime();
  countdownTarget = target;
  tickCountdown();
  renderStory(season, d ? `${d}.${mo}.${y}` : "", beforeStart);
}
// Live countdown "41д 03:12:45": the digits change every second, the "д" stays (translated once).
let countdownTarget = NaN;
const pad2 = n => String(n).padStart(2, "0");
function tickCountdown() {
  if (Number.isNaN(countdownTarget)) return;
  const left = Math.max(0, Math.floor((countdownTarget - Date.now()) / 1000));
  const days = Math.floor(left / 86400), hms = `${pad2(Math.floor(left % 86400 / 3600))}:${pad2(Math.floor(left % 3600 / 60))}:${pad2(left % 60)}`;
  document.querySelectorAll(".cd").forEach(el => {
    if (!el.querySelector(".cd-hms")) el.innerHTML = `<span class="cd-days"><b></b><i>д</i></span><b class="cd-hms"></b>`;
    el.querySelector(".cd-days").hidden = days < 1;
    const dNode = el.querySelector(".cd-days b");
    if (dNode.textContent !== String(days)) dNode.textContent = String(days);
    el.querySelector(".cd-hms").textContent = hms;
  });
  if (left === 0 && countdownTarget) { countdownTarget = NaN; setTimeout(renderHomeSeries, 1500); }
}
setInterval(tickCountdown, 1000);
// Cover videos (season page, Club tab): play only while their screen is open (saves battery and traffic).
// Elements are looked up on each call: showView() runs before this part of the file during start-up.
function setCoverVideo(selector, src) {
  const video = document.querySelector(selector);
  if (!video) return;
  const cover = video.parentElement;
  if (!src) { video.hidden = true; video.pause(); video.removeAttribute("src"); cover?.classList.remove("has-video"); return; }
  if (video.getAttribute("src") !== src) video.setAttribute("src", src);
  video.hidden = false;
  cover?.classList.add("has-video");
  syncViewVideos();
}
const setStoryVideo = src => setCoverVideo("#story-video", src);
function syncViewVideos() {
  document.querySelectorAll("video.cover-video").forEach(video => {
    if (video.hidden) return;
    if (video.closest(".app-view")?.classList.contains("is-active")) video.play().catch(() => {}); else video.pause();
  });
}
// Full season news, opened by tapping the home cover.
function renderStory(season, date, beforeStart) {
  document.querySelector("#story-title").textContent = season?.title || "";
  document.querySelector("#story-date").textContent = date || "—";
  document.querySelector("#story-count-label").textContent = beforeStart ? "до старта" : "до сетки";
  const lead = document.querySelector("#story-lead");
  lead.hidden = !season?.text;
  lead.textContent = season?.text || "";
  document.querySelector("#story-details").innerHTML = (season?.details || []).map(t => `<li>${escapeHtml(t)}</li>`).join("");
  setStoryVideo(season?.video || "");
  document.querySelector("#story-cta").textContent = leagueNextButton?.hidden ? "Открыть турниры" : (leagueNextButton?.dataset.label || "Начать регистрацию");
}
// News feed: newest first, three on the home screen.
function renderHomeNews(news) {
  const list = (news || []).slice(0, 3);
  document.querySelector("#home-news-block").hidden = !list.length;
  document.querySelector("#home-news").innerHTML = list.map(n => {
    const [, mo, d] = (n.date || "").split("-");
    const attr = n.url ? ` data-open-url="${escapeHtml(n.url)}"` : n.go ? ` data-go="${escapeHtml(n.go)}"` : "";
    const tag = n.tag ? `<span class="news-tag">${escapeHtml(n.tag)}</span>` : "";
    const when = d ? `<span class="news-date">${escapeHtml(`${d}.${mo}`)}</span>` : "";
    const body = `<span class="news-meta">${tag}${when}</span><strong class="news-title">${escapeHtml(n.title)}</strong>${n.text ? `<span class="news-text">${escapeHtml(n.text)}</span>` : ""}`;
    return attr
      ? `<button class="news-item" type="button"${attr}><span class="news-body">${body}</span><span class="news-arrow" aria-hidden="true">›</span></button>`
      : `<div class="news-item"><span class="news-body">${body}</span></div>`;
  }).join("");
}
// 14 "%" signs at random spots, each drifting on its own path (styles: .pct in styles_theme.css).
let promoLiveTimer;
function floatingPercents() {
  const rnd = (a, b) => a + Math.random() * (b - a);
  const px = a => `${Math.round(rnd(-a, a))}px`;
  const deg = () => `${Math.round(rnd(-60, 60))}deg`;
  let html = "";
  for (let i = 0; i < 14; i++) {
    const left = Math.min(94, Math.max(-2, (i % 7) * 14.3 + rnd(-3, 5) + (i >= 7 ? 7 : 0)));
    const top = rnd(-10, 30) + (i >= 7 ? 50 : 0);
    const style = `left:${left.toFixed(0)}%;top:${top.toFixed(0)}%;font-size:${[16, 20, 24, 28, 34, 40][i * 5 % 6]}px;opacity:${rnd(.1, .24).toFixed(2)};`
      + `--x1:${px(26)};--y1:${px(18)};--r1:${deg()};--x2:${px(26)};--y2:${px(18)};--r2:${deg()};--x3:${px(26)};--y3:${px(18)};--r3:${deg()};`
      + `animation-duration:${rnd(5, 11).toFixed(1)}s;animation-delay:-${rnd(0, 10).toFixed(1)}s`;
    html += `<span style="${style}">%</span>`;
  }
  return `<div class="pct" aria-hidden="true">${html}</div>`;
}
function renderClub(data) {
  clubState.data = data;
  if (data.nextBracketAt && !state.nextBracketAt) state.nextBracketAt = data.nextBracketAt;
  window.hpI18n?.addClubPhrases(data.i18n);
  renderHomeClub(data);
  renderHomeNews(data.news);
  renderHomeSeries();
  document.querySelector("#club-name").textContent = data.name || "HardPoint";
  document.querySelector("#club-tagline").textContent = data.tagline || "";
  setCoverVideo("#club-video", data.clubVideo || "");
  const badge = document.querySelector("#club-open-badge");
  badge.textContent = data.status?.known ? (data.status.openNow ? "● Открыто" : "Закрыто") : "";
  badge.classList.toggle("is-open", Boolean(data.status?.openNow));
  const clubPromos = document.querySelector("#club-promos");
  // Permanent promos (Happy Hours): floating "%" in the background; while the promo runs
  // the ticket also glows and says "Идёт сейчас".
  const permanent = data.permanentPromos || [];
  const liveTitle = data.homePromo?.title || "";
  clubPromos.innerHTML = (data.promos || []).map((p, i) => {
    const [t, d] = splitPromo(p);
    const own = permanent.find(title => t.startsWith(title));
    const live = Boolean(own && own === liveTitle);
    const cls = `promo-ticket${i % 2 ? " is-alt" : ""}${own ? " is-hh" : ""}${live ? " is-live" : ""}`;
    const label = live ? `<small class="promo-live"><span class="live-dot" aria-hidden="true"></span>Идёт сейчас</small>` : "<small>Акция</small>";
    return `<div class="${cls}">${own ? floatingPercents() : ""}${label}<strong>${escapeHtml(t)}</strong><p>${escapeHtml(d)}</p></div>`;
  }).join("");
  clearTimeout(promoLiveTimer);
  const endsIn = data.homePromo?.endsAt ? Date.parse(data.homePromo.endsAt) - Date.now() : NaN;
  if (endsIn > 0 && endsIn < 864e5) promoLiveTimer = setTimeout(() => api("/api/club").then(renderClub).catch(() => {}), endsIn + 1500);
  clubPromos.hidden = !(data.promos || []).length;
  document.querySelector("#club-promos-label").hidden = clubPromos.hidden;
  renderClubPrices();
  document.querySelector("#club-hours").innerHTML = (data.hours || []).map(h => {
    const today = Array.isArray(h.weekdays) && h.weekdays.includes(data.today);
    const [from, to] = String(h.time || "").split(/\s*[–-]\s*/);
    return `<div class="hours-tile${today ? " is-today" : ""}"><span class="hours-days">${escapeHtml(h.days)}</span><b>${escapeHtml(from || h.time || "")}</b>${to ? `<b class="hours-to"><small>до</small> ${escapeHtml(to)}</b>` : ""}${today ? `<small>сегодня</small>` : ""}</div>`;
  }).join("") || `<div class="hours-tile"><span class="hours-days">Уточняйте по телефону</span></div>`;
  const ARROW = `<span class="home-row-arrow" aria-hidden="true">›</span>`;
  const rows = [];
  if (data.bookingUrl) rows.push(["cal", "Забронировать место", "Выбрать время и компьютер", data.bookingUrl]);
  if (data.address) rows.push(["maps", data.address, "Открыть на карте", data.mapUrl]);
  if (data.phone) rows.push(["phone", data.phone, "Позвонить", `tel:${data.phone.replace(/\s+/g, "")}`]);
  if (data.instagram) rows.push(["instagram", "Instagram", "@" + data.instagram.replace(/^.*instagram\.com\//, "").replace(/\/.*$/, ""), data.instagram]);
  if (data.discord) rows.push(["discord", "Discord", "Сообщество игроков", data.discord]);
  if (data.website) rows.push(["site", "Сайт клуба", data.website.replace(/^https?:\/\//, ""), data.website]);
  document.querySelector("#club-contacts").innerHTML = rows.map(([icon, title, sub, url]) => `<button class="home-row" type="button" data-color="violet" data-club-link="${escapeHtml(url || "")}">${BRAND_ICONS[icon] || icon === "site" ? brandIcon(icon) : rowIcon(CLUB_ICONS[icon])}<span class="home-row-text"><strong>${escapeHtml(title)}</strong><small>${escapeHtml(sub)}</small></span>${url ? ARROW : ""}</button>`).join("");
}
// Recognizable brand icons for the club contacts (shapes: Simple Icons, CC0). Colored tiles in styles_theme.css.
const BRAND_ICONS = {"discord": "<path d=\"M20.317 4.3698a19.7913 19.7913 0 00-4.8851-1.5152.0741.0741 0 00-.0785.0371c-.211.3753-.4447.8648-.6083 1.2495-1.8447-.2762-3.68-.2762-5.4868 0-.1636-.3933-.4058-.8742-.6177-1.2495a.077.077 0 00-.0785-.037 19.7363 19.7363 0 00-4.8852 1.515.0699.0699 0 00-.0321.0277C.5334 9.0458-.319 13.5799.0992 18.0578a.0824.0824 0 00.0312.0561c2.0528 1.5076 4.0413 2.4228 5.9929 3.0294a.0777.0777 0 00.0842-.0276c.4616-.6304.8731-1.2952 1.226-1.9942a.076.076 0 00-.0416-.1057c-.6528-.2476-1.2743-.5495-1.8722-.8923a.077.077 0 01-.0076-.1277c.1258-.0943.2517-.1923.3718-.2914a.0743.0743 0 01.0776-.0105c3.9278 1.7933 8.18 1.7933 12.0614 0a.0739.0739 0 01.0785.0095c.1202.099.246.1981.3728.2924a.077.077 0 01-.0066.1276 12.2986 12.2986 0 01-1.873.8914.0766.0766 0 00-.0407.1067c.3604.698.7719 1.3628 1.225 1.9932a.076.076 0 00.0842.0286c1.961-.6067 3.9495-1.5219 6.0023-3.0294a.077.077 0 00.0313-.0552c.5004-5.177-.8382-9.6739-3.5485-13.6604a.061.061 0 00-.0312-.0286zM8.02 15.3312c-1.1825 0-2.1569-1.0857-2.1569-2.419 0-1.3332.9555-2.4189 2.157-2.4189 1.2108 0 2.1757 1.0952 2.1568 2.419 0 1.3332-.9555 2.4189-2.1569 2.4189zm7.9748 0c-1.1825 0-2.1569-1.0857-2.1569-2.419 0-1.3332.9554-2.4189 2.1569-2.4189 1.2108 0 2.1757 1.0952 2.1568 2.419 0 1.3332-.946 2.4189-2.1568 2.4189Z\"/>", "instagram": "<path d=\"M7.0301.084c-1.2768.0602-2.1487.264-2.911.5634-.7888.3075-1.4575.72-2.1228 1.3877-.6652.6677-1.075 1.3368-1.3802 2.127-.2954.7638-.4956 1.6365-.552 2.914-.0564 1.2775-.0689 1.6882-.0626 4.947.0062 3.2586.0206 3.6671.0825 4.9473.061 1.2765.264 2.1482.5635 2.9107.308.7889.72 1.4573 1.388 2.1228.6679.6655 1.3365 1.0743 2.1285 1.38.7632.295 1.6361.4961 2.9134.552 1.2773.056 1.6884.069 4.9462.0627 3.2578-.0062 3.668-.0207 4.9478-.0814 1.28-.0607 2.147-.2652 2.9098-.5633.7889-.3086 1.4578-.72 2.1228-1.3881.665-.6682 1.0745-1.3378 1.3795-2.1284.2957-.7632.4966-1.636.552-2.9124.056-1.2809.0692-1.6898.063-4.948-.0063-3.2583-.021-3.6668-.0817-4.9465-.0607-1.2797-.264-2.1487-.5633-2.9117-.3084-.7889-.72-1.4568-1.3876-2.1228C21.2982 1.33 20.628.9208 19.8378.6165 19.074.321 18.2017.1197 16.9244.0645 15.6471.0093 15.236-.005 11.977.0014 8.718.0076 8.31.0215 7.0301.0839m.1402 21.6932c-1.17-.0509-1.8053-.2453-2.2287-.408-.5606-.216-.96-.4771-1.3819-.895-.422-.4178-.6811-.8186-.9-1.378-.1644-.4234-.3624-1.058-.4171-2.228-.0595-1.2645-.072-1.6442-.079-4.848-.007-3.2037.0053-3.583.0607-4.848.05-1.169.2456-1.805.408-2.2282.216-.5613.4762-.96.895-1.3816.4188-.4217.8184-.6814 1.3783-.9003.423-.1651 1.0575-.3614 2.227-.4171 1.2655-.06 1.6447-.072 4.848-.079 3.2033-.007 3.5835.005 4.8495.0608 1.169.0508 1.8053.2445 2.228.408.5608.216.96.4754 1.3816.895.4217.4194.6816.8176.9005 1.3787.1653.4217.3617 1.056.4169 2.2263.0602 1.2655.0739 1.645.0796 4.848.0058 3.203-.0055 3.5834-.061 4.848-.051 1.17-.245 1.8055-.408 2.2294-.216.5604-.4763.96-.8954 1.3814-.419.4215-.8181.6811-1.3783.9-.4224.1649-1.0577.3617-2.2262.4174-1.2656.0595-1.6448.072-4.8493.079-3.2045.007-3.5825-.006-4.848-.0608M16.953 5.5864A1.44 1.44 0 1 0 18.39 4.144a1.44 1.44 0 0 0-1.437 1.4424M5.8385 12.012c.0067 3.4032 2.7706 6.1557 6.173 6.1493 3.4026-.0065 6.157-2.7701 6.1506-6.1733-.0065-3.4032-2.771-6.1565-6.174-6.1498-3.403.0067-6.156 2.771-6.1496 6.1738M8 12.0077a4 4 0 1 1 4.008 3.9921A3.9996 3.9996 0 0 1 8 12.0077\"/>", "maps": "<path fill=\"#EA4335\" d=\"M12 1.5a7.5 7.5 0 0 0-7.5 7.5c0 5.4 6.4 12.4 6.9 12.9a.8.8 0 0 0 1.2 0c.5-.5 6.9-7.5 6.9-12.9A7.5 7.5 0 0 0 12 1.5z\"/><circle fill=\"#A52714\" cx=\"12\" cy=\"9\" r=\"2.9\"/>", "phone": "<path d=\"M6.6 10.8a15.1 15.1 0 0 0 6.6 6.6l2.2-2.2c.3-.3.7-.4 1-.2 1.1.4 2.3.6 3.6.6.6 0 1 .4 1 1V20c0 .6-.4 1-1 1A17 17 0 0 1 3 4c0-.6.4-1 1-1h3.5c.6 0 1 .4 1 1 0 1.2.2 2.4.6 3.6.1.3 0 .7-.2 1z\"/>"};
function brandIcon(key) {
  if (key === "site") return `<span class="home-row-icon brand brand-site"><img src="/assets/hardpoint-logo.png" alt=""></span>`;
  return `<span class="home-row-icon brand brand-${key}"><svg viewBox="0 0 24 24" aria-hidden="true">${BRAND_ICONS[key]}</svg></span>`;
}
const CLUB_ICONS = {"insta": "<rect x=\"4\" y=\"4\" width=\"16\" height=\"16\" rx=\"4.5\"/><circle cx=\"12\" cy=\"12\" r=\"3.6\"/><circle cx=\"16.8\" cy=\"7.2\" r=\".6\"/>", "chat": "<path d=\"M5 5h14a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1h-8l-4 3v-3H5a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1z\"/><path d=\"M9 10.5h.01M15 10.5h.01\"/>", "globe": "<circle cx=\"12\" cy=\"12\" r=\"8.5\"/><path d=\"M3.5 12h17M12 3.5c2.5 2.6 2.5 14.4 0 17M12 3.5c-2.5 2.6-2.5 14.4 0 17\"/>", "pin": "<path d=\"M12 21s-6.5-6-6.5-11a6.5 6.5 0 0 1 13 0c0 5-6.5 11-6.5 11z\"/><circle cx=\"12\" cy=\"10\" r=\"2.3\"/>", "phone": "<path d=\"M6.5 3.5h3l1.5 4-2 1.3a11 11 0 0 0 6.2 6.2l1.3-2 4 1.5v3a2 2 0 0 1-2.2 2A17 17 0 0 1 4.5 5.7a2 2 0 0 1 2-2.2z\"/>", "cal": "<rect x=\"4\" y=\"5\" width=\"16\" height=\"15\" rx=\"2\"/><path d=\"M4 10h16M9 3v4M15 3v4\"/>", "link": "<path d=\"M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1\"/><path d=\"M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1\"/>"};
async function loadClub() {
  try { renderClub(await api("/api/club")); }
  catch { const list = document.querySelector("#club-price-list"); if (list) list.innerHTML = `<p class="club-section-note">Не удалось загрузить цены</p>`; }
}
document.querySelector("#club-price-tabs")?.addEventListener("click", e => {
  const b = e.target.closest("[data-club-tab]"); if (!b) return;
  clubState.tab = Number(b.dataset.clubTab) || 0; renderClubPrices(); tg?.HapticFeedback?.selectionChanged();
});
document.querySelector("#club-contacts")?.addEventListener("click", e => {
  const b = e.target.closest("[data-club-link]"); if (!b || !b.dataset.clubLink) return;
  if (b.dataset.clubLink.startsWith("tel:")) window.location.href = b.dataset.clubLink; else openExternal(b.dataset.clubLink);
});

// ── LIVE BRACKET ──
function roundLabel(rnd, total) {
  if (rnd === total) return "Финал";
  if (rnd === total - 1) return "Полуфинал";
  if (rnd === total - 2) return "1/4 финала";
  if (rnd === total - 3) return "1/8 финала";
  return `Раунд ${rnd}`;
}
// Phone-first: rounds go top to bottom, each match is one card.
function renderLiveBracket(data) {
  state.liveViewer = data.viewer || { isAdmin: false, captainTeamIds: [] };
  state.faceitHubUrl = data.faceitHubUrl || "";
  if (data.nextBracketAt) state.nextBracketAt = data.nextBracketAt;
  const stageNode = document.querySelector("#live-stage");
  const metaNode = document.querySelector("#live-meta");
  if (!data.bracket) {
    stageNode.textContent = "Регистрация";
    const reg = data.registeredTeams || 0;
    metaNode.textContent = `записано ${reg} ${plural(reg, "команда", "команды", "команд")}`;
    liveContent.innerHTML = `<div class="live-wait"><strong class="live-wait-count">${escapeHtml(countdownText(state.nextBracketAt) || "—")}</strong><small>до сетки · понедельник 04:00</small><button class="live-btn" type="button" data-live-register>Записаться</button></div>`;
    return;
  }
  const b = data.bracket;
  const rounds = b.rounds || {};
  const nums = Object.keys(rounds).map(Number).sort((a, z) => a - z);
  // Current stage = first round that still has unplayed matches.
  const current = nums.find(r => (rounds[r] || []).some(m => ["pending", "disputed"].includes(m.status)));
  stageNode.textContent = b.status === "finished" ? "Завершён" : current ? roundLabel(current, nums.length) : "Сетка";
  const teamCount = b.registeredTeams || new Set((rounds[nums[0]] || []).flatMap(m => [m.team1?.id, m.team2?.id]).filter(Boolean)).size;
  metaNode.textContent = `${teamCount} ${plural(teamCount, "команда", "команды", "команд")} · сыграно ${b.playedMatches || 0} из ${b.totalMatches || 0}`;
  // The viewer's own match goes first (latest round where their team plays).
  const mine = state.myLeagueTeamIds || [];
  let myMatch = null;
  nums.forEach(r => (rounds[r] || []).forEach(m => {
    if (mine.includes(Number(m.team1?.id)) || mine.includes(Number(m.team2?.id))) myMatch = m;
  }));
  let html = "";
  if (b.status === "finished" && b.winnerId) {
    html += `<div class="live-champion-card"><span class="live-champion-cup">🏆</span><small>Чемпион недели</small><strong>${escapeHtml(findTeamName(rounds, b.winnerId) || "??")}</strong></div>`;
  }
  if (myMatch && b.status !== "finished") html += `<p class="home-group-label live-mine-label">Твой матч</p>${renderLiveMatch(myMatch, true)}`;
  nums.forEach(rnd => {
    const list = (rounds[rnd] || []).filter(m => m !== myMatch || b.status === "finished");
    if (!list.length) return;
    const isFinal = rnd === nums.length;
    if (isFinal) {
      // Final round: match 1 = final, match 2 = third-place match.
      const finals = list.filter(m => m.matchNumber !== 2);
      const third = list.filter(m => m.matchNumber === 2);
      if (finals.length) html += `<p class="home-group-label">🏆&nbsp;Финал</p>` + finals.map(m => renderLiveMatch(m, false, true)).join("");
      if (third.length) html += `<p class="home-group-label">🥉&nbsp;Матч за 3-е место</p>` + third.map(m => renderLiveMatch(m)).join("");
      return;
    }
    html += `<p class="home-group-label">${roundLabel(rnd, nums.length)}</p>`;
    list.forEach(m => { html += renderLiveMatch(m); });
  });
  liveContent.innerHTML = html;
}
// "1 команда", "3 команды", "5 команд"
function plural(n, one, few, many) {
  const a = Math.abs(n) % 100, b = a % 10;
  if (a > 10 && a < 20) return many;
  if (b === 1) return one;
  if (b >= 2 && b <= 4) return few;
  return many;
}
// Next Monday 04:00 in Szczecin (Europe/Warsaw) — fallback when the server date has not arrived.
function nextMonday4am() {
  const now = new Date();
  const parts = Object.fromEntries(new Intl.DateTimeFormat("en-GB", { timeZone: "Europe/Warsaw", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hour12: false, weekday: "short" }).formatToParts(now).map(p => [p.type, p.value]));
  const dow = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].indexOf(parts.weekday);
  const minsNow = Number(parts.hour) % 24 * 60 + Number(parts.minute);
  let days = (7 - dow) % 7;
  if (days === 0 && minsNow >= 240) days = 7;
  const wallNow = Date.UTC(+parts.year, +parts.month - 1, +parts.day, Number(parts.hour) % 24, +parts.minute);
  const wallTarget = Date.UTC(+parts.year, +parts.month - 1, +parts.day + days, 4, 0);
  return new Date(now.getTime() - (now.getTime() % 60000) + (wallTarget - wallNow));
}
function countdownText(iso) {
  let at = iso ? new Date(iso) : null;
  if (!at || Number.isNaN(at.getTime())) at = nextMonday4am();
  const mins = Math.max(0, Math.round((at - Date.now()) / 60000));
  const d = Math.floor(mins / 1440), h = Math.floor((mins % 1440) / 60), m = mins % 60;
  return d ? `${d} д ${h} ч` : h ? `${h} ч ${m} мин` : `${m} мин`;
}
function findTeamName(rounds, winnerId) {
  for (const matches of Object.values(rounds)) {
    for (const m of matches) {
      if (m.team1?.id === winnerId) return m.team1.name;
      if (m.team2?.id === winnerId) return m.team2.name;
    }
  }
  return null;
}
function liveLogo(team) {
  return `<span class="live-avatar${team ? "" : " is-empty"}">${team ? teamAvatar(team) : "<i>?</i>"}</span>`;
}
function renderLiveMatch(m, isMine = false, isFinal = false) {
  const t1 = m.team1; const t2 = m.team2; const w = m.winner;
  const status = { played: ["done", "Завершён"], disputed: ["disputed", "⚠ Спор · решает админ"], bye: ["bye", "Проход без игры"] }[m.status]
    || (t1 && t2 ? ["live", "Идёт"] : ["soon", "Скоро"]);
  const cls = t => w ? (w.id === t?.id ? "winner" : "loser") : (t ? "" : "tbd");
  const score = v => (v != null ? v : "");
  let faceitBtn = "";
  if (["pending", "disputed"].includes(m.status) && t1 && t2) {
    const canEdit = Boolean(myCaptainTeamInMatch(m) || state.liveViewer.isAdmin);
    if (m.faceitMatchUrl) faceitBtn = `<button class="live-btn is-ghost" type="button" data-open-url="${escapeHtml(m.faceitMatchUrl)}">Открыть комнату FACEIT ↗</button>`;
    else if (canEdit) faceitBtn = `<button class="live-btn is-ghost live-faceit-btn" type="button" data-match-id="${m.id}">Добавить комнату FACEIT</button>`;
  }
  return `<div class="live-match${isMine ? " is-mine" : ""}${isFinal ? " is-final" : ""}" data-match-id="${m.id}"><div class="live-match-status is-${status[0]}">${status[1]}</div><div class="live-team ${cls(t1)}">${liveLogo(t1)}<span>${escapeHtml(t1?.name || "Ждём соперника")}</span><b>${score(m.score1)}</b></div>${m.score1 == null && m.score2 == null ? `<div class="live-vs"><span>VS</span></div>` : ""}<div class="live-team ${cls(t2)}">${liveLogo(t2)}<span>${escapeHtml(t2?.name || "Ждём соперника")}</span><b>${score(m.score2)}</b></div>${renderScoreControls(m)}${faceitBtn ? `<div class="live-actions">${faceitBtn}</div>` : ""}</div>`;
}
// Score: both captains must report the same result; admin can set it directly.
function myCaptainTeamInMatch(m) {
  const ids = state.liveViewer.captainTeamIds || [];
  if (m.team1?.id && ids.includes(m.team1.id)) return m.team1.id;
  if (m.team2?.id && ids.includes(m.team2.id)) return m.team2.id;
  return null;
}
function renderScoreControls(m) {
  if (!["pending", "disputed"].includes(m.status) || !m.team1 || !m.team2) return "";
  const myTeam = myCaptainTeamInMatch(m);
  const admin = Boolean(state.liveViewer.isAdmin);
  if (!myTeam && !admin) return "";
  const reported = (m.reportedTeamIds || []);
  const hint = myTeam && reported.includes(myTeam) && m.status === "pending" ? `<p class="live-score-hint">✓ Ваш счёт отправлен · ждём соперника</p>` : "";
  const label = myTeam ? (reported.includes(myTeam) ? "Изменить счёт" : "Внести счёт") : "Засчитать счёт";
  const adminExtra = myTeam && admin ? `<button class="live-btn is-ghost live-score-btn" type="button" data-score-match="${m.id}" data-as-admin="1">Как админ</button>` : "";
  return `${hint}<div class="live-actions"><button class="live-btn live-score-btn" type="button" data-score-match="${m.id}" data-as-admin="${myTeam ? "" : "1"}">${label}</button>${adminExtra}</div>`;
}
function openScoreForm(btn) {
  const card = btn.closest(".live-match");
  const names = [...card.querySelectorAll(".live-team span")].map(n => n.textContent);
  card.querySelector(".live-score-form")?.remove();
  const form = document.createElement("form");
  form.className = "live-score-form";
  form.innerHTML = `<label><span>${escapeHtml(names[0] || "Команда 1")}</span><input type="number" inputmode="numeric" min="0" max="99" name="s1" required></label><label><span>${escapeHtml(names[1] || "Команда 2")}</span><input type="number" inputmode="numeric" min="0" max="99" name="s2" required></label><button type="submit">Отправить</button>`;
  form.addEventListener("submit", async e => {
    e.preventDefault();
    const submit = form.querySelector("button"); submit.disabled = true; submit.textContent = "...";
    try {
      const result = await postApi("/api/bracket/result", { matchId: Number(btn.dataset.scoreMatch), score1: Number(form.s1.value), score2: Number(form.s2.value), asAdmin: btn.dataset.asAdmin === "1" });
      tg?.HapticFeedback?.notificationOccurred("success");
      setStatus(result.message || "Готово.");
      loadLiveBracket();
    } catch (err) {
      tg?.HapticFeedback?.notificationOccurred("error");
      setStatus(errorMessage(err, "Не удалось отправить счёт."));
      submit.disabled = false; submit.textContent = "Отправить";
    }
  });
  card.appendChild(form);
  form.s1.focus();
}
function stopLiveRefresh() {
  if (state.liveRefreshTimer) { clearTimeout(state.liveRefreshTimer); state.liveRefreshTimer = null; }
}
async function loadLiveBracket() {
  stopLiveRefresh();
  liveContent.innerHTML = `<div class="live-loading">Загрузка...</div>`;
  try {
    const data = await fetch(`/api/bracket?format=${state.liveFmt}`, { headers: authHeaders() }).then(r => r.json());
    renderLiveBracket(data);
    if (data.bracket?.status === "active") state.liveRefreshTimer = setTimeout(loadLiveBracket, 30000);
  } catch { liveContent.innerHTML = `<div class="live-error">⚠️ Не удалось загрузить.</div>`; }
}
function switchLiveFormat(fmt) {
  state.liveFmt = fmt;
  liveTab5x5.classList.toggle("is-current", fmt === "5x5");
  liveTab2x2.classList.toggle("is-current", fmt === "2x2");
  loadLiveBracket();
}
// FACEIT room: created by hand in the Hub, then the link is saved so both teams see it.
function openFaceitRoomForm(btn) {
  const card = btn.closest(".live-match");
  card.querySelector(".live-score-form")?.remove();
  const form = document.createElement("form");
  form.className = "live-score-form";
  form.innerHTML = `${state.faceitHubUrl ? `<button type="button" class="live-faceit-hub" data-open-url="${escapeHtml(state.faceitHubUrl)}">1. Создать матч в Hub FACEIT ↗</button>` : ""}<input type="url" name="url" placeholder="2. Вставьте ссылку на комнату" required><button type="submit">Сохранить ссылку</button>`;
  form.addEventListener("submit", async e => {
    e.preventDefault();
    const submit = form.querySelector("button[type=submit]"); submit.disabled = true;
    try {
      const result = await postApi("/api/bracket/faceit-room", { matchId: Number(btn.dataset.matchId), url: form.url.value.trim() });
      tg?.HapticFeedback?.notificationOccurred("success"); setStatus(result.message || "Сохранено."); loadLiveBracket();
    } catch (err) { setStatus(errorMessage(err, "Не удалось сохранить ссылку.")); submit.disabled = false; }
  });
  card.appendChild(form);
}

// ── RENDER ──
function renderLeague(data) {
  state.league = data || {};
  if (state.league.nextBracketAt) state.nextBracketAt = state.league.nextBracketAt;
  const user = state.league.user || {};
  if (leagueRoleNode) leagueRoleNode.textContent = user.isAdmin ? "Админ" : user.role === "captain" ? "Капитан" : "Игрок";
  if (leagueXpNode) leagueXpNode.textContent = `${Number(user.xp || 0)} XP`;
  if (leagueRegisterFaceit) leagueRegisterFaceit.value = user.faceitNickname || "";
  document.body.classList.toggle("has-league-admin", Boolean(user.isAdmin));
  if (faceitHubBanner) { faceitHubBanner.hidden = !user.faceitHubUrl; faceitHubBanner.dataset.url = user.faceitHubUrl || ""; }
  state.myLeagueTeamIds = (state.league.myTeams || []).filter(t => t.status === "active").map(t => Number(t.id));
  renderLeagueNextStep(user, state.league.myTeams || []);
  renderLeagueSeasons(state.league.seasons || []);
  renderLeagueMyTeam(state.league.myTeams || []);
  renderLeagueTeams(state.league.teams || []);
  renderLeagueStandings();
  renderLeaguePending(state.league.pendingTeams || [], Boolean(user.isAdmin));
  selectSeriesFormat(state.selectedLeagueFormat);
  renderHomeSeries();
}
// Captain puts a ready team into this week's bracket.
async function enterWeeklyTournament(format) {
  leagueNextButton.disabled = true;
  try {
    const result = await postApi("/api/bracket/register", { format });
    tg?.HapticFeedback?.notificationOccurred("success");
    setStatus(result.message || "Команда записана.");
    renderLeague(await api("/api/league"));
  } catch (err) {
    tg?.HapticFeedback?.notificationOccurred("error");
    setStatus(errorMessage(err, "Не удалось записать команду."));
  } finally { leagueNextButton.disabled = false; }
}
// One clear next action, based on where the player is in the tournament.
function setNextStep(title, note, button, target) {
  leagueNextTitle.textContent = title;
  leagueNextNote.textContent = note;
  leagueNextButton.hidden = !button;
  leagueNextButton.textContent = button || "";
  leagueNextButton.dataset.label = button || "";
  leagueNextButton.dataset.target = target || "";
}
function renderLeagueNextStep(user, teams) {
  if (!leagueNextTitle) return;
  if (!(user.faceitNickname || "").trim()) return setNextStep("Зарегистрируйся", "Укажи ник FACEIT, потом вступи в команду или создай свою. Это займёт минуту.", "Начать регистрацию", "register");
  const team = teams.find(t => t.status !== "rejected");
  if (!team) {
    if (teams.length) return setNextStep("Заявку отклонили", "Можно подать новую заявку или вступить в другую команду.", "Подать заявку", "register");
    return setNextStep("Найди команду", "Вступи по коду капитана или создай свою команду.", "Продолжить", "register");
  }
  const me = (team.members || []).find(m => Number(m.tgId) === Number(state.myTgId));
  const isCaptain = Boolean(me && Number(me.id) === Number(team.captainId));
  const count = team.members?.length || 0;
  const max = Number(team.maxMembers || 0);
  const full = max && count >= max;
  const invite = isCaptain && !full ? ["Пригласить игроков", `invite:${team.id}`] : [null, null];
  if (team.weekEntry === "active") return setNextStep("Ваш турнир идёт", "Смотри пары в сетке и вноси счёт после матча.", "Сетка LIVE", "live");
  if (team.weekEntry === "registered") return setNextStep("Команда записана на эту неделю", "Запись закрывается в воскресенье в 23:59, сетка появится в понедельник в 04:00 (нужно минимум 4 команды).", "Сетка LIVE", "live");
  if (team.weekEntry === "reserve") return setNextStep("Команда в резерве", "В сетке этой недели не хватило мест — запишитесь на следующую.", "Сетка LIVE", "live");
  if (team.status === "pending") return setNextStep("Заявка на проверке", `Админ проверит команду «${team.name}». ${full ? "Состав собран." : `Пока собирай состав: ${count} из ${max}.`}`, ...invite);
  if (!full) return setNextStep(`Собери состав: ${count} из ${max}`, isCaptain ? "Отправь игрокам код команды — они вступят через «Заявку»." : "Капитан ещё добирает игроков.", ...invite);
  if (isCaptain) return setNextStep("Запиши команду на турнир недели", "Состав собран. Запись до воскресенья 23:59, сетка — в понедельник в 04:00.", "Записаться на турнир", `enter:${team.format}`);
  return setNextStep("Состав собран", "Капитан должен записать команду на турнир этой недели.", null, null);
}
function showLeagueSection(name) {
  const entering = name === "register" && document.querySelector("#league-register-section:not(.is-active)");
  state.leagueSection = name;
  leagueTabs.forEach(b => b.classList.toggle("is-current", b.dataset.leagueSection === name));
  leagueSections.forEach(s => s.classList.toggle("is-active", s.id === `league-${name}-section`));
  if (state.activeView === leagueView) renderSubnav(groupOf(leagueView), leagueView);
  if (entering) wizardStart();
}
function selectSeriesFormat(format) {
  state.selectedLeagueFormat = format === "2x2" ? "2x2" : "5x5";
  document.querySelectorAll(".wizard-format").forEach(b => b.classList.toggle("is-selected", b.dataset.format === state.selectedLeagueFormat));
}
function openSeriesRegistration(format) { selectSeriesFormat(format); showLeagueSection("register"); }
function leagueStatusLabel(s) {
  return { registration: "Набор", active: "Идёт", finished: "Завершён", pending: "На проверке", rejected: "Отклонена", played: "Сыгран" }[s] || s || "—";
}
// Format rows show the live season status ("Набор", "Идёт") next to the format facts.
function renderLeagueSeasons(seasons) {
  const facts = { "5x5": "5 игроков · приз 8 ч игры", "2x2": "2 игрока · приз 4 ч игры" };
  document.querySelectorAll("[data-format-sub]").forEach(node => {
    const season = seasons.find(x => x.format === node.dataset.formatSub);
    node.textContent = `${season ? leagueStatusLabel(season.status) + " · " : ""}${facts[node.dataset.formatSub]}`;
  });
}
function renderLeagueMyTeam(teams) {
  if (!leagueMyTeamNode) return;
  const block = document.querySelector("#league-my-team-block");
  if (block) block.hidden = !teams.length;
  if (!teams.length) {
    leagueMyTeamNode.innerHTML = `<button class="home-row" type="button" data-color="peach" data-go-sub="register"><span class="home-row-icon"><svg viewBox="0 0 24 24"><path d="M12 5v14M5 12h14"/></svg></span><span class="home-row-text"><strong>Пока без команды</strong><small>Вступи по коду или создай свою</small></span><span class="home-row-arrow" aria-hidden="true">›</span></button>`;
    return;
  }
  leagueMyTeamNode.innerHTML = teams.map(team => {
    const count = team.members?.length || 0;
    const full = count >= Number(team.maxMembers || 99);
    const captain = isTeamCaptain(team);
    const action = !full ? `<span class="home-row-action">Пригласить</span>` : captain ? `<span class="home-row-arrow" aria-hidden="true">›</span>` : `<span class="home-row-badge">Состав полный</span>`;
    const tag = full && !captain ? "div" : "button";
    return `<${tag} class="home-row" ${tag === "button" ? `type="button" data-team-id="${team.id}"` : ""} data-color="peach">${teamIcon(team)}<span class="home-row-text"><strong>${escapeHtml(team.name)}</strong><small>${escapeHtml(team.formatTitle || team.gameTitle)} · ${escapeHtml(leagueStatusLabel(team.status))} · игроков ${count} из ${team.maxMembers || "?"}</small></span>${action}</${tag}>`;
  }).join("");
}
function isTeamCaptain(team) {
  const me = (team.members || []).find(m => Number(m.tgId) === Number(state.myTgId));
  return Boolean(me && Number(me.id) === Number(team.captainId));
}
// Teams of the format picked in the Таблица switch.
function renderLeagueTeams(teams) {
  if (!leagueTeamsList) return;
  if (state.guest) {
    const label = document.querySelector("#league-teams-label");
    if (label) label.hidden = true;
    leagueTeamsList.hidden = true;
    return;
  }
  const fmt = (state.league?.standingTabs || []).find(t => t.key === state.leagueStandingTab)?.season?.format;
  const list = fmt ? teams.filter(t => t.format === fmt) : teams;
  const label = document.querySelector("#league-teams-label");
  if (label) label.textContent = `Команды · ${list.length}`;
  leagueTeamsList.innerHTML = list.length
    ? list.map(t => `<div class="home-row" data-color="pink">${teamIcon(t)}<span class="home-row-text"><strong>${escapeHtml(t.name)}</strong><small>${escapeHtml(leagueStatusLabel(t.status))} · игроков ${t.members?.length || 0} из ${t.maxMembers || "?"}</small></span></div>`).join("")
    : `<div class="home-row"><span class="home-row-text"><strong>Пока нет команд</strong><small>Стань первым — подай заявку во вкладке «Заявка»</small></span></div>`;
}
// Team logo, or the first letter of the name on a tile.
function teamAvatar(team) {
  return team?.logoUrl ? `<img src="${escapeHtml(team.logoUrl)}" alt="" loading="lazy">` : `<i>${escapeHtml((team?.name || "?").trim().charAt(0).toUpperCase())}</i>`;
}
function renderLeagueStandings() {
  if (state.guest && leagueStandingsList) {
    document.querySelector("#league-podium").hidden = true;
    leagueStandingsList.hidden = false;
    leagueStandingsList.innerHTML = `<div class="table-empty"><svg class="table-empty-art" viewBox="0 0 64 64" aria-hidden="true"><path d="M20 10h24v14a12 12 0 0 1-24 0z"/><path d="M20 14h-8a8 8 0 0 0 8 10M44 14h8a8 8 0 0 1-8 10M32 36v10M24 54h16l-2-8H26z"/></svg><strong>Рейтинг виден в Telegram</strong><small>Открой приложение через бота, чтобы увидеть команды и очки</small><button class="live-btn" type="button" data-open-url="https://t.me/HardPoint_bot">Открыть бота</button></div>`;
    return;
  }
  const tabs = state.league?.standingTabs || [];
  if (!tabs.length || !leagueStandingsTabs) return;
  if (!state.leagueStandingTab || !tabs.some(t => t.key === state.leagueStandingTab)) state.leagueStandingTab = state.league?.defaultStandingTab || tabs[0].key;
  leagueStandingsTabs.innerHTML = tabs.map(t => `<button type="button" data-standing-tab="${escapeHtml(t.key)}" class="${t.key === state.leagueStandingTab ? "is-current" : ""}">${escapeHtml(t.season?.formatTitle || t.title)}</button>`).join("");
  const active = tabs.find(t => t.key === state.leagueStandingTab) || tabs[0];
  const season = active.season;
  const items = active.standings || [];
  if (leagueStandingsMeta) leagueStandingsMeta.textContent = season ? `Рейтинг · ${leagueStatusLabel(season.status)}` : "Рейтинг";
  const podium = document.querySelector("#league-podium");
  if (!season || !items.length || season.status === "registration") {
    podium.hidden = true;
    leagueStandingsList.hidden = false;
    const reg = season?.teamsRegistered || 0;
    leagueStandingsList.innerHTML = `<div class="table-empty"><svg class="table-empty-art" viewBox="0 0 64 64" aria-hidden="true"><path d="M20 10h24v14a12 12 0 0 1-24 0z"/><path d="M20 14h-8a8 8 0 0 0 8 10M44 14h8a8 8 0 0 1-8 10M32 36v10M24 54h16l-2-8H26z"/></svg><strong>Рейтинг появится после первых матчей</strong><small>Сейчас идёт набор · ${reg} ${plural(reg, "команда", "команды", "команд")}</small><button class="live-btn" type="button" data-league-go="register">Подать заявку</button></div>`;
  } else {
    // Top 3 as a podium (2 · 1 · 3), everyone else as rows below.
    const top = items.length >= 3 ? items.slice(0, 3) : [];
    podium.hidden = !top.length;
    const crown = `<svg class="podium-crown" viewBox="0 0 24 16" aria-hidden="true"><path d="M2 14 1 3l6 5 5-7 5 7 6-5-1 11z"/></svg>`;
    podium.innerHTML = `<div class="podium-row">${[top[1], top[0], top[2]].filter(Boolean).map(item => `
      <div class="podium-col is-p${item.place}${item.isCurrentUserTeam ? " is-mine" : ""}">
        ${item.place === 1 ? crown : ""}
        <div class="podium-avatar">${teamAvatar(item)}<span class="podium-medal">${item.place}</span></div>
        <strong class="podium-name">${escapeHtml(item.name)}</strong>
        <span class="podium-pts"><b>${item.points}</b> очк.</span>
        <div class="podium-base"><span>${item.wins}–${item.losses}</span></div>
      </div>`).join("")}</div>`;
    leagueStandingsList.hidden = items.length <= top.length;
    leagueStandingsList.innerHTML = items.slice(top.length).map(item => {
      const trend = item.trend === "new" ? "новая" : item.trend === "0" ? "" : Number(item.trend || 0) > 0 ? `▲${item.trend}` : `▼${Math.abs(Number(item.trend))}`;
      return `<div class="home-row standing-row${item.isCurrentUserTeam ? " is-mine" : ""}"><span class="standing-place${item.place <= 3 ? " is-top" : ""}">${item.place}</span><span class="standing-avatar">${teamAvatar(item)}</span><span class="home-row-text"><strong>${escapeHtml(item.name)}</strong><small>${item.wins}–${item.losses} · игр ${item.played}${trend ? " · " + trend : ""}</small></span><span class="standing-points"><b>${item.points}</b><small>очк.</small></span></div>`;
    }).join("");
  }
  renderLeagueTeams(state.league?.teams || []);
}
function renderLeaguePending(items, isAdmin) {
  if (!leagueAdminPanel) return;
  leagueAdminPanel.hidden = !isAdmin; if (leagueAdminEmpty) leagueAdminEmpty.hidden = isAdmin;
  if (!isAdmin || !leaguePendingList) return;
  if (!items.length) { leaguePendingList.innerHTML = `<div class="home-row"><span class="home-row-text"><strong>Новых заявок нет</strong><small>Когда капитан подаст заявку, она появится здесь</small></span></div>`; return; }
  leaguePendingList.innerHTML = items.map(t => `<div class="home-row admin-row"><span class="home-row-text"><strong>${escapeHtml(t.name)}</strong><small>${escapeHtml(t.formatTitle || t.gameTitle)} · капитан ${escapeHtml(t.captainName || "-")}</small></span><span class="admin-actions"><button type="button" class="live-btn" data-team-id="${t.id}" data-status="active">Принять</button><button type="button" class="live-btn is-ghost" data-team-id="${t.id}" data-status="rejected">Отклонить</button></span></div>`).join("");
}
// ── REGISTRATION WIZARD: FACEIT → join or create → done, one screen at a time ──
const WIZARD_STEPS = { faceit: [1, "FACEIT аккаунт"], choice: [2, "Как будешь играть?"], join: [3, "Вступить по коду"], create: [3, "Новая команда"], done: [3, "Готово"] };
const wizard = { step: "faceit", history: [] };
const wizardBackButton = document.querySelector("#wizard-back");
function wizardGo(step, push = true) {
  if (push && wizard.step !== step) wizard.history.push(wizard.step);
  wizard.step = step;
  document.querySelectorAll("#league-register-section .wizard-step").forEach(el => { el.hidden = el.dataset.step !== step; });
  const [num, title] = WIZARD_STEPS[step];
  document.querySelector("#wizard-step-label").textContent = step === "done" ? "Регистрация" : `Шаг ${num} из 3`;
  document.querySelector("#wizard-title").textContent = title;
  document.querySelectorAll("#wizard-pips span").forEach((p, i) => p.classList.toggle("is-active", i < num));
  wizardBackButton.hidden = step === "done";
  if (step === "choice") document.querySelector("#wizard-faceit-name").textContent = state.league?.user?.faceitNickname || "—";
  if (step === "create") selectSeriesFormat(state.selectedLeagueFormat);
  window.scrollTo({ top: 0 });
  updateFieldCounts();
  document.querySelector(`.wizard-step[data-step="${step}"] input`)?.focus({ preventScroll: true });
}
function wizardBack() {
  const prev = wizard.history.pop();
  if (prev) wizardGo(prev, false); else showLeagueSection("overview");
  tg?.HapticFeedback?.selectionChanged();
}
function wizardStart() {
  wizard.history = [];
  const hasFaceit = Boolean((state.league?.user?.faceitNickname || "").trim());
  if (leagueRegisterFaceit) leagueRegisterFaceit.value = state.league?.user?.faceitNickname || "";
  if (faceitVerifyStatus) faceitVerifyStatus.textContent = "";
  if (leagueJoinNote) leagueJoinNote.textContent = "";
  wizardGo(hasFaceit ? "choice" : "faceit", false);
}
function wizardDone(title, note, inviteCode) {
  document.querySelector("#wizard-done-title").textContent = title;
  document.querySelector("#wizard-done-note").textContent = note;
  document.querySelector("#wizard-done-invite").hidden = !inviteCode;
  document.querySelector("#wizard-done-code").textContent = inviteCode || "";
  document.querySelector("#wizard-done-start").hidden = false;
  wizard.history = [];
  wizardGo("done", false);
}
function setBusy(button, busy, idleText) {
  if (!button) return;
  button.disabled = busy;
  button.textContent = busy ? "Подождите..." : idleText;
}
async function leagueRegister() {
  const faceitNick = leagueRegisterFaceit?.value.trim() || "";
  if (!faceitNick) { faceitVerifyStatus.textContent = "Напиши ник, под которым играешь на FACEIT."; leagueRegisterFaceit.focus(); return; }
  setBusy(leagueRegisterButton, true, "Дальше →");
  faceitVerifyStatus.textContent = "Проверяем ник на FACEIT...";
  try {
    const r = await api(`/api/faceit/verify?nickname=${encodeURIComponent(faceitNick)}`);
    if (!r.ok) {
      faceitVerifyStatus.textContent = `Ник «${faceitNick}» не найден на FACEIT. Проверь написание.`;
      tg?.HapticFeedback?.notificationOccurred("error");
      setBusy(leagueRegisterButton, false, "Дальше →");
      return;
    }
    faceitVerifyStatus.textContent = r.unverified
      ? `✓ ${r.player.nickname}`  // FACEIT didn't answer: the nick is saved as typed
      : `✓ ${r.player.nickname} · Level ${r.player.skillLevel} · ELO ${r.player.faceitElo}`;
  } catch { faceitVerifyStatus.textContent = ""; }
  try {
    const result = await postApi("/api/league/register", { game: "cs2", nick: faceitNick, faceitNick });
    renderLeague(result.league || {});
    tg?.HapticFeedback?.notificationOccurred("success");
    wizardGo("choice");
  } catch (err) {
    faceitVerifyStatus.textContent = errorMessage(err, "Не удалось сохранить. Попробуй ещё раз.");
  } finally { setBusy(leagueRegisterButton, false, "Дальше →"); }
}
async function leagueJoinTeam() {
  const code = leagueJoinCodeInput?.value.trim() || "";
  if (!code) { leagueJoinNote.textContent = "Введи код от капитана."; leagueJoinCodeInput.focus(); return; }
  setBusy(leagueJoinButton, true, "Вступить в команду");
  try {
    const result = await postApi("/api/league/team/join", { invite_code: code });
    leagueJoinCodeInput.value = ""; leagueJoinNote.textContent = "";
    renderLeague(result.league || {});
    tg?.HapticFeedback?.notificationOccurred("success");
    wizardDone(`Ты в команде «${result.team?.name || ""}»`, "Капитан увидит тебя в составе. Сетка турнира появится в понедельник в 04:00.");
  } catch (err) {
    tg?.HapticFeedback?.notificationOccurred("error");
    leagueJoinNote.textContent = errorMessage(err, "Код не подошёл. Проверь его у капитана.");
  } finally { setBusy(leagueJoinButton, false, "Вступить в команду"); }
}
async function leagueCreateTeam() {
  const name = leagueTeamName?.value.trim() || "";
  const note = document.querySelector("#league-create-note");
  if (!name) { note.textContent = "Придумай название команды."; leagueTeamName.focus(); return; }
  setBusy(leagueCreateTeamButton, true, "Подать заявку");
  try {
    const result = await postApi("/api/league/team", { game: "cs2", format: state.selectedLeagueFormat, name });
    leagueTeamName.value = "";
    renderLeague(result.league || {});
    const team = (result.league?.myTeams || []).filter(t => t.name === name).sort((a, z) => Number(z.id) - Number(a.id))[0];
    tg?.HapticFeedback?.notificationOccurred("success");
    wizardDone("Заявка отправлена", `Команда «${name}» (${state.selectedLeagueFormat === "2x2" ? "2×2" : "5×5"}) на проверке у админа. А пока позови игроков — отправь им этот код:`, team?.inviteToken);
  } catch (err) {
    tg?.HapticFeedback?.notificationOccurred("error");
    note.textContent = errorMessage(err, "Не удалось отправить заявку. Попробуй ещё раз.");
  } finally { setBusy(leagueCreateTeamButton, false, "Подать заявку"); }
}
async function leagueUpdateTeam(teamId, status) {
  try { const result = await postApi("/api/league/team/status", { teamId, status }); renderLeague(result.league || {}); setStatus(status === "active" ? "Принята." : "Отклонена."); }
  catch { setStatus("Не удалось."); }
}
function openLeagueInvite(teamId) {
  const team = (state.league?.myTeams || []).find(t => Number(t.id) === Number(teamId));
  if (!team || !leagueInviteSheet) return;
  state.sheetTeamId = team.id;
  const full = (team.members?.length || 0) >= Number(team.maxMembers || 99);
  document.querySelector("#team-sheet-name").textContent = team.name;
  document.querySelector("#team-sheet-logo").innerHTML = team.logoUrl ? `<img src="${escapeHtml(team.logoUrl)}" alt="">` : TEAM_ICON;
  document.querySelector("#team-sheet-logo-block").hidden = !isTeamCaptain(team);
  document.querySelector("#team-logo-remove").hidden = !team.logoUrl;
  document.querySelector("#team-logo-note").textContent = "";
  document.querySelector("#team-sheet-invite-block").hidden = full;
  if (leagueInviteCodeNode) leagueInviteCodeNode.textContent = team.inviteToken;
  if (leagueCopyCodeButton) leagueCopyCodeButton.textContent = "Скопировать";
  leagueInviteSheet.hidden = false;
}
// Logo: shrink to a 256×256 square on the phone, then upload.
function fileToLogo(file) {
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(file);
    const img = new Image();
    img.onload = () => {
      const size = 256;
      const canvas = document.createElement("canvas");
      canvas.width = size; canvas.height = size;
      const ctx = canvas.getContext("2d");
      const side = Math.min(img.naturalWidth, img.naturalHeight);
      ctx.drawImage(img, (img.naturalWidth - side) / 2, (img.naturalHeight - side) / 2, side, side, 0, 0, size, size);
      URL.revokeObjectURL(url);
      let data = canvas.toDataURL("image/png");
      if (data.length > 380000) data = canvas.toDataURL("image/jpeg", 0.85);
      resolve(data);
    };
    img.onerror = () => { URL.revokeObjectURL(url); reject(new Error("bad image")); };
    img.src = url;
  });
}
async function uploadTeamLogo(payload) {
  const note = document.querySelector("#team-logo-note");
  note.textContent = payload.remove ? "Убираем..." : "Загружаем...";
  try {
    const result = await postApi("/api/league/team/logo", { teamId: state.sheetTeamId, ...payload });
    renderLeague(result.league || {});
    tg?.HapticFeedback?.notificationOccurred("success");
    openLeagueInvite(state.sheetTeamId);
    document.querySelector("#team-logo-note").textContent = result.message || "Готово";
  } catch (err) {
    tg?.HapticFeedback?.notificationOccurred("error");
    note.textContent = errorMessage(err, "Не удалось сохранить логотип.");
  }
}
function closeLeagueInvite() { if (leagueInviteSheet) leagueInviteSheet.hidden = true; }
async function copyLeagueInviteCode() {
  await navigator.clipboard.writeText(leagueInviteCodeNode?.textContent.trim() || "");
  if (leagueCopyCodeButton) { leagueCopyCodeButton.textContent = "Скопировано ✓"; setTimeout(() => { leagueCopyCodeButton.textContent = "Скопировать"; }, 2000); }
}
function shareLeagueInviteCode(codeOverride) {
  const code = (typeof codeOverride === "string" && codeOverride) || leagueInviteCodeNode?.textContent.trim() || "";
  const url = `https://t.me/share/url?url=&text=${encodeURIComponent(`${T("Вступай в команду HardPoint Series!")}\n${T("Код:")} ${code}`)}`;
  if (tg?.openTelegramLink) tg.openTelegramLink(url); else window.open(url, "_blank");
}

// ── LOAD ──
async function load() {
  tg?.ready(); tg?.expand();
  loadClub();
  try {
    const [me, league] = await Promise.all([api("/api/me"), api("/api/league")]);
    state.myTgId = me.user?.id;
    if (clubLoginInput) clubLoginInput.value = me.user.clubLogin || "";
    if (homeUsernameNode) homeUsernameNode.textContent = me.user.username ? `@${me.user.username}` : (me.user.name || "Игрок");
    renderLeague(league);
  } catch {
    if (homeUsernameNode) homeUsernameNode.textContent = "гость";
    state.guest = true;
    renderLeague({});
    setStatus("Откройте из Telegram, чтобы участвовать в турнирах.");
  }
  showInitialView();
}

// ── EVENTS ──
saveLoginButton?.addEventListener("click", async () => { saveLoginButton.disabled = true; try { const r = await postApi("/api/club-login", { clubLogin: clubLoginInput.value.trim() }); clubLoginInput.value = r.clubLogin || ""; setStatus("Логин сохранён."); } catch { setStatus("Не удалось."); } finally { saveLoginButton.disabled = false; } });

document.querySelectorAll(".bottom-nav .nav-btn").forEach(b => b.addEventListener("click", () => { openGroup(b.dataset.group); tg?.HapticFeedback?.selectionChanged(); }));
homeView?.addEventListener("click", e => {
  const link = e.target.closest("[data-open-url]");
  if (link) { openExternal(link.dataset.openUrl); return; }
  const b = e.target.closest("[data-go]"); if (!b) return;
  if (b.dataset.go === "register") { goHomeStep(); return; }
  if (b.dataset.go === "club") showView(clubView);
  else if (b.dataset.go === "live") showView(liveView);
  else { showView(leagueView); showLeagueSection("overview"); }
  tg?.HapticFeedback?.selectionChanged();
});
// Next step in Турниры (registration for a newcomer, the team's next step for a captain).
// The home cover opens the season story; its button leads here.
function goHomeStep() {
  showView(leagueView);
  if (leagueNextButton && !leagueNextButton.hidden) leagueNextButton.click(); else showLeagueSection("overview");
  tg?.HapticFeedback?.selectionChanged();
}
const homeCover = document.querySelector("#home-cover");
const openStory = () => { showView(storyView); tg?.HapticFeedback?.selectionChanged(); };
homeCover?.addEventListener("click", openStory);
homeCover?.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); openStory(); } });
document.querySelector("#story-cta")?.addEventListener("click", goHomeStep);
const closeStory = () => showView(homeView);
document.querySelector("#story-back")?.addEventListener("click", closeStory);
tg?.BackButton?.onClick(() => { if (state.activeView === storyView) closeStory(); });
liveTab5x5?.addEventListener("click", () => switchLiveFormat("5x5"));
liveTab2x2?.addEventListener("click", () => switchLiveFormat("2x2"));
liveContent?.addEventListener("click", e => {
  const link = e.target.closest("[data-open-url]"); if (link) { openExternal(link.dataset.openUrl); return; }
  const scoreBtn = e.target.closest("button.live-score-btn"); if (scoreBtn) { openScoreForm(scoreBtn); return; }
  const roomBtn = e.target.closest("button.live-faceit-btn"); if (roomBtn) { openFaceitRoomForm(roomBtn); return; }
  if (e.target.closest("[data-live-register]")) { showView(leagueView); showLeagueSection("register"); }
});
leagueTabs.forEach(b => b.addEventListener("click", () => showLeagueSection(b.dataset.leagueSection)));
leagueStandingsList?.addEventListener("click", e => {
  const link = e.target.closest("[data-open-url]"); if (link) { openExternal(link.dataset.openUrl); return; }
  if (e.target.closest("[data-league-go]")) showLeagueSection("register");
});
leagueNextButton?.addEventListener("click", () => {
  const target = leagueNextButton.dataset.target || "register";
  if (target === "live") showView(liveView);
  else if (target.startsWith("invite:")) openLeagueInvite(Number(target.slice(7)));
  else if (target.startsWith("enter:")) enterWeeklyTournament(target.slice(6));
  else showLeagueSection(target);
});
seriesFormatButtons.forEach(b => b.addEventListener("click", () => openSeriesRegistration(b.dataset.seriesFormat)));
leagueRegisterButton?.addEventListener("click", leagueRegister);
wizardBackButton?.addEventListener("click", wizardBack);
document.querySelectorAll("[data-wizard-go]").forEach(b => b.addEventListener("click", () => { wizardGo(b.dataset.wizardGo); tg?.HapticFeedback?.selectionChanged(); }));
document.querySelector("#wizard-change-faceit")?.addEventListener("click", () => wizardGo("faceit"));
document.querySelectorAll(".wizard-format").forEach(b => b.addEventListener("click", () => { selectSeriesFormat(b.dataset.format); tg?.HapticFeedback?.selectionChanged(); }));
document.querySelector("#wizard-done-button")?.addEventListener("click", () => showLeagueSection("overview"));
document.querySelector("#wizard-share-button")?.addEventListener("click", () => shareLeagueInviteCode(document.querySelector("#wizard-done-code").textContent.trim()));
[[leagueRegisterFaceit, leagueRegister], [leagueJoinCodeInput, leagueJoinTeam], [leagueTeamName, leagueCreateTeam]].forEach(([input, action]) => input?.addEventListener("keydown", e => { if (e.key === "Enter") { e.preventDefault(); action(); } }));
// Wizard fields: live "n/max" counter and a filled state for the underline.
function updateFieldCounts() {
  document.querySelectorAll(".ed-field-count").forEach(node => {
    const input = document.getElementById(node.dataset.countFor);
    if (!input) return;
    node.textContent = `${input.value.length}/${input.maxLength}`;
    input.closest(".ed-field")?.classList.toggle("is-filled", input.value.trim().length > 0);
  });
}
[leagueRegisterFaceit, leagueJoinCodeInput, leagueTeamName].forEach(input => input?.addEventListener("input", updateFieldCounts));
leagueJoinCodeInput?.addEventListener("input", () => { leagueJoinCodeInput.value = leagueJoinCodeInput.value.toUpperCase(); });
leagueJoinButton?.addEventListener("click", leagueJoinTeam);
leagueCreateTeamButton?.addEventListener("click", leagueCreateTeam);
leagueStandingsTabs?.addEventListener("click", e => { const b = e.target.closest("button[data-standing-tab]"); if (!b) return; state.leagueStandingTab = b.dataset.standingTab; renderLeagueStandings(); tg?.HapticFeedback?.selectionChanged(); });
leagueMyTeamNode?.addEventListener("click", e => { const b = e.target.closest("button[data-team-id]"); if (b) openLeagueInvite(Number(b.dataset.teamId)); });
// Rows that jump to another tournament sub-tab (Сетка LIVE, Таблица, Заявка)
leagueView?.addEventListener("click", e => {
  const b = e.target.closest("[data-go-sub]"); if (!b) return;
  if (b.dataset.goSub === "live") showView(liveView); else showLeagueSection(b.dataset.goSub);
  tg?.HapticFeedback?.selectionChanged();
});
faceitHubBanner?.addEventListener("click", () => openExternal(faceitHubBanner.dataset.url));
leagueInviteClose?.addEventListener("click", closeLeagueInvite);
document.querySelector("#team-logo-input")?.addEventListener("change", async e => {
  const file = e.target.files?.[0]; e.target.value = "";
  if (!file) return;
  try { await uploadTeamLogo({ image: await fileToLogo(file) }); }
  catch { document.querySelector("#team-logo-note").textContent = "Не получилось открыть картинку. Попробуй PNG или JPG."; }
});
document.querySelector("#team-logo-remove")?.addEventListener("click", () => uploadTeamLogo({ remove: true }));
leagueInviteSheet?.addEventListener("click", e => { if (e.target === leagueInviteSheet) closeLeagueInvite(); });
leagueCopyCodeButton?.addEventListener("click", copyLeagueInviteCode);
leagueShareCodeButton?.addEventListener("click", shareLeagueInviteCode);
leaguePendingList?.addEventListener("click", e => { const b = e.target.closest("button[data-team-id]"); if (!b) return; leagueUpdateTeam(Number(b.dataset.teamId), b.dataset.status); });

load();

// /start бот (кнопка для капитанов в форме создания команды)
document.querySelector('#open-bot-start')?.addEventListener('click', () => {
  const tg = window?.Telegram?.WebApp;
  if (tg?.openTelegramLink) tg.openTelegramLink('https://t.me/HardPoint_bot?start=captain');
  else window.open('https://t.me/HardPoint_bot?start=captain', '_blank');
});
