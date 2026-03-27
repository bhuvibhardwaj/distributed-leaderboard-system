const state = {
  currentUser: sessionStorage.getItem("currentUser") || "",
  sessionToken: sessionStorage.getItem("sessionToken") || "",
  isAdmin: sessionStorage.getItem("isAdmin") === "true",
};

function persistState() {
  sessionStorage.setItem("currentUser", state.currentUser || "");
  sessionStorage.setItem("sessionToken", state.sessionToken || "");
  sessionStorage.setItem("isAdmin", String(state.isAdmin));
}

function currentPage() {
  return document.body ? document.body.dataset.page || "landing" : "landing";
}

function maybeReplacePath(targetPath) {
  try {
    if (window.location.pathname !== targetPath) {
      window.history.replaceState({}, "", targetPath);
    }
  } catch (error) {
    return;
  }
}

async function fetchJson(url, options) {
  const response = await fetch(url, options);
  let payload = null;

  try {
    payload = await response.json();
  } catch (error) {
    throw new Error("Invalid server response");
  }

  if (!response.ok) {
    throw new Error((payload && payload.message) || `HTTP ${response.status}`);
  }

  return payload;
}

function getById(id) {
  return document.getElementById(id);
}

function setStatus(id, text, kind = "") {
  const element = getById(id);
  if (!element) {
    return;
  }
  element.textContent = text;
  element.className = kind ? `status ${kind}` : "status";
}

function setAlert(id, message, kind = "info") {
  const element = getById(id);
  if (!element) {
    return;
  }
  element.textContent = message;
  element.className = `alert alert-${kind}`;
}

function toggleHidden(id, hidden) {
  const element = getById(id);
  if (!element) {
    return;
  }
  element.classList.toggle("hidden", hidden);
}

function formatValue(value) {
  if (value === undefined || value === null) {
    return "-";
  }
  if (typeof value === "object") {
    return JSON.stringify(value);
  }
  return String(value);
}

function formatLabel(value) {
  return String(value || "").replaceAll("_", " ");
}

function renderMetaLines(lines) {
  return `<div class="meta-lines">${lines.map((line) => `<div>${line}</div>`).join("")}</div>`;
}

function renderLeaderboard(rows) {
  const body = getById("leaderboard-body");
  if (!body) {
    return;
  }

  body.innerHTML = "";

  if (!Array.isArray(rows) || rows.length === 0) {
    body.innerHTML = `<tr><td colspan="3" class="empty">No players yet.</td></tr>`;
    return;
  }

  rows.forEach((row, index) => {
    const rank = row && row.rank !== undefined ? row.rank : "-";
    const username = row && row.username ? row.username : "Unknown";
    const score = row && row.score !== undefined ? row.score : "-";
    const tr = document.createElement("tr");
    if (index === 0) tr.className = "top-one";
    if (index === 1) tr.className = "top-two";
    if (index === 2) tr.className = "top-three";
    tr.innerHTML = `<td>${rank}</td><td>${username}</td><td>${score}</td>`;
    body.appendChild(tr);
  });
}

function renderMetricList(targetId, data) {
  const target = getById(targetId);
  if (!target) {
    return;
  }

  target.innerHTML = "";
  if (!data || typeof data !== "object" || Object.keys(data).length === 0) {
    target.innerHTML = `<div class="empty">No data available.</div>`;
    return;
  }

  Object.entries(data).forEach(([key, value]) => {
    const row = document.createElement("div");
    row.className = "metric-item";
    row.innerHTML = `<span class="metric-label">${formatLabel(key)}</span><span>${formatValue(value)}</span>`;
    target.appendChild(row);
  });
}

