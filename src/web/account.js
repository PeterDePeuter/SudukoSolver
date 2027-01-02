"use strict";

const root = document.querySelector("#account-app");
const message = document.querySelector("#account-message");
const forms = document.querySelector("#account-forms");
const signedPanel = document.querySelector("#signed-in-panel");
const claimPanel = document.querySelector("#claim-panel");
const tokenPanel = document.querySelector("#token-panel");
const loginHistory = document.querySelector("#login-history");
let currentAccount = { principal: "anonymous" };

function routeUrl(route, query = {}) {
  const endpoint = window.SUDOKU_CGI_ENDPOINT;
  const params = new URLSearchParams({ route });
  Object.entries(query).forEach(([key, value]) => params.set(key, value));
  return endpoint ? `${endpoint}?${params.toString()}` : `${route}?${new URLSearchParams(query)}`;
}

async function request(route, method = "GET", data = null) {
  const traceLogout = route.endsWith("/logout");
  const options = { method, cache: "no-store" };
  if (data !== null) {
    options.headers = { "Content-Type": "application/json" };
    options.body = JSON.stringify(data);
  }
  const response = await fetch(routeUrl(route), options);
  if (traceLogout && response.ok) return {};
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || "The request could not be completed.");
  return result;
}

function showMessage(text, isError = false) {
  message.textContent = text;
  message.classList.toggle("error", isError);
}

function showPanel(panel) {
  for (const id of ["login-panel", "otp-panel", "register-panel", "password-lost-panel", "token-panel"]) {
    document.querySelector(`#${id}`).hidden = id !== panel;
  }
  forms.hidden = false;
  signedPanel.hidden = true;
}

function setAccount(account) {
  currentAccount = account || { principal: "anonymous" };
  const authenticated = currentAccount.principal !== "anonymous";
  forms.hidden = authenticated;
  signedPanel.hidden = !authenticated;
  document.querySelector("#header-logout").hidden = !authenticated;
  if (!authenticated) return;

  const isAdmin = currentAccount.principal === "admin";
  document.querySelector("#signed-in-title").textContent = isAdmin ? "Administrator" : currentAccount.username;
  document.querySelector("#signed-in-detail").textContent = currentAccount.email || "";
  claimPanel.hidden = isAdmin || !currentAccount.can_claim_guest_puzzle;
}

function formatTime(seconds) {
  if (!seconds) return "—";
  return new Date(seconds * 1000).toLocaleString();
}

function renderLogons(logons) {
  loginHistory.replaceChildren();
  for (const logon of logons) {
    const row = document.createElement("tr");
    const ended = logon.ended_at || logon.expires_at;
    const status = logon.ended_at
      ? (logon.ended_reason || "Signed out")
      : (logon.expires_at * 1000 > Date.now() ? "Active" : "Expired");
    for (const value of [formatTime(logon.started_at), formatTime(logon.last_activity), formatTime(ended), status]) {
      const cell = document.createElement("td");
      cell.textContent = value;
      row.append(cell);
    }
    loginHistory.append(row);
  }
  if (!logons.length) {
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = 4;
    cell.textContent = "No previous logins.";
    row.append(cell);
    loginHistory.append(row);
  }
}

async function refreshSignedInDetails() {
  try {
    const result = await request("/api/account/status");
    setAccount(result.account);
    if (result.account.principal !== "anonymous") {
      const history = await request("/api/account/logons");
      renderLogons(history.logons);
    }
  } catch (error) {
    showMessage(error.message, true);
  }
}

document.querySelector("#game-link").href = routeUrl("/");
setAccount(window.SUDOKU_ACCOUNT || { principal: "anonymous" });
if (currentAccount.principal !== "anonymous") refreshSignedInDetails();

const emailLinkParams = new URLSearchParams(window.location.hash.slice(1));
const flow = root.dataset.flow || emailLinkParams.get("flow") || "";
const token = root.dataset.token || emailLinkParams.get("token") || "";
if (flow === "verify" || flow === "reset") {
  showPanel("token-panel");
  document.querySelector("#token-heading").textContent = flow === "verify" ? "Verify email and set password" : "Reset password";
  document.querySelector("#token-description").textContent = "This link can be used once and expires 15 minutes after it was sent.";
}

