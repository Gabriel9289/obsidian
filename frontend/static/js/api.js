const API = "http://127.0.0.1:8000";

// --- Storage ||||||||||||||-
const getToken      = ()  => localStorage.getItem("ob_token");
const setToken      = (t) => localStorage.setItem("ob_token", t);
const getUser       = ()  => JSON.parse(localStorage.getItem("ob_user")    || "null");
const setUser       = (u) => localStorage.setItem("ob_user",    JSON.stringify(u));
const getProfile    = ()  => JSON.parse(localStorage.getItem("ob_profile") || "null");
const setProfile    = (p) => localStorage.setItem("ob_profile", JSON.stringify(p));
const clearAuth     = ()  => {
  localStorage.removeItem("ob_token");
  localStorage.removeItem("ob_user");
  localStorage.removeItem("ob_profile");
};
const isLoggedIn    = () => !!getToken();
const hasProfile    = () => !!getProfile();

const authHeaders   = () => ({ "Authorization": `Bearer ${getToken()}` });
const jsonHeaders   = () => ({
  "Content-Type":  "application/json",
  "Authorization": `Bearer ${getToken()}`
});

// --- Auth ||||||||||||||----
async function apiRegister(email, password) {
  const r = await fetch(`${API}/auth/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password })
  });
  return [r.status, await r.json()];
}

async function apiLogin(email, password) {
  const r = await fetch(`${API}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password })
  });
  return [r.status, await r.json()];
}

async function apiMe() {
  const r = await fetch(`${API}/auth/me`, { headers: authHeaders() });
  return [r.status, await r.json()];
}

async function apiGetProfiles() {
  const r = await fetch(`${API}/auth/profiles`, { headers: authHeaders() });
  return [r.status, await r.json()];
}

async function apiCreateProfile(name, is_kids = false) {
  const r = await fetch(`${API}/auth/profiles`, {
    method: "POST", headers: jsonHeaders(),
    body: JSON.stringify({ name, is_kids })
  });
  return [r.status, await r.json()];
}

async function apiDeleteProfile(id) {
  const r = await fetch(`${API}/auth/profiles/${id}`, {
    method: "DELETE", headers: authHeaders()
  });
  return r.status;
}

// --- Subscriptions -------------------
async function apiGetPlans() {
  const r = await fetch(`${API}/subscriptions/plans`);
  return [r.status, await r.json()];
}

async function apiSubscribe(plan) {
  const r = await fetch(`${API}/subscriptions/subscribe`, {
    method: "POST", headers: jsonHeaders(),
    body: JSON.stringify({ plan })
  });
  return [r.status, await r.json()];
}

async function apiGetMySubscription() {
  const r = await fetch(`${API}/subscriptions/me`, { headers: authHeaders() });
  return [r.status, await r.json()];
}

// --- Content ||||||||||||||-
async function apiGetContent(params = {}) {
  const profile = getProfile();
  if (profile) params.profile_id = profile.id;
  const q = new URLSearchParams(params).toString();
  const r = await fetch(`${API}/content/?${q}`, { headers: authHeaders() });
  return [r.status, await r.json()];
}

async function apiGetContentById(id) {
  const profile = getProfile();
  const q = profile ? `?profile_id=${profile.id}` : "";
  const r = await fetch(`${API}/content/${id}${q}`, { headers: authHeaders() });
  return [r.status, await r.json()];
}

async function apiGetFeatured() {
  const profile = getProfile();
  const q = profile ? `?profile_id=${profile.id}` : "";
  const r = await fetch(`${API}/content/featured${q}`, { headers: authHeaders() });
  return [r.status, await r.json()];
}

async function apiGetNewReleases() {
  const profile = getProfile();
  const q = profile ? `?profile_id=${profile.id}` : "";
  const r = await fetch(`${API}/content/new-releases${q}`, { headers: authHeaders() });
  return [r.status, await r.json()];
}

async function apiGetGenres() {
  const r = await fetch(`${API}/content/genres`);
  return [r.status, await r.json()];
}

async function apiGetByGenre(genre) {
  const profile = getProfile();
  const q = profile ? `?profile_id=${profile.id}` : "";
  const r = await fetch(
    `${API}/content/by-genre/${encodeURIComponent(genre)}${q}`,
    { headers: authHeaders() }
  );
  return [r.status, await r.json()];
}

// --- Watchlist & History -------------
async function apiUpdateProgress(contentId, progress, episodeId = null) {
  const profile = getProfile();
  if (!profile) return;
  const body = { profile_id: profile.id, progress };
  if (episodeId) body.episode_id = episodeId;
  const r = await fetch(`${API}/me/content/${contentId}/progress`, {
    method: "POST", headers: jsonHeaders(), body: JSON.stringify(body)
  });
  return [r.status, await r.json()];
}

async function apiGetContinueWatching() {
  const profile = getProfile();
  if (!profile) return [200, []];
  const r = await fetch(
    `${API}/me/continue-watching?profile_id=${profile.id}`,
    { headers: authHeaders() }
  );
  return [r.status, await r.json()];
}