function renderCards(targetId, items, formatter, emptyMessage = "No data available.") {
  const target = getById(targetId);
  if (!target) {
    return;
  }

  target.innerHTML = "";
  if (!Array.isArray(items) || items.length === 0) {
    target.innerHTML = `<div class="empty">${emptyMessage}</div>`;
    return;
  }

  items.forEach((item) => {
    const div = document.createElement("div");
    div.className = targetId === "node-grid" ? "node-item" : "result-item";
    div.innerHTML = formatter(item || {});
    target.appendChild(div);
  });
}

function renderUsersTable(users, leaderboardRows) {
  const body = getById("users-table-body");
  if (!body) {
    return;
  }

  body.innerHTML = "";
  if (!Array.isArray(users) || users.length === 0) {
    body.innerHTML = `<tr><td colspan="3" class="empty">No users available.</td></tr>`;
    return;
  }

  const rankMap = new Map();
  if (Array.isArray(leaderboardRows)) {
    leaderboardRows.forEach((row) => {
      if (row && row.username) {
        rankMap.set(row.username, row.rank !== undefined ? row.rank : "-");
      }
    });
  }

  users.forEach((user) => {
    const username = user && user.username ? user.username : "Unknown";
    const score = user && user.score !== undefined ? user.score : "-";
    const rank = rankMap.has(username) ? rankMap.get(username) : "-";
    const tr = document.createElement("tr");
    tr.innerHTML = `<td>${username}</td><td>${score}</td><td>${rank}</td>`;
    body.appendChild(tr);
  });
}

function syncUserView() {
  const isLoggedIn = Boolean(state.sessionToken && state.currentUser);
  toggleHidden("auth-form-container", isLoggedIn);
  toggleHidden("auth-success-container", !isLoggedIn);
  toggleHidden("user-tools-section", !isLoggedIn);
  const currentUserName = getById("current-user-name");
  if (currentUserName) {
    currentUserName.textContent = state.currentUser || "User";
  }
}

function syncAdminView() {
  const isAdmin = Boolean(state.sessionToken && state.currentUser && state.isAdmin);
  toggleHidden("admin-auth-form-container", isAdmin);
  toggleHidden("admin-auth-success-container", !isAdmin);
  toggleHidden("admin-data-section", !isAdmin);
  toggleHidden("admin-tools-section", !isAdmin);
  const adminUserName = getById("admin-user-name");
  if (adminUserName) {
    adminUserName.textContent = state.currentUser || "Admin";
  }
}

async function loadOverviewForUserPage() {
  try {
    const response = await fetchJson("/api/overview");
    const leaderboard = response && Array.isArray(response.leaderboard) ? response.leaderboard : [];
    renderLeaderboard(leaderboard);
    setAlert("user-global-alert", "Leaderboard loaded.", "success");
  } catch (error) {
    renderLeaderboard([]);
    setAlert("user-global-alert", error.message || "Unable to load leaderboard", "info");
  }
}

async function loadOverviewForAdminPage() {
  try {
    const response = await fetchJson("/api/overview");
    renderMetricList("benchmark-metrics", response && response.benchmark ? response.benchmark : {});
  } catch (error) {
    return;
  }
}

async function handleUserRegister(event) {
  event.preventDefault();
  const usernameInput = getById("auth-username");
  const passwordInput = getById("auth-password");
  const username = usernameInput ? usernameInput.value : "";
  const password = passwordInput ? passwordInput.value : "";

  try {
    const response = await fetchJson("/api/auth/register", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username, password }),
    });
    setStatus("auth-status", (response && response.message) || "Registration successful", "ok");
  } catch (error) {
    setStatus("auth-status", error.message || "Registration failed", "error");
  }
}

