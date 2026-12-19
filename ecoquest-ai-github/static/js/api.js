/* EcoQuest AI – REST API Client */

window.EcoAPI = (() => {
  const TOKEN_KEY = "ecoquest_token";

  function getToken() {
    return localStorage.getItem(TOKEN_KEY) || "";
  }

  function setToken(token) {
    if (token) {
      localStorage.setItem(TOKEN_KEY, token);
    } else {
      localStorage.removeItem(TOKEN_KEY);
    }
  }

  async function request(path, options = {}) {
    const headers = new Headers(options.headers || {});
    const token = getToken();
    if (token) {
      headers.set("Authorization", `Bearer ${token}`);
    }
    if (!(options.body instanceof FormData) && options.body && !headers.has("Content-Type")) {
      headers.set("Content-Type", "application/json");
    }

    const response = await fetch(path, { ...options, headers });
    const contentType = response.headers.get("content-type") || "";
    const data = contentType.includes("application/json")
      ? await response.json()
      : { error: await response.text() };

    if (!response.ok) {
      const err = new Error(data.error || `Request failed (${response.status})`);
      err.status = response.status;
      err.payload = data;
      throw err;
    }
    return data;
  }

  return {
    getToken,
    setToken,
    getSystemStatus: () => request("/api/system/status"),
    getColleges: () => request("/api/colleges"),
    register: (payload) => request("/api/auth/register", { method: "POST", body: JSON.stringify(payload) }),
    login: (payload) => request("/api/auth/login", { method: "POST", body: JSON.stringify(payload) }),
    adminLogin: (payload) => request("/api/auth/admin/login", { method: "POST", body: JSON.stringify(payload) }),
    me: () => request("/api/auth/me"),
    getDailyChallenges: () => request("/api/challenges/daily"),
    submitActivity: (formData) => request("/api/activities/submit", { method: "POST", body: formData }),
    getMySubmissions: () => request("/api/submissions/mine"),
    getStudentLeaderboard: (params = {}) => {
      const q = new URLSearchParams();
      if (params.college_id) q.set("college_id", params.college_id);
      if (params.search) q.set("search", params.search);
      const qs = q.toString();
      return request(`/api/leaderboard/students${qs ? `?${qs}` : ""}`);
    },
    getCollegeLeaderboard: () => request("/api/leaderboard/colleges"),
    getImpactDashboard: () => request("/api/impact/dashboard"),
    getBadges: () => request("/api/badges"),
    getRewards: () => request("/api/rewards"),
    redeemReward: (rewardId) =>
      request("/api/rewards/redeem", { method: "POST", body: JSON.stringify({ reward_id: rewardId }) }),
    getQuizTopics: () => request("/api/quiz/topics"),
    generateQuiz: (payload) =>
      request("/api/quiz/generate", { method: "POST", body: JSON.stringify(payload) }),
    submitQuiz: (payload) =>
      request("/api/quiz/submit", { method: "POST", body: JSON.stringify(payload) }),
    getAdminOverview: () => request("/api/admin/overview"),
    adminCreateStudent: (payload) =>
      request("/api/admin/students", { method: "POST", body: JSON.stringify(payload) }),
    adminCreateCollege: (payload) =>
      request("/api/admin/colleges", { method: "POST", body: JSON.stringify(payload) }),
    adminReviewSubmission: (subId, decision, reason = "") =>
      request(`/api/admin/submissions/${encodeURIComponent(subId)}/review`, {
        method: "POST",
        body: JSON.stringify({ decision, reason }),
      }),
  };
})();
