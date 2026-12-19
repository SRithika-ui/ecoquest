/* EcoQuest AI – Main Frontend Controller */

(() => {
  const state = {
    user: null,
    colleges: [],
    challenges: [],
    selectedChallengeId: "",
    selectedFile: null,
    activeQuiz: null,
    quizAnswers: {},
    currentView: "dashboard",
  };

  const VIEW_META = {
    dashboard: ["Student Dashboard", "Your daily green progress, XP level, and recent verified quests"],
    challenges: ["Daily Challenges & AI Verify", "Upload photo proof and let Python CV verify your eco-activity"],
    impact: ["Environmental Impact Dashboard", "Real-time campus CO₂ offset, waste diversion, and conservation analytics"],
    leaderboard: ["Leaderboards & College Wars", "Live student rankings and college-versus-college sustainability standings"],
    quiz: ["AI Eco Quiz Arena", "Dynamic environmental science quizzes with instant scoring and explanations"],
    rewards: ["Badges & Eco Rewards", "Unlock achievement badges and redeem EcoPoints for green perks"],
    admin: ["Admin Control Panel", "Manage enrolled students, colleges, and moderate AI photo verifications"],
  };

  const $ = (sel) => document.querySelector(sel);
  const $$ = (sel) => Array.from(document.querySelectorAll(sel));

  function esc(val) {
    const d = document.createElement("div");
    d.textContent = String(val ?? "");
    return d.innerHTML;
  }

  function showToast(msg, type = "info") {
    const box = $("#toast-container");
    const el = document.createElement("div");
    el.className = `toast ${type === "error" ? "error" : ""}`;
    el.textContent = msg;
    box.appendChild(el);
    setTimeout(() => el.remove(), 4200);
  }

  function formatDate(iso) {
    if (!iso) return "";
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return iso;
    return d.toLocaleDateString(undefined, { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
  }

  // ------------------------------------------------------------------
  // Initialization & Auth Flow
  // ------------------------------------------------------------------

  async function init() {
    bindAuthEvents();
    bindNavEvents();
    bindChallengeEvents();
    bindLeaderboardEvents();
    bindQuizEvents();
    bindAdminEvents();
    bindModalEvents();

    await Promise.all([loadLandingStats(), loadColleges(), loadQuizTopics(), loadSystemPill()]);

    if (EcoAPI.getToken()) {
      try {
        const res = await EcoAPI.me();
        onAuthenticated(res.user, res.recent_submissions);
      } catch {
        EcoAPI.setToken("");
        showAuthView();
      }
    } else {
      showAuthView();
    }
  }

  async function loadLandingStats() {
    try {
      const data = await EcoAPI.getImpactDashboard();
      const t = data.platform_totals;
      $("#landing-co2").textContent = `${t.co2_kg} kg`;
      $("#landing-students").textContent = String(t.active_students);
      const cols = await EcoAPI.getColleges();
      $("#landing-colleges").textContent = String(cols.colleges.length);
    } catch {
      // Non-blocking on initial paint
    }
  }

  async function loadColleges() {
    try {
      const data = await EcoAPI.getColleges();
      state.colleges = data.colleges || [];
      const regSelect = $("#reg-college");
      const admSelect = $("#adm-stu-college");
      const lbFilter = $("#lb-college-filter");
      if (regSelect) {
        regSelect.innerHTML =
          state.colleges.map((c) => `<option value="${esc(c.id)}">${esc(c.mascot)} ${esc(c.name)}</option>`).join("") +
          `<option value="__new__">+ Add my college...</option>`;
      }
      if (admSelect) {
        admSelect.innerHTML = state.colleges
          .map((c) => `<option value="${esc(c.id)}">${esc(c.mascot)} ${esc(c.name)}</option>`)
          .join("");
      }
      if (lbFilter) {
        lbFilter.innerHTML =
          `<option value="">All Colleges</option>` +
          state.colleges.map((c) => `<option value="${esc(c.id)}">${esc(c.name)}</option>`).join("");
      }
    } catch {
      showToast("Failed to load colleges list.", "error");
    }
  }

  async function loadQuizTopics() {
    try {
      const data = await EcoAPI.getQuizTopics();
      const sel = $("#quiz-topic");
      sel.innerHTML = data.topics.map((t) => `<option value="${esc(t.id)}">${esc(t.label)}</option>`).join("");
    } catch {
      // ignore
    }
  }

  async function loadSystemPill() {
    try {
      const st = await EcoAPI.getSystemStatus();
      $("#status-pill-text").textContent = st.firebase_configured ? "Firebase Live" : "Local Store + AI";
    } catch {
      $("#status-pill-text").textContent = "Backend Connected";
    }
  }

  function showAuthView() {
    $("#auth-view").classList.remove("hidden");
    $("#app-shell").classList.add("hidden");
  }

  function showAppShell() {
    $("#auth-view").classList.add("hidden");
    $("#app-shell").classList.remove("hidden");
  }

  function bindAuthEvents() {
    const showAuthPanel = (panel) => {
      $("#login-form").classList.toggle("active", panel === "login");
      $("#register-form").classList.toggle("active", panel === "register");
      $("#admin-login-form").classList.toggle("active", panel === "admin");
    };

    $$(".auth-tab").forEach((tab) => {
      tab.addEventListener("click", () => {
        $$(".auth-tab").forEach((t) => t.classList.remove("active"));
        tab.classList.add("active");
        showAuthPanel(tab.dataset.authTab);
      });
    });

    $("#open-register-btn").addEventListener("click", () => {
      $$(".auth-tab").forEach((t) => t.classList.toggle("active", t.dataset.authTab === "login"));
      showAuthPanel("register");
    });

    $("#back-to-login-btn").addEventListener("click", () => {
      $$(".auth-tab").forEach((t) => t.classList.toggle("active", t.dataset.authTab === "login"));
      showAuthPanel("login");
    });

    $("#reg-college").addEventListener("change", (e) => {
      $("#new-college-wrap").classList.toggle("hidden", e.target.value !== "__new__");
    });

    $("#login-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      $("#login-error").classList.add("hidden");
      try {
        const res = await EcoAPI.login({
          email: $("#login-email").value.trim(),
          password: $("#login-password").value,
        });
        EcoAPI.setToken(res.token);
        onAuthenticated(res.user);
        showToast(`Welcome back, ${res.user.name}!`);
      } catch (err) {
        $("#login-error").textContent = err.message;
        $("#login-error").classList.remove("hidden");
      }
    });

    $("#demo-login-btn").addEventListener("click", async () => {
      $("#login-email").value = "maya@ecoquest.edu";
      $("#login-password").value = "EcoQuest123!";
      $("#login-form").dispatchEvent(new Event("submit"));
    });

    $("#register-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      $("#register-error").classList.add("hidden");
      const colChoice = $("#reg-college").value;
      const payload = {
        name: $("#reg-name").value.trim(),
        email: $("#reg-email").value.trim(),
        password: $("#reg-password").value,
        department: $("#reg-dept").value.trim() || "General Studies",
      };
      if (colChoice === "__new__") {
        payload.new_college_name = $("#reg-new-college").value.trim();
      } else {
        payload.college_id = colChoice;
      }

      try {
        const res = await EcoAPI.register(payload);
        EcoAPI.setToken(res.token);
        await loadColleges();
        onAuthenticated(res.user);
        showToast("Account created! +50 Welcome EcoPoints awarded.");
      } catch (err) {
        $("#register-error").textContent = err.message;
        $("#register-error").classList.remove("hidden");
      }
    });

    $("#admin-login-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      $("#admin-error").classList.add("hidden");
      try {
        const res = await EcoAPI.adminLogin({
          email: $("#admin-email").value.trim(),
          password: $("#admin-password").value,
        });
        EcoAPI.setToken(res.token);
        onAuthenticated(res.user);
        showToast(`Signed in as Administrator (${res.user.name}).`);
      } catch (err) {
        $("#admin-error").textContent = err.message;
        $("#admin-error").classList.remove("hidden");
      }
    });

    $("#demo-admin-btn").addEventListener("click", async () => {
      $("#admin-email").value = "admin@ecoquest.edu";
      $("#admin-password").value = "AdminQuest123!";
      $("#admin-login-form").dispatchEvent(new Event("submit"));
    });

    $("#logout-btn").addEventListener("click", () => {
      EcoAPI.setToken("");
      state.user = null;
      $("#nav-admin-btn").classList.add("hidden");
      showAuthView();
      showToast("Signed out of EcoQuest AI.");
    });
  }

  async function onAuthenticated(user, recentSubs = null) {
    state.user = user;
    showAppShell();
    renderUserChrome();
    const defaultView = user.role === "admin" ? "admin" : "dashboard";
    await switchView(defaultView, recentSubs);
  }

  function renderUserChrome() {
    const u = state.user;
    if (!u) return;
    const initials = u.name
      .split(" ")
      .filter(Boolean)
      .slice(0, 2)
      .map((s) => s[0].toUpperCase())
      .join("");
    $("#sidebar-avatar").textContent = initials || "EQ";
    $("#sidebar-name").textContent = u.name;
    $("#sidebar-college").textContent =
      u.role === "admin" ? "🛡️ System Administrator" : `${u.college_mascot || "🌿"} ${u.college_name}`;
    $("#topbar-points").textContent = String(u.points);
    $("#nav-admin-btn").classList.toggle("hidden", u.role !== "admin");
  }

  // ------------------------------------------------------------------
  // Navigation
  // ------------------------------------------------------------------

  function bindNavEvents() {
    $$(".nav-item").forEach((btn) => {
      btn.addEventListener("click", () => {
        switchView(btn.dataset.view);
        $("#sidebar").classList.remove("open");
      });
    });

    $$("[data-goto]").forEach((btn) => {
      btn.addEventListener("click", () => switchView(btn.dataset.goto));
    });

    $("#open-sidebar-btn").addEventListener("click", () => $("#sidebar").classList.add("open"));
    $("#close-sidebar-btn").addEventListener("click", () => $("#sidebar").classList.remove("open"));
  }

  async function switchView(viewName, preloadedSubs = null) {
    state.currentView = viewName;
    $$(".nav-item").forEach((n) => n.classList.toggle("active", n.dataset.view === viewName));
    $$(".view-panel").forEach((p) => p.classList.toggle("active", p.id === `view-${viewName}`));

    const [title, subtitle] = VIEW_META[viewName] || ["EcoQuest AI", ""];
    $("#view-title").textContent = title;
    $("#view-subtitle").textContent = subtitle;

    if (viewName === "dashboard") await loadDashboardView(preloadedSubs);
    if (viewName === "challenges") await loadChallengesView();
    if (viewName === "impact") await loadImpactView();
    if (viewName === "leaderboard") await loadLeaderboardView();
    if (viewName === "rewards") await loadRewardsView();
    if (viewName === "admin") await loadAdminView();
  }

  // ------------------------------------------------------------------
  // View 1: Student Dashboard
  // ------------------------------------------------------------------

  async function loadDashboardView(preloadedSubs = null) {
    const [meRes, chalRes, badgesRes] = await Promise.all([
      EcoAPI.me(),
      EcoAPI.getDailyChallenges(),
      EcoAPI.getBadges(),
    ]);
    state.user = meRes.user;
    state.challenges = chalRes.challenges;
    renderUserChrome();

    const u = state.user;
    const lvl = u.level;
    $("#dash-level-chip").textContent = `Level ${lvl.level} · ${lvl.title}`;
    $("#dash-greeting").textContent = `Welcome back, ${u.name.split(" ")[0]}!`;
    $("#dash-college-banner").textContent = `${u.college_mascot || "🌿"} ${u.college_name} · ${u.department}`;
    $("#dash-xp-label").textContent = `${u.points} EcoPoints`;
    $("#dash-xp-next").textContent =
      lvl.pts_to_next > 0 ? `${lvl.pts_to_next} pts to ${lvl.next_title}` : "Max Level Reached!";
    $("#dash-xp-fill").style.width = `${lvl.progress_pct}%`;

    $("#kpi-points").textContent = String(u.points);
    $("#kpi-streak").textContent = `${u.streak_days} day${u.streak_days === 1 ? "" : "s"}`;
    $("#kpi-co2").textContent = `${Number(u.impact?.co2_kg || 0).toFixed(1)} kg`;
    $("#kpi-rank").textContent = `#${u.rank}`;

    const featured = state.challenges.filter((c) => c.is_featured_daily).concat(state.challenges.filter((c) => !c.is_featured_daily)).slice(0, 3);
    $("#dash-challenges-list").innerHTML = featured
      .map(
        (c) => `
        <div class="list-row">
          <div>
            <strong>${esc(c.title)} ${c.is_featured_daily ? '<span class="tag tag-amber">1.25× Bonus</span>' : ""}</strong>
            <small>${esc(c.category_label)} · +${c.effective_points} pts</small>
          </div>
          <button class="btn btn-outline btn-sm" data-pick-challenge="${esc(c.id)}">
            ${c.completed_today ? "Done ✓" : "Verify"}
          </button>
        </div>`
      )
      .join("");

    $$("[data-pick-challenge]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        state.selectedChallengeId = btn.dataset.pickChallenge;
        await switchView("challenges");
      });
    });

    const subs = preloadedSubs || meRes.recent_submissions || [];
    if (!subs.length) {
      $("#dash-recent-subs").innerHTML = `<div class="empty-state"><p>No submissions yet. Upload your first eco-photo!</p></div>`;
    } else {
      $("#dash-recent-subs").innerHTML = subs
        .slice(0, 4)
        .map(
          (s) => `
          <div class="list-row">
            <div>
              <strong>${esc(s.challenge_title)}</strong>
              <small>${formatDate(s.created_at)} · AI Confidence ${s.confidence}%</small>
            </div>
            <span class="tag ${s.status === "verified" ? "tag-green" : "tag-red"}">
              ${s.status === "verified" ? `+${s.points_awarded} pts` : "Rejected"}
            </span>
          </div>`
        )
        .join("");
    }

    const unlocked = badgesRes.badges.filter((b) => b.unlocked);
    if (!unlocked.length) {
      $("#dash-badges-strip").innerHTML = `<p class="panel-sub">Complete your first verified quest or quiz to unlock badges!</p>`;
    } else {
      $("#dash-badges-strip").innerHTML = unlocked
        .map((b) => `<span class="tag tag-green">${b.icon} ${esc(b.name)}</span>`)
        .join("");
    }
  }

  // ------------------------------------------------------------------
  // View 2: Daily Challenges & AI Photo Verification
  // ------------------------------------------------------------------

  async function loadChallengesView() {
    const [chalRes, subRes] = await Promise.all([EcoAPI.getDailyChallenges(), EcoAPI.getMySubmissions()]);
    state.challenges = chalRes.challenges;
    $("#challenges-date-chip").textContent = `Daily Set · ${chalRes.date}`;

    if (!state.selectedChallengeId && state.challenges.length) {
      state.selectedChallengeId = state.challenges[0].id;
    }

    renderChallengesGrid();
    renderChallengeDropdown();
    renderSubmissionsHistory(subRes.submissions);
  }

  function renderChallengesGrid() {
    $("#challenges-grid").innerHTML = state.challenges
      .map((c) => {
        const selected = c.id === state.selectedChallengeId;
        return `
          <article class="challenge-card ${selected ? "selected" : ""}" data-chal-card="${esc(c.id)}">
            <div>
              <div class="challenge-top">
                <span class="tag ${c.is_featured_daily ? "tag-amber" : "tag-teal"}">
                  ${c.is_featured_daily ? "⭐ Daily 1.25×" : esc(c.difficulty)}
                </span>
                ${c.completed_today ? '<span class="tag tag-green">Verified Today ✓</span>' : ""}
              </div>
              <h4>${esc(c.title)}</h4>
              <p>${esc(c.description)}</p>
            </div>
            <div class="challenge-meta">
              <span>${esc(c.sdg)}</span>
              <strong>+${c.effective_points} pts</strong>
            </div>
          </article>`;
      })
      .join("");

    $$("[data-chal-card]").forEach((card) => {
      card.addEventListener("click", () => {
        state.selectedChallengeId = card.dataset.chalCard;
        renderChallengesGrid();
        $("#verify-challenge-select").value = state.selectedChallengeId;
        updateChallengeTip();
      });
    });
  }

  function renderChallengeDropdown() {
    const sel = $("#verify-challenge-select");
    sel.innerHTML = state.challenges
      .map((c) => `<option value="${esc(c.id)}">${esc(c.title)} (+${c.effective_points} pts)</option>`)
      .join("");
    if (state.selectedChallengeId) sel.value = state.selectedChallengeId;
    updateChallengeTip();
  }

  function updateChallengeTip() {
    const ch = state.challenges.find((c) => c.id === $("#verify-challenge-select").value);
    if (ch) {
      $("#verify-challenge-tip").innerHTML = `<strong>AI Photo Tip (${esc(ch.category_label)}):</strong> ${esc(ch.photo_prompt)}`;
    }
  }

  function bindChallengeEvents() {
    $("#verify-challenge-select").addEventListener("change", (e) => {
      state.selectedChallengeId = e.target.value;
      renderChallengesGrid();
      updateChallengeTip();
    });

    const dropzone = $("#dropzone");
    const fileInput = $("#photo-input");

    const handleFile = (file) => {
      if (!file) return;
      state.selectedFile = file;
      const reader = new FileReader();
      reader.onload = (ev) => {
        $("#photo-preview").src = ev.target.result;
        $("#photo-preview").classList.remove("hidden");
        $("#dropzone-placeholder").classList.add("hidden");
      };
      reader.readAsDataURL(file);
    };

    dropzone.addEventListener("click", () => fileInput.click());
    dropzone.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        fileInput.click();
      }
    });
    fileInput.addEventListener("change", (e) => handleFile(e.target.files[0]));

    dropzone.addEventListener("dragover", (e) => {
      e.preventDefault();
      dropzone.classList.add("dragover");
    });
    dropzone.addEventListener("dragleave", () => dropzone.classList.remove("dragover"));
    dropzone.addEventListener("drop", (e) => {
      e.preventDefault();
      dropzone.classList.remove("dragover");
      handleFile(e.dataTransfer.files[0]);
    });

    $("#verify-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      if (!state.selectedFile) {
        showToast("Please choose or drop an activity photo first.", "error");
        return;
      }

      const btn = $("#verify-submit-btn");
      btn.disabled = true;
      btn.textContent = "🔍 Running Python AI Classifier...";

      const fd = new FormData();
      fd.append("challenge_id", $("#verify-challenge-select").value);
      fd.append("notes", $("#verify-notes").value.trim());
      fd.append("photo", state.selectedFile);

      try {
        const res = await EcoAPI.submitActivity(fd);
        state.user = res.user;
        renderUserChrome();
        renderAiVerificationResult(res);
        await loadChallengesView();

        if (res.verification.verified) {
          const totalGain = res.points_awarded + (res.badge_bonus_points || 0);
          showToast(`Verified! +${totalGain} EcoPoints awarded!`);
          if (res.new_badges && res.new_badges.length) {
            res.new_badges.forEach((b) => showToast(`Badge Unlocked: ${b.icon} ${b.name} (+${b.points_bonus} pts)`));
          }
        } else {
          showToast("Photo did not match the selected challenge.", "error");
        }
      } catch (err) {
        showToast(err.message, "error");
      } finally {
        btn.disabled = false;
        btn.textContent = "🤖 Analyze Photo & Claim Points";
      }
    });
  }

  function renderAiVerificationResult(res) {
    const v = res.verification;
    const card = $("#ai-result-card");
    card.className = `ai-result-card ${v.verified ? "verified" : "rejected"}`;

    const probsHtml = (v.top_predictions || [])
      .map(
        (p) => `
        <div class="prob-bar-row">
          <div class="prob-bar-label">
            <span>${esc(p.label)}</span>
            <span>${p.confidence}%</span>
          </div>
          <div class="prob-track"><div class="prob-fill" style="width:${Math.min(100, p.confidence)}%"></div></div>
        </div>`
      )
      .join("");

    const signalsHtml = (v.visual_signals || []).map((s) => `<li>${esc(s)}</li>`).join("");

    card.innerHTML = `
      <div class="ai-result-header">
        <strong>${v.verified ? "✅ Activity Verified by AI!" : "❌ Verification Rejected"}</strong>
        <span class="tag ${v.verified ? "tag-green" : "tag-red"}">Target Match: ${v.target_confidence}%</span>
      </div>
      <p style="font-size:0.88rem; margin-bottom:8px;">
        ${
          v.verified
            ? `Awarded <strong>+${res.points_awarded} EcoPoints</strong>${
                res.badge_bonus_points ? ` (+${res.badge_bonus_points} badge bonus)` : ""
              }. Classified as <strong>${esc(v.predicted_label)}</strong>.`
            : esc(v.rejection_reason)
        }
      </p>
      ${probsHtml}
      ${signalsHtml ? `<ul class="signals-list">${signalsHtml}</ul>` : ""}
    `;
    card.classList.remove("hidden");
  }

  function renderSubmissionsHistory(subs) {
    const box = $("#my-submissions-list");
    if (!subs.length) {
      box.innerHTML = `<div class="empty-state"><p>No activity proofs uploaded yet.</p></div>`;
      return;
    }
    box.innerHTML = subs
      .map(
        (s) => `
        <div class="submission-card">
          ${
            s.image_url
              ? `<img class="submission-thumb" src="${esc(s.image_url)}" alt="${esc(s.challenge_title)}" loading="lazy" />`
              : `<div class="submission-thumb">🌿 Verified Seed Entry</div>`
          }
          <div class="submission-body">
            <div class="challenge-top">
              <span class="tag ${s.status === "verified" ? "tag-green" : "tag-red"}">
                ${s.status === "verified" ? `Verified · +${s.points_awarded} pts` : "Rejected"}
              </span>
              <small>${s.confidence}% AI</small>
            </div>
            <h4 style="margin-top:8px; font-size:0.95rem;">${esc(s.challenge_title)}</h4>
            <p style="font-size:0.8rem; color:var(--text-muted); margin-top:4px;">
              ${esc(s.notes || s.predicted_label || "")}
            </p>
            <small style="display:block; margin-top:6px; color:var(--text-muted);">${formatDate(s.created_at)}</small>
          </div>
        </div>`
      )
      .join("");
  }

  // ------------------------------------------------------------------
  // View 3: Environmental Impact Dashboard
  // ------------------------------------------------------------------

  async function loadImpactView() {
    const data = await EcoAPI.getImpactDashboard();
    const t = data.platform_totals;
    $("#imp-co2").textContent = `${t.co2_kg} kg`;
    $("#imp-waste").textContent = `${t.waste_kg} kg`;
    $("#imp-water").textContent = `${t.water_liters} L`;
    $("#imp-trees").textContent = String(t.trees_planted);
    $("#imp-commute").textContent = `${t.commute_km} km`;

    EcoCharts.renderTrendChart($("#trend-chart-container"), data.weekly_trend);
    EcoCharts.renderCategoryBreakdown($("#category-chart-container"), data.category_breakdown);

    const feed = data.recent_feed || [];
    $("#impact-feed-list").innerHTML = feed.length
      ? feed
          .map(
            (s) => `
          <div class="list-row">
            <div>
              <strong>${esc(s.user_name)} · ${esc(s.challenge_title)}</strong>
              <small>${esc(s.notes || s.predicted_label)} · ${formatDate(s.created_at)}</small>
            </div>
            <span class="tag tag-green">+${s.points_awarded} pts</span>
          </div>`
          )
          .join("")
      : `<div class="empty-state"><p>No verified actions logged yet.</p></div>`;
  }

  // ------------------------------------------------------------------
  // View 4: Leaderboard & College-vs-College Competition
  // ------------------------------------------------------------------

  function bindLeaderboardEvents() {
    $("#lb-search").addEventListener("input", refreshStudentLeaderboard);
    $("#lb-college-filter").addEventListener("change", refreshStudentLeaderboard);
  }

  async function loadLeaderboardView() {
    const [colRes] = await Promise.all([EcoAPI.getCollegeLeaderboard(), refreshStudentLeaderboard()]);
    const cols = colRes.colleges || [];
    $("#college-competition-list").innerHTML = cols
      .map(
        (c) => `
        <div class="college-card ${c.rank === 1 ? "rank-1" : ""}">
          <div class="college-head">
            <span class="tag ${c.rank === 1 ? "tag-amber" : "tag-teal"}">#${c.rank} ${c.rank === 1 ? "🏆 Leader" : esc(c.city)}</span>
            <strong>${c.total_points} pts</strong>
          </div>
          <div class="college-name">${esc(c.mascot)} ${esc(c.name)}</div>
          <div class="college-power-track">
            <div class="college-power-fill" style="width:${c.power_pct}%"></div>
          </div>
          <small style="color:var(--text-muted); font-size:0.8rem;">
            ${c.student_count} EcoWarriors · ${c.co2_kg} kg CO₂ · Avg ${c.avg_points_per_student} pts/student
          </small>
        </div>`
      )
      .join("");
  }

  async function refreshStudentLeaderboard() {
    const res = await EcoAPI.getStudentLeaderboard({
      college_id: $("#lb-college-filter").value,
      search: $("#lb-search").value.trim(),
    });
    const rows = res.leaderboard || [];
    const tbody = $("#student-leaderboard-body");
    if (!rows.length) {
      tbody.innerHTML = `<tr><td colspan="8" style="text-align:center; padding:24px;">No matching students found.</td></tr>`;
      return;
    }
    tbody.innerHTML = rows
      .map((r) => {
        const medal = r.rank === 1 ? "🥇" : r.rank === 2 ? "🥈" : r.rank === 3 ? "🥉" : `#${r.rank}`;
        const isMe = state.user && r.id === state.user.id;
        return `
          <tr class="${isMe ? "is-me" : ""}">
            <td>${medal}</td>
            <td>${esc(r.name)} ${isMe ? '<span class="tag tag-green">You</span>' : ""}</td>
            <td>${esc(r.college_name)}</td>
            <td>L${r.level} · ${esc(r.level_title)}</td>
            <td>${r.verified_count}</td>
            <td>🔥 ${r.streak_days}d</td>
            <td>${r.co2_kg} kg</td>
            <td><strong>${r.points}</strong></td>
          </tr>`;
      })
      .join("");
  }

  // ------------------------------------------------------------------
  // View 5: AI-Generated Environmental Quizzes
  // ------------------------------------------------------------------

  function bindQuizEvents() {
    $("#quiz-start-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const stage = $("#quiz-stage");
      stage.innerHTML = `<div class="empty-state"><span class="empty-emoji">⚡</span><h4>Synthesizing fresh AI questions...</h4></div>`;
      try {
        const quiz = await EcoAPI.generateQuiz({
          topic: $("#quiz-topic").value,
          difficulty: $("#quiz-difficulty").value,
          num_questions: Number($("#quiz-count").value),
        });
        state.activeQuiz = quiz;
        state.quizAnswers = {};
        renderActiveQuiz();
      } catch (err) {
        stage.innerHTML = `<div class="empty-state"><p>${esc(err.message)}</p></div>`;
      }
    });
  }

  function renderActiveQuiz() {
    const qz = state.activeQuiz;
    const stage = $("#quiz-stage");
    stage.innerHTML = `
      <div class="panel-header">
        <div>
          <h3>${esc(qz.topic_label)} (${esc(qz.difficulty.toUpperCase())})</h3>
          <p class="panel-sub">Generated by ${esc(qz.source_engine)} · ${qz.points_per_correct} pts per correct answer (+25 pts for 100%)</p>
        </div>
        <span class="tag tag-teal">${qz.questions.length} Questions</span>
      </div>
      <form id="quiz-answer-form">
        ${qz.questions
          .map(
            (q, idx) => `
          <div class="quiz-question-card">
            <h4>${idx + 1}. ${esc(q.question)}</h4>
            <div class="quiz-options">
              ${q.options
                .map(
                  (opt, oIdx) => `
                <label class="quiz-option-label" data-qid="${esc(q.id)}" data-oidx="${oIdx}">
                  <input type="radio" name="q_${esc(q.id)}" value="${oIdx}" required />
                  <span>${esc(opt)}</span>
                </label>`
                )
                .join("")}
            </div>
          </div>`
          )
          .join("")}
        <button type="submit" class="btn btn-primary btn-full">Submit Quiz &amp; Grade Answers</button>
      </form>
    `;

    $$(".quiz-option-label").forEach((lbl) => {
      lbl.addEventListener("click", () => {
        const qid = lbl.dataset.qid;
        const oidx = Number(lbl.dataset.oidx);
        state.quizAnswers[qid] = oidx;
        $$(`.quiz-option-label[data-qid="${qid}"]`).forEach((el) => el.classList.remove("selected"));
        lbl.classList.add("selected");
      });
    });

    $("#quiz-answer-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        const res = await EcoAPI.submitQuiz({
          quiz_id: qz.quiz_id,
          answers: state.quizAnswers,
        });
        state.user = res.user;
        renderUserChrome();
        renderQuizReview(res);
        showToast(`Quiz complete: ${res.score_pct}%! +${res.points_earned + (res.badge_bonus_points || 0)} pts`);
        if (res.new_badges && res.new_badges.length) {
          res.new_badges.forEach((b) => showToast(`Badge Unlocked: ${b.icon} ${b.name}!`));
        }
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  }

  function renderQuizReview(res) {
    const stage = $("#quiz-stage");
    stage.innerHTML = `
      <div class="panel-header">
        <div>
          <h3>Quiz Results: ${res.correct_count} / ${res.total} Correct (${res.score_pct}%)</h3>
          <p class="panel-sub">Earned +${res.points_earned} EcoPoints ${
      res.badge_bonus_points ? `(+${res.badge_bonus_points} badge bonus)` : ""
    }</p>
        </div>
        <span class="tag ${res.score_pct >= 80 ? "tag-green" : "tag-amber"}">${
      res.score_pct >= 80 ? "Eco Scholar!" : "Keep Learning"
    }</span>
      </div>
      ${res.review
        .map(
          (r, idx) => `
        <div class="quiz-review-item ${r.is_correct ? "correct" : "wrong"}">
          <strong>${idx + 1}. ${esc(r.question)}</strong>
          <p style="font-size:0.86rem; margin-top:6px;">
            Your answer: <strong>${
              r.selected_index !== null && r.selected_index !== undefined
                ? esc(r.options[r.selected_index])
                : "None"
            }</strong> ·
            Correct answer: <strong>${esc(r.options[r.correct_index])}</strong>
          </p>
          <p style="font-size:0.83rem; color:var(--text-muted); margin-top:4px;">💡 ${esc(r.explanation)}</p>
        </div>`
        )
        .join("")}
    `;
  }

  // ------------------------------------------------------------------
  // View 6: Badges & Rewards
  // ------------------------------------------------------------------

  async function loadRewardsView() {
    const [badgeRes, rewardRes] = await Promise.all([EcoAPI.getBadges(), EcoAPI.getRewards()]);
    $("#badges-summary-text").textContent = `Unlocked ${badgeRes.unlocked_count} of ${badgeRes.total_count} EcoQuest Badges`;

    $("#all-badges-grid").innerHTML = badgeRes.badges
      .map(
        (b) => `
        <div class="badge-card ${b.unlocked ? "unlocked" : "locked"}">
          <div class="challenge-top">
            <span class="badge-icon-lg">${b.icon}</span>
            <span class="tag ${b.unlocked ? "tag-green" : "tag-teal"}">${b.unlocked ? "Unlocked" : `+${b.points_bonus} pts`}</span>
          </div>
          <strong>${esc(b.name)}</strong>
          <small style="color:var(--text-muted);">${esc(b.description)}</small>
        </div>`
      )
      .join("");

    $("#rewards-available-pts").textContent = String(rewardRes.available_points);
    $("#rewards-catalog-grid").innerHTML = rewardRes.rewards
      .map(
        (rw) => `
        <div class="reward-card">
          <div>
            <div class="challenge-top">
              <span style="font-size:1.6rem;">${rw.icon}</span>
              <span class="tag tag-amber">${rw.cost} pts</span>
            </div>
            <h4 style="margin-top:6px;">${esc(rw.title)}</h4>
            <p style="font-size:0.82rem; color:var(--text-muted); margin-top:4px;">${esc(rw.description)}</p>
          </div>
          <button
            class="btn btn-outline btn-sm"
            data-redeem-id="${esc(rw.id)}"
            ${rewardRes.available_points < rw.cost ? "disabled" : ""}
          >
            ${rewardRes.available_points < rw.cost ? "Need More Points" : "Redeem Voucher"}
          </button>
        </div>`
      )
      .join("");

    $$("[data-redeem-id]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          const res = await EcoAPI.redeemReward(btn.dataset.redeemId);
          state.user = res.user;
          renderUserChrome();
          showToast(`Redeemed! Voucher code: ${res.redemption.voucher_code}`);
          await loadRewardsView();
        } catch (err) {
          showToast(err.message, "error");
        }
      });
    });

    const reds = rewardRes.redemptions || [];
    $("#redemptions-list").innerHTML = reds.length
      ? reds
          .map(
            (r) => `
          <div class="list-row">
            <div>
              <strong>${esc(r.reward_title)}</strong>
              <small>${formatDate(r.created_at)} · -${r.cost} pts</small>
            </div>
            <span class="tag tag-green">${esc(r.voucher_code)}</span>
          </div>`
          )
          .join("")
      : `<div class="empty-state"><p>No rewards redeemed yet. Earn EcoPoints to unlock perks!</p></div>`;
  }

  // ------------------------------------------------------------------
  // View 7: Admin Control Panel
  // ------------------------------------------------------------------

  function bindAdminEvents() {
    $("#admin-add-student-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        const res = await EcoAPI.adminCreateStudent({
          name: $("#adm-stu-name").value.trim(),
          email: $("#adm-stu-email").value.trim(),
          password: $("#adm-stu-password").value,
          college_id: $("#adm-stu-college").value,
          department: $("#adm-stu-dept").value.trim() || "General Studies",
        });
        e.target.reset();
        showToast(`Enrolled student ${res.student.name}!`);
        await loadAdminView();
      } catch (err) {
        showToast(err.message, "error");
      }
    });

    $("#admin-add-college-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        const res = await EcoAPI.adminCreateCollege({
          name: $("#adm-col-name").value.trim(),
          city: $("#adm-col-city").value.trim() || "Campus",
          mascot: $("#adm-col-mascot").value.trim() || "🌿",
        });
        e.target.reset();
        $("#adm-col-mascot").value = "🌿";
        await loadColleges();
        showToast(`Added college: ${res.college.name}`);
        await loadAdminView();
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  }

  async function loadAdminView() {
    try {
      const data = await EcoAPI.getAdminOverview();
      const s = data.summary;
      $("#adm-kpi-students").textContent = String(s.total_students);
      $("#adm-kpi-colleges").textContent = String(s.total_colleges);
      $("#adm-kpi-subs").textContent = String(s.total_submissions);
      $("#adm-kpi-verified").textContent = String(s.verified_submissions);
      $("#adm-kpi-rejected").textContent = String(s.rejected_submissions);

      const subsBody = $("#admin-submissions-body");
      if (!data.submissions.length) {
        subsBody.innerHTML = `<tr><td colspan="7" style="text-align:center; padding:20px;">No submissions yet.</td></tr>`;
      } else {
        subsBody.innerHTML = data.submissions
          .map(
            (sub) => `
            <tr>
              <td>${esc(sub.user_name)}</td>
              <td>${esc(sub.challenge_title)}</td>
              <td>${esc(sub.predicted_label || "-")}</td>
              <td>${sub.confidence ?? 0}%</td>
              <td>
                <span class="tag ${sub.status === "verified" ? "tag-green" : "tag-red"}">
                  ${esc(sub.status)}
                </span>
              </td>
              <td><strong>${sub.points_awarded || 0}</strong></td>
              <td>
                <div style="display:flex; gap:6px;">
                  ${
                    sub.status !== "verified"
                      ? `<button class="btn btn-outline btn-sm" data-adm-review="${esc(sub.id)}" data-decision="verified">Approve</button>`
                      : ""
                  }
                  ${
                    sub.status !== "rejected"
                      ? `<button class="btn btn-outline btn-sm" data-adm-review="${esc(sub.id)}" data-decision="rejected">Reject</button>`
                      : ""
                  }
                </div>
              </td>
            </tr>`
          )
          .join("");
      }

      $$("[data-adm-review]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          try {
            await EcoAPI.adminReviewSubmission(btn.dataset.admReview, btn.dataset.decision);
            showToast(`Submission marked as ${btn.dataset.decision}.`);
            await loadAdminView();
          } catch (err) {
            showToast(err.message, "error");
          }
        });
      });

      const stuBody = $("#admin-students-body");
      stuBody.innerHTML = data.students
        .map(
          (st) => `
          <tr>
            <td>${esc(st.name)}</td>
            <td>${esc(st.email)}</td>
            <td>${esc(st.college_name)}</td>
            <td>${esc(st.department)}</td>
            <td>${st.verified_count}</td>
            <td><strong>${st.points}</strong></td>
          </tr>`
        )
        .join("");
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  // ------------------------------------------------------------------
  // System & Firebase Modal
  // ------------------------------------------------------------------

  function bindModalEvents() {
    $("#system-status-btn").addEventListener("click", async () => {
      $("#system-modal").classList.remove("hidden");
      try {
        const st = await EcoAPI.getSystemStatus();
        $("#system-modal-body").innerHTML = `
          <div class="compact-list">
            <div class="list-row"><strong>Database</strong><span>${esc(st.database_backend)}</span></div>
            <div class="list-row"><strong>Media Storage</strong><span>${esc(st.storage_backend)}</span></div>
            <div class="list-row"><strong>Image AI</strong><span>${esc(st.ai_classifier)}</span></div>
            <div class="list-row"><strong>Quiz Engine</strong><span>${esc(st.quiz_engine)}</span></div>
            <div class="list-row"><strong>Students / Colleges</strong><span>${st.registered_students} / ${st.participating_colleges}</span></div>
          </div>
          <p style="font-size:0.82rem; color:var(--text-muted); margin-top:14px;">
            ${
              st.firebase_configured
                ? "✅ Connected live to Firebase Firestore & Firebase Storage."
                : "💡 Running in local Firestore-compatible mode. To connect your Firebase project, place <code>firebase_credentials.json</code> in the project root and set <code>FIREBASE_STORAGE_BUCKET</code>."
            }
          </p>
        `;
      } catch (err) {
        $("#system-modal-body").textContent = err.message;
      }
    });

    $("#close-system-modal").addEventListener("click", () => $("#system-modal").classList.add("hidden"));
    $("#system-modal").addEventListener("click", (e) => {
      if (e.target.id === "system-modal") $("#system-modal").classList.add("hidden");
    });
  }

  document.addEventListener("DOMContentLoaded", init);
})();