async function handleUserLogin() {
  const usernameInput = getById("auth-username");
  const passwordInput = getById("auth-password");
  const username = usernameInput ? usernameInput.value : "";
  const password = passwordInput ? passwordInput.value : "";

  try {
    const response = await fetchJson("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username, password }),
    });

    if (!response || !response.data || !response.data.token) {
      setStatus("auth-status", "Login failed", "error");
      return;
    }
    if (!response.data.username) {
      setStatus("auth-status", "Login failed", "error");
      return;
    }

    state.currentUser = response.data.username;
    state.sessionToken = response.data.token;
    state.isAdmin = response.data.role === "admin";
    persistState();
    syncUserView();
    setStatus("auth-status", `Logged in as ${state.currentUser}`, "ok");

    if (usernameInput) usernameInput.value = "";
    if (passwordInput) passwordInput.value = "";
  } catch (error) {
    setStatus("auth-status", error.message || "Login failed", "error");
  }
}

function handleUserLogout() {
  state.currentUser = "";
  state.sessionToken = "";
  state.isAdmin = false;
  persistState();
  syncUserView();
  setStatus("auth-status", "", "");
  setStatus("score-status", "", "");
  setStatus("rank-status", "", "");
}

async function handleScoreSubmit(event) {
  event.preventDefault();

  if (!state.sessionToken) {
    setStatus("score-status", "Login failed", "error");
    return;
  }

  const scoreInput = getById("score-input");
  const score = scoreInput ? Number(scoreInput.value) : 0;

  try {
    const response = await fetchJson("/api/score", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ token: state.sessionToken, score }),
    });
    setStatus("score-status", (response && response.message) || "Score updated", "ok");
    if (scoreInput) {
      scoreInput.value = "";
    }
    await loadOverviewForUserPage();
  } catch (error) {
    setStatus("score-status", error.message || "Score submission failed", "error");
  }
}

async function handleRankLookup(event) {
  event.preventDefault();
  const form = new FormData(event.currentTarget);
  const username = form.get("username");

  try {
    const response = await fetchJson(`/api/rank?username=${encodeURIComponent(username || "")}`);
    if (!response || !response.data || response.data.rank === undefined) {
      setStatus("rank-status", "Rank not found", "error");
      return;
    }
    if (response.data.score === undefined) {
      setStatus("rank-status", "Score not found", "error");
      return;
    }
    if (!response.data.username) {
      setStatus("rank-status", "Player not found", "error");
      return;
    }
    setStatus("rank-status", `${response.data.username} is rank #${response.data.rank} with a score of ${response.data.score}.`, "ok");
  } catch (error) {
    setStatus("rank-status", error.message || "Unable to fetch rank", "error");
  }
}

async function handlePlayerSearch(event) {
  event.preventDefault();
  const form = new FormData(event.currentTarget);
  const query = form.get("query");

  try {
    const response = await fetchJson(`/api/search?q=${encodeURIComponent(query || "")}`);
    const results = response && Array.isArray(response.data) ? response.data : [];
    renderCards(
      "search-results",
      results,
      (item) => {
        const username = item && item.username ? item.username : "Unknown";
        const rank = item && item.rank !== undefined ? item.rank : "-";
        const score = item && item.score !== undefined ? item.score : "-";
        return `<strong>${username}</strong>${renderMetaLines([`Rank: ${rank}`, `Score: ${score}`])}`;
      },
      "No matching players found.",
    );
  } catch (error) {
    renderCards("search-results", [], () => "", error.message || "Search failed");
  }
}

async function handleAdminLogin(event) {
  event.preventDefault();
  const usernameInput = getById("admin-username");
  const passwordInput = getById("admin-password");
  const username = usernameInput ? usernameInput.value : "";
  const password = passwordInput ? passwordInput.value : "";

  try {
    const response = await fetchJson("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username, password }),
    });

    if (!response || !response.data || !response.data.token) {
      setStatus("admin-status", "Login failed", "error");
      return;
    }
    if (!response.data.username) {
      setStatus("admin-status", "Login failed", "error");
      return;
    }
    if (response.data.role !== "admin") {
      setStatus("admin-status", "Admin login failed", "error");
      return;
    }

    state.currentUser = response.data.username;
    state.sessionToken = response.data.token;
    state.isAdmin = true;
    persistState();
    syncAdminView();
    setStatus("admin-status", `Logged in as ${state.currentUser}`, "ok");
    setAlert("admin-global-alert", "Admin session active.", "success");

    if (usernameInput) usernameInput.value = "";
    if (passwordInput) passwordInput.value = "";
  } catch (error) {
    setStatus("admin-status", error.message || "Login failed", "error");
  }
}