async function apiToggleWatchlist(contentId) {
  const profile = getProfile();
  if (!profile) return;
  const r = await fetch(
    `${API}/me/content/${contentId}/watchlist?profile_id=${profile.id}`,
    { method: "POST", headers: authHeaders() }
  );
  return [r.status, await r.json()];
}

async function apiGetWatchlist() {
  const profile = getProfile();
  if (!profile) return [200, []];
  const r = await fetch(
    `${API}/me/watchlist?profile_id=${profile.id}`,
    { headers: authHeaders() }
  );
  return [r.status, await r.json()];
}

async function apiRateContent(contentId, score, review = null) {
  const profile = getProfile();
  if (!profile) return;
  const r = await fetch(`${API}/me/content/${contentId}/rate`, {
    method: "POST", headers: jsonHeaders(),
    body: JSON.stringify({ profile_id: profile.id, score, review })
  });
  return [r.status, await r.json()];
}

async function apiGetRatings(contentId) {
  const r = await fetch(
    `${API}/me/content/${contentId}/ratings`,
    { headers: authHeaders() }
  );
  return [r.status, await r.json()];
}

// --- Recommendations -----------------
async function apiGetRecommendations() {
  const profile = getProfile();
  if (!profile) return [200, []];
  const r = await fetch(
    `${API}/recommendations/for-you?profile_id=${profile.id}`,
    { headers: authHeaders() }
  );
  return [r.status, await r.json()];
}

async function apiBecauseYouWatched(contentId) {
  const profile = getProfile();
  if (!profile) return [200, { recommendations: [] }];
  const r = await fetch(
    `${API}/recommendations/because-you-watched/${contentId}?profile_id=${profile.id}`,
    { headers: authHeaders() }
  );
  return [r.status, await r.json()];
}

async function apiGetTrending() {
  const profile = getProfile();
  if (!profile) return [200, []];
  const r = await fetch(
    `${API}/recommendations/trending?profile_id=${profile.id}`,
    { headers: authHeaders() }
  );
  return [r.status, await r.json()];
}

async function apiGetTopRated() {
  const profile = getProfile();
  if (!profile) return [200, []];
  const r = await fetch(
    `${API}/recommendations/top-rated?profile_id=${profile.id}`,
    { headers: authHeaders() }
  );
  return [r.status, await r.json()];
}

// --- UI Helpers ----====
function showToast(msg, type = "") {
  let el = document.getElementById("toast");
  if (!el) {
    el = document.createElement("div");
    el.id = "toast"; el.className = "toast";
    document.body.appendChild(el);
  }
  el.textContent = msg;
  el.className   = `toast ${type} show`;
  setTimeout(() => el.className = `toast ${type}`, 2800);
}

function planBadgeHTML(plan) {
  const labels = { free: "FREE", basic: "BASIC", standard: "STD", premium: "4K" };
  return `<span class="plan-badge plan-${plan}">${labels[plan] || plan}</span>`;
}

function starsHTML(score) {
  return Array.from({length: 5}, (_, i) =>
    `<span class="star ${i < score ? 'filled' : ''}">★</span>`
  ).join("");
}

function formatDuration(mins) {
  if (!mins) return "";
  const h = Math.floor(mins / 60);
  const m = mins % 60;
  return h ? `${h}h ${m}m` : `${m}m`;
}

function contentCardHTML(c, wide = false) {
  const cardClass = wide ? "content-card-wide" : "content-card";
  const planMap   = { free: "", basic: "BASIC", standard: "STD", premium: "4K" };
  const planLabel = planMap[c.min_plan] || "";

  return `
    <div class="${cardClass}" onclick="window.location.href='watch.html?id=${c.id}'">
      <div class="content-card-thumb">
        ${c.poster_url
          ? `<img src="${c.poster_url}" alt="${c.title}"
                  onerror="this.style.display='none'"/>`
          : "🎬"}
        ${c.my_progress
          ? `<div class="card-progress">
               <div class="card-progress-fill"
                    style="width:${c.my_progress}%"></div>
             </div>`
          : ""}
        <div class="card-type-badge">${c.content_type}</div>
        ${planLabel
          ? `<div class="card-plan-badge">${planLabel}</div>`
          : ""}
        <div class="content-card-overlay">
          <button class="card-play-btn" onclick="event.stopPropagation();
                  window.location.href='watch.html?id=${c.id}'">▶</button>
          <div class="card-title">${c.title}</div>
          <div class="card-meta">
            ${c.release_year || ""}
            ${c.avg_rating
              ? ` · ★ ${c.avg_rating}`
              : ""}
          </div>
        </div>
      </div>
    </div>`;
}

function contentRowHTML(title, items, wide = false, seeAllUrl = null) {
  if (!items || !items.length) return "";
  const seeAll = seeAllUrl
    ? `<span onclick="window.location.href='${seeAllUrl}'">See all</span>`
    : "";
  return `
    <div class="content-section">
      <div class="section-title">${title} ${seeAll}</div>
      <div class="content-row">
        ${items.map(c => contentCardHTML(c, wide)).join("")}
      </div>
    </div>`;
}

function closeModal(id, e) {
  if (e.target.id === id)
    document.getElementById(id).style.display = "none";
}

function logout() {
  clearAuth();
  window.location.href = "login.html";
}