document.querySelector("#login-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(event.currentTarget));
  const identifier = data.identifier.trim();
  try {
    if (identifier.toLocaleLowerCase() === "admin") {
      await request("/api/admin/login", "POST", { username: identifier, password: data.password });
      window.location.href = routeUrl("/admin");
      return;
    }
    await request("/api/account/login", "POST", { email: identifier, password: data.password });
    window.location.href = routeUrl("/");
  } catch (error) {
    showMessage(error.message, true);
  }
});

document.querySelector("#request-otp").addEventListener("click", async () => {
  const identifier = document.querySelector('#login-form input[name="identifier"]').value.trim();
  if (!identifier || identifier.toLocaleLowerCase() === "admin") {
    showMessage("Enter your account email address to receive a quick-code.", true);
    return;
  }
  try {
    const result = await request("/api/account/otp/request", "POST", { email: identifier });
    document.querySelector('#otp-form input[name="email"]').value = identifier;
    showPanel("otp-panel");
    showMessage(result.message);
  } catch (error) {
    showMessage(error.message, true);
  }
});

document.querySelector("#otp-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(event.currentTarget));
  try {
    await request("/api/account/otp/login", "POST", data);
    window.location.href = routeUrl("/");
  } catch (error) {
    showMessage(error.message, true);
  }
});

document.querySelector("#show-register").addEventListener("click", () => showPanel("register-panel"));
document.querySelector("#register-back").addEventListener("click", () => showPanel("login-panel"));
document.querySelector("#otp-back").addEventListener("click", () => showPanel("login-panel"));

document.querySelector("#register-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const data = Object.fromEntries(new FormData(form));
  try {
    const result = await request("/api/account/register", "POST", data);
    form.reset();
    document.querySelector('#login-form input[name="identifier"]').value = data.email;
    showPanel("login-panel");
    showMessage(result.message);
  } catch (error) {
    showMessage(error.message, true);
  }
});

document.querySelector("#show-password-lost").addEventListener("click", (event) => {
  event.preventDefault();
  showPanel("password-lost-panel");
});

document.querySelector("#back-to-account").addEventListener("click", () => showPanel("login-panel"));

document.querySelector("#password-request-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const email = new FormData(event.currentTarget).get("email");
  try {
    const result = await request("/api/account/password/request", "POST", { email });
    showMessage(result.message);
    window.location.replace("/");
  } catch (error) {
    showMessage(error.message, true);
  }
});

document.querySelector("#token-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const data = Object.fromEntries(new FormData(form));
  if (data.password !== data.confirm) {
    showMessage("The passwords do not match.", true);
    return;
  }
  try {
    const endpoint = flow === "verify" ? "/api/account/verify" : "/api/account/password/reset";
    const result = await request(endpoint, "POST", { token, password: data.password });
    showMessage(result.message);
    form.reset();
    window.history.replaceState(null, "", window.location.pathname + window.location.search);
    if (flow === "reset") {
      window.location.replace("/");
    } else if (flow === "verify") {
      showPanel("login-panel");
    }
  } catch (error) {
    showMessage(error.message, true);
  }
});

document.querySelector("#claim-guest").addEventListener("click", async () => {
  try {
    const result = await request("/api/account/claim_guest", "POST", { confirm: true });
    showMessage(result.message);
    await refreshSignedInDetails();
  } catch (error) {
    showMessage(error.message, true);
  }
});

document.querySelector("#header-logout").addEventListener("click", async () => {
  const button = document.querySelector("#header-logout");
  button.disabled = true;
  try {
    const route = currentAccount.principal === "admin" ? "/api/admin/logout" : "/api/account/logout";
    await request(route, "POST", {});
    window.location.replace("/");
  } catch (error) {
    button.disabled = false;
    showMessage(error.message, true);
  }
});