function handleAdminLogout() {
  state.currentUser = "";
  state.sessionToken = "";
  state.isAdmin = false;
  persistState();
  syncAdminView();
  setStatus("admin-status", "", "");
  setAlert("admin-global-alert", "Admin login required.", "info");
}

async function loadAdminMetrics() {
  if (!state.isAdmin || !state.sessionToken) {
    setStatus("admin-status", "Admin login required", "error");
    return;
  }

  try {
    const response = await fetchJson(`/api/admin/metrics?token=${encodeURIComponent(state.sessionToken)}`);
    const clusterNode = response && response.cluster_node ? response.cluster_node : {};
    const balancer = response && response.balancer ? response.balancer : {};
    const nodes = response && Array.isArray(response.nodes) ? response.nodes : [];

    renderMetricList("balancer-metrics", {
      active_connections: clusterNode.active_connections,
      requests_per_second: clusterNode.requests_per_second,
      uptime_seconds: clusterNode.uptime_seconds,
      total_requests: clusterNode.total_requests,
      balancer_connections_per_second: balancer.connections_per_second,
    });

    renderCards(
      "node-grid",
      nodes,
      (item) => {
        if (item && item.error) {
          return `<strong>${item.address || "Unknown node"}</strong><div class="error">${item.error}</div>`;
        }

        return `
          <strong>${(item && (item.node_id || item.address)) || "Unknown node"}</strong>
          ${renderMetaLines([
            `Active connections: ${item && item.metrics && item.metrics.active_connections !== undefined ? item.metrics.active_connections : "-"}`,
            `Requests per second: ${item && item.metrics && item.metrics.requests_per_second !== undefined ? item.metrics.requests_per_second : "-"}`,
            `Uptime: ${item && item.metrics && item.metrics.uptime_seconds !== undefined ? item.metrics.uptime_seconds : "-"}`,
          ])}
        `;
      },
      "No node data available.",
    );

    setStatus("admin-status", "Cluster metrics loaded", "ok");
  } catch (error) {
    setStatus("admin-status", error.message || "Unable to load metrics", "error");
  }
}

async function loadAdminUsers() {
  if (!state.isAdmin || !state.sessionToken) {
    setStatus("admin-status", "Admin login required", "error");
    return;
  }

  try {
    const [usersResponse, overviewResponse] = await Promise.all([
      fetchJson(`/api/admin/users?token=${encodeURIComponent(state.sessionToken)}`),
      fetchJson("/api/overview"),
    ]);

    const users = usersResponse && Array.isArray(usersResponse.data) ? usersResponse.data : [];
    const leaderboard = overviewResponse && Array.isArray(overviewResponse.leaderboard) ? overviewResponse.leaderboard : [];
    renderUsersTable(users, leaderboard);
  } catch (error) {
    renderUsersTable([], []);
    setStatus("admin-status", error.message || "Unable to load users", "error");
  }
}

async function loadAbnormalScores() {
  if (!state.isAdmin || !state.sessionToken) {
    setStatus("admin-status", "Admin login required", "error");
    return;
  }

  const thresholdInput = getById("abnormal-threshold");
  const threshold = thresholdInput ? thresholdInput.value : "100000";

  try {
    const response = await fetchJson(`/api/admin/abnormal?token=${encodeURIComponent(state.sessionToken)}&threshold=${encodeURIComponent(threshold)}`);
    const items = response && Array.isArray(response.data) ? response.data : [];
    renderCards(
      "abnormal-list",
      items,
      (item) => `<strong>${item && item.username ? item.username : "Unknown user"}</strong>${renderMetaLines([`Score: ${item && item.score !== undefined ? item.score : "-"}`, `Updated: ${item && item.updated_at ? item.updated_at : "-"}`])}`,
      "No abnormal scores detected.",
    );
  } catch (error) {
    renderCards("abnormal-list", [], () => "", error.message || "Unable to load abnormal scores");
  }
}

