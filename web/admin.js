"use strict";

const message = document.querySelector("#admin-message");
const dashboard = document.querySelector("#admin-dashboard");
const tableBody = document.querySelector("#admin-users");
const selectedUsers = new Set();
let users = [];

function routeUrl(route) {
  const endpoint = window.SUDOKU_CGI_ENDPOINT;
  return endpoint ? `${endpoint}?${new URLSearchParams({ route })}` : route;
}

async function api(route, method = "GET", data = null) {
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

function visibleUsers() {
  const filter = document.querySelector("#user-filter").value.trim().toLocaleLowerCase();
  return users.filter((entry) => `${entry.username} ${entry.email}`.toLocaleLowerCase().includes(filter));
}

function updateSelectionControls() {
  document.querySelector("#delete-selected").disabled = selectedUsers.size === 0;
  const selectable = visibleUsers().filter((user) => user.username !== "anonymous");
  const selectedVisible = selectable.filter((user) => selectedUsers.has(user.username)).length;
  const all = document.querySelector("#select-visible-users");
  all.checked = selectable.length > 0 && selectedVisible === selectable.length;
  all.indeterminate = selectedVisible > 0 && selectedVisible < selectable.length;
}

function renderUsers() {
  tableBody.replaceChildren();
  for (const user of visibleUsers()) {
    const row = document.createElement("tr");
    const selector = document.createElement("td");
    if (user.username !== "anonymous") {
      const checkbox = document.createElement("input");
      checkbox.type = "checkbox";
      checkbox.checked = selectedUsers.has(user.username);
      checkbox.setAttribute("aria-label", `Select ${user.username}`);
      checkbox.addEventListener("change", () => {
        if (checkbox.checked) selectedUsers.add(user.username);
        else selectedUsers.delete(user.username);
        updateSelectionControls();
      });
      selector.append(checkbox);
    } else {
      selector.textContent = "—";
    }
    row.append(selector);

    const values = [
      user.username,
      user.email,
      user.logon_count,
      user.password_reset_count,
      user.logged_on_now ? "Yes" : "No",
      user.puzzles_shared,
      user.puzzles_played,
      user.puzzles_solved,
      user.puzzles_entered,
    ];
    for (const value of values) {
      const cell = document.createElement("td");
      cell.textContent = String(value ?? "");
      row.append(cell);
    }

    const actions = document.createElement("td");
    if (user.username !== "anonymous" && !user.disabled) {
      const disable = document.createElement("button");
      disable.type = "button";
      disable.className = "button secondary small-button";
      disable.textContent = "Disable";
      disable.addEventListener("click", () => changeUser("disable", user.username));
      actions.append(disable);
    } else if (user.disabled) {
      actions.textContent = "Disabled";
    } else {
      actions.textContent = "Aggregate";
    }
    row.append(actions);
    tableBody.append(row);
  }
  updateSelectionControls();
}

async function loadUsers() {
  try {
    const result = await api("/api/admin/users");
    users = result.users;
    const validNames = new Set(users.filter((user) => user.username !== "anonymous").map((user) => user.username));
    for (const username of selectedUsers) if (!validNames.has(username)) selectedUsers.delete(username);
    renderUsers();
  } catch (error) {
    showMessage(error.message, true);
  }
}

async function changeUser(action, username) {
  if (!window.confirm(`Are you sure you want to disable ${username}?`)) return;
  try {
    const result = await api(`/api/admin/users/${action}`, "POST", { username });
    showMessage(result.message);
    await loadUsers();
  } catch (error) {
    showMessage(error.message, true);
  }
}

document.querySelector("#admin-game-link").href = routeUrl("/");
if (window.SUDOKU_ACCOUNT?.is_admin) {
  dashboard.hidden = false;
  loadUsers();
} else {
  window.location.replace(routeUrl("/account"));
}

document.querySelector("#admin-logout").addEventListener("click", async () => {
  try {
    await api("/api/admin/logout", "POST", {});
    window.location.replace("/");
  } catch (error) {
    showMessage(error.message, true);
  }
});

document.querySelector("#user-filter").addEventListener("input", renderUsers);

document.querySelector("#select-visible-users").addEventListener("change", (event) => {
  for (const user of visibleUsers()) {
    if (user.username === "anonymous") continue;
    if (event.currentTarget.checked) selectedUsers.add(user.username);
    else selectedUsers.delete(user.username);
  }
  renderUsers();
});

document.querySelector("#delete-selected").addEventListener("click", async () => {
  const usernames = Array.from(selectedUsers);
  if (!usernames.length) return;
  if (!window.confirm(`Delete ${usernames.length} selected account${usernames.length === 1 ? "" : "s"} and their saved puzzles?`)) return;
  const button = document.querySelector("#delete-selected");
  button.disabled = true;
  try {
    for (const username of usernames) await api("/api/admin/users/delete", "POST", { username });
    selectedUsers.clear();
    showMessage(`Deleted ${usernames.length} account${usernames.length === 1 ? "" : "s"}.`);
    await loadUsers();
  } catch (error) {
    showMessage(error.message, true);
    await loadUsers();
  } finally {
    updateSelectionControls();
  }
});