async function handleResetScore(event) {
  event.preventDefault();

  if (!state.isAdmin || !state.sessionToken) {
    setStatus("admin-status", "Admin login required", "error");
    return;
  }

  const form = new FormData(event.currentTarget);
  const username = form.get("username");

  try {
    const response = await fetchJson("/api/admin/reset-score", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ token: state.sessionToken, username }),
    });
    setStatus("admin-status", (response && response.message) || "Score reset", "ok");
    event.currentTarget.reset();
    await loadAdminUsers();
  } catch (error) {
    setStatus("admin-status", error.message || "Unable to reset score", "error");
  }
}

async function handleDeleteUser(event) {
  event.preventDefault();

  if (!state.isAdmin || !state.sessionToken) {
    setStatus("admin-status", "Admin login required", "error");
    return;
  }

  const form = new FormData(event.currentTarget);
  const username = form.get("username");

  try {
    const response = await fetchJson("/api/admin/delete-user", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ token: state.sessionToken, username }),
    });
    setStatus("admin-status", (response && response.message) || "User deleted", "ok");
    event.currentTarget.reset();
    await loadAdminUsers();
  } catch (error) {
    setStatus("admin-status", error.message || "Unable to delete user", "error");
  }
}

function bindLandingPage() {
  maybeReplacePath("/");
}

function bindUserPage() {
  maybeReplacePath("/user");
  syncUserView();

  const authForm = getById("auth-form");
  const loginButton = getById("login-button");
  const logoutButton = getById("logout-button");
  const scoreForm = getById("score-form");
  const rankForm = getById("rank-form");
  const searchForm = getById("search-form");
  const refreshButton = getById("refresh-button");

  if (authForm) authForm.addEventListener("submit", handleUserRegister);
  if (loginButton) loginButton.addEventListener("click", handleUserLogin);
  if (logoutButton) logoutButton.addEventListener("click", handleUserLogout);
  if (scoreForm) scoreForm.addEventListener("submit", handleScoreSubmit);
  if (rankForm) rankForm.addEventListener("submit", handleRankLookup);
  if (searchForm) searchForm.addEventListener("submit", handlePlayerSearch);
  if (refreshButton) refreshButton.addEventListener("click", loadOverviewForUserPage);

  loadOverviewForUserPage();
}

function bindAdminPage() {
  maybeReplacePath("/admin");
  syncAdminView();

  const authForm = getById("admin-auth-form");
  const logoutButton = getById("admin-logout-button");
  const loadUsersButton = getById("load-users");
  const loadAbnormalButton = getById("load-abnormal");
  const loadMetricsButton = getById("load-admin-data");
  const resetForm = getById("reset-score-form");
  const deleteUserForm = getById("delete-user-form");

  if (authForm) authForm.addEventListener("submit", handleAdminLogin);
  if (logoutButton) logoutButton.addEventListener("click", handleAdminLogout);
  if (loadUsersButton) loadUsersButton.addEventListener("click", loadAdminUsers);
  if (loadAbnormalButton) loadAbnormalButton.addEventListener("click", loadAbnormalScores);
  if (loadMetricsButton) loadMetricsButton.addEventListener("click", loadAdminMetrics);
  if (resetForm) resetForm.addEventListener("submit", handleResetScore);
  if (deleteUserForm) deleteUserForm.addEventListener("submit", handleDeleteUser);

  loadOverviewForAdminPage();
}

const page = currentPage();
if (page === "landing") {
  bindLandingPage();
}
if (page === "user") {
  bindUserPage();
}
if (page === "admin") {
  bindAdminPage();
}
