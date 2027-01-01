# User Accounts and Puzzle Sharing — Concept Requirements

**Status:** Approved concept. Implementation notes and deployment prerequisites
are recorded in Section 16.

This document extends the Sudoku Helper requirements with accounts, admin
operations, activity reporting, and puzzle sharing. Keep this document
appendable: add later concepts as new dated sections and record changes to
decisions rather than silently replacing them.

## 1. Goals

- Let people play without registering.
- Let a registered user continue their puzzles from another browser by signing
  in with their account.
- Allow self-service registration and password recovery by email without
  administrator approval.
- Provide one private administrator account for user and activity management.
- Track enough activity to report account use, anonymous use, puzzle entry,
  play, completion, and sharing.
- Let users share puzzles and use puzzles shared by others in a later phase.
- Preserve the CGI deployment model. Do not require a persistent application
  server process.
- Keep Sudoku gameplay and rule analysis independent of account, language, and
  device layout.

## 2. Terms and identity model

- **Registered user:** A person with a unique username, unique verified email
  address, and password.
- **Anonymous user:** A synthetic user shown as `anonymous` in reports. Anonymous
  play does not create an account. A private browser workspace cookie keeps the
  current puzzle available in that browser, while reports do not retain a
  cross-browser anonymous profile.
- **Browser session:** A server-recognized session with a server-side expiry.
  Its cookie is only a random identifier; counters and permissions are checked
  on the server.
- **Puzzle:** The puzzle definition, including its givens and provenance.
- **Attempt:** One user's mutable solving state for a puzzle, including solving
  numbers and free notes.
- **Administrator:** The single separately configured operator account. It is
  not a user-selectable role in the public registration flow.

## 3. Web-server access control

### 3.1 Apache `.htaccess`

- Deny HTTP access to the entire `localstorage/` directory, including SQLite
  files and SQLite sidecar files such as `-wal` and `-shm`.
- Deny direct HTTP access to application source (`app.py`), deployment scripts,
  credential files, `.git/`, and other hidden or backup files.
- Permit execution of `index.py` as CGI while preventing other Python files
  from being served or executed as public endpoints.
- Permit only the intended static web assets and public application routes.
- Apply sensitive-path denies before the rule that passes through existing
  files or rewrites requests to `index.py`.
- Keep directory listings disabled.
- Verify that the hosting provider honors `.htaccess` and allows the required
  rewrite and access-control directives. A file in the project has no effect
  when the server is configured to ignore it.

### 3.2 Other web servers

- `.htaccess` is Apache-specific. Nginx deployments need equivalent location
  denies in Nginx configuration; Nginx does not read `.htaccess`.
- Application authorization must still be enforced in Python. URL denies
  protect files and routes but do not replace account or puzzle permission
  checks.

## 4. Registration and ordinary sign-in

- Registration asks for a username and email address. The user sets the initial
  password after verifying the email through a one-time link.
- Usernames are unique without case distinctions and are used as display names.
- Email addresses are normalized consistently and are unique without case
  distinctions.
- Email remains the identifier for OTP and recovery. Password sign-in currently
  accepts either the registered email or username, as recorded in Section 17.
- Registration does not require administrator approval.
- A new account is not trusted until the person proves control of its email
  address.
- Send registration, login-code, reset, and admin-alert email through a
  configured SMTP relay. Keep SMTP credentials outside the repository. Use
  Python's standard-library `smtplib`; do not add an email package dependency.
- After registration, send a one-time email link to verify the address and set
  the initial password. Do not send a password by email.
- The verification/password-setup token is random, stored only as a hash on the
  server, expires after 15 minutes, and cannot be reused.
- A successfully registered user can own multiple puzzles and attempts.
- On first account creation or sign-in from an anonymous workspace, offer to
  attach that browser's current anonymous puzzle to the account. Do not silently
  overwrite existing account puzzles.
- In addition to password sign-in, a user can request a one-time numeric login
  code by email. The code contains nine random digits and can be used to sign
  in without entering the password.
- OTP login is available only after the account's email address has been
  verified.
- A login code expires 15 minutes after generation, or immediately when a newer
  code is generated for the same account, whichever comes first.
- After the fifth failed entry, invalidate the login code. Generating a
  replacement invalidates every earlier unused code for that account.
- Login-code requests and verification attempts are rate-limited independently
  of password-reset requests. They use generic responses that do not disclose
  whether an email address is registered.

## 5. Login sessions and anonymous play

- A successful registered-user login creates a server-side session with a
  one-hour inactivity timeout. Each user-originated GET or POST request that
  uses the session moves its expiry one hour forward. An active user can keep
  playing for longer than one hour without re-authenticating.
- The login cookie is random, opaque, HTTP-only, `SameSite=Lax` or stricter, and
  `Secure` on HTTPS. Rotate the session identifier after login and invalidate
  it on logout, password reset, and account disablement.
- After one hour with no request using the session, the server rejects it even
  if the browser still sends the cookie. The user must sign in again.
- Anonymous play is available without a registration form. An anonymous session
  starts on first gameplay use, receives the same sliding one-hour inactivity
  timeout, and gets a new session identifier and session-start event when play
  continues after expiry.
- Anonymous usage is aggregated under one `anonymous` report row. No stable
  anonymous user identity is retained across browser sessions.
- A short-lived anonymous session identifier is still needed to enforce the
  one-hour expiry and identify “logged on now.” Detailed anonymous session rows
  should be pruned after their operational need ends; aggregate counts remain.
- “Logged on now” is distinct from “session is still valid.” A user is counted
  as logged on now if they have activity in the last five minutes, even though
  the session may remain valid for up to one hour after that activity.

## 6. Password recovery and abuse limits

- A **Password lost** flow accepts an email address and always gives the same
  public response, whether or not that address belongs to an account.
- For an existing verified account, email a one-time random reset link. Store a
  hash of the token, expire it after 15 minutes, and invalidate it after use or
  when a newer token is issued.
- A successful reset increments the user's password-reset count, invalidates
  existing login sessions, and does not sign the user in automatically.
- After a reset request completes, return the browser to the gameplay start
  page. After a password is successfully changed through the reset link, also
  return to the gameplay start page.
- No frontend password-reset flow exists for the administrator account.
- Count reset requests in server-side storage using three independent buckets:
  - At most five requests per hour for a server-issued, opaque recovery cookie.
  - At most twenty requests per hour for the request source IP.
- Add a separate per-email reset-send limit of five requests per hour, in
  addition to the cookie and IP limits.
- The cookie is only a rate-limit key; the browser must not be trusted to store
  or report its own counter. Deleting the cookie must not reset the IP limit.
- When any reset limit is exceeded, block that rate-limit bucket for 24 hours
  and show a wait message. This block applies only to password-reset requests;
  it does not prevent anonymous play or otherwise block the site.
- Unknown email addresses receive the same public response as known addresses,
  and no reset email is sent for an unknown address.
- Resolve the source IP from the CGI environment. Forwarded-IP headers are
  trusted only when the request came through an explicitly configured trusted
  proxy; otherwise a client could choose its own IP bucket.
- Log every request, whether accepted, rejected, unknown-email, or blocked. Log
  token issuance/use outcomes, but never log the raw reset token or full reset
  URL.
- Send the administrator an email for every reset request that exceeds a limit.
  Send it immediately from the CGI request after recording the event and outside
  the database transaction. There is no scheduled batching or notification
  timer. If the administrator email cannot be sent, log the delivery failure;
  the reset block still applies.
- The requested IP-wide 24-hour lockout can affect many people behind one proxy.
  Keep that consequence visible in the user-facing wait message and admin
  report. A later policy may use progressive throttling instead.
- OTP login-code email requests are limited to ten per hour per server-issued
  recovery cookie and eighty per hour per source IP. Exceeding an OTP limit
  blocks OTP email requests from that bucket for 24 hours. Password login,
  password reset, and anonymous play remain available.
- OTP limit exceedances are logged and immediately emailed to the administrator
  under the same notification rule as password-reset limit exceedances.

## 7. Single private administrator account

- There is exactly one administrator identity. Public registration, user edits,
  puzzle sharing, and database fields controlled through the web application
  cannot grant administrator access.
- The administrator account is not a member of a public or assignable admin
  group. Its credentials are verified through a separate protected credential
  file, not through a user-settable role.
- The credential file is outside the web document root where hosting permits.
  If it must live below the document root, `.htaccess` and filesystem
  permissions must prevent HTTP access.
- The credential file contains the fixed admin identity, its email address, a
  salted adaptive password hash and its parameters, and a credential version
  used to invalidate existing admin sessions after replacement.
- The password itself is never stored in the repository or database.
- A deployment-only local utility generates a new hash and atomically replaces
  this one file. Reset requires web-server/filesystem access; there is no
  admin-password reset endpoint or frontend control.
- The CGI process has read access to the credential file. Only the deployment
  operator has write access. A missing or invalid file fails closed: admin
  authentication is unavailable, and no fallback password or account is
  created.
- No external dependencies may be introduced. Use Python's built-in
  `hashlib.scrypt` with a unique random salt and reviewed, stored parameters.
  Never use a fast general hash such as plain SHA-256 for passwords.
- A password-file replacement invalidates all existing admin sessions. Normal
  user password reset has no effect on admin credentials.
- Admin emails for rate-limit alerts use the email stored in the protected
  credential file or a separate protected deployment setting.

## 8. Admin user and activity view

The admin page presents a table with these columns:

| Column | Proposed meaning |
| --- | --- |
| Username | Registered display name; `anonymous` for the aggregate anonymous row. |
| Email | Verified account email; blank for anonymous. |
| Logon count | Successful registered-user logins; anonymous session starts for the anonymous row. |
| Password reset count | Completed user password resets, not reset requests. |
| Logged on now | At least one session with activity in the confirmed five-minute active window. |
| Saved puzzles shared | Distinct owned puzzle records with at least one active share. |
| Puzzles played | Distinct attempts started by that user, counted once per attempt. |
| Puzzles solved | Attempts that reached a complete valid board, counted once. |
| Puzzles entered | Distinct puzzle definitions created or imported by that user. |

- Admin can search/filter users and view account status and recent activity.
- Admin user rows have selection checkboxes and a bulk-delete action. Admin
  sign-in uses the same account sign-in screen with the fixed `admin` username.
- Admin can disable or delete an account and revoke its sessions.
- Deleting an account deletes all puzzles owned by that account and revokes
  their access. Independent copies that other users previously saved remain
  separate. The account's sessions and authentication tokens are also deleted.
- Puzzle sharing is not part of this account implementation. There should be no
  admin or user sharing controls until sharing receives a separate scope.
- Admin actions are recorded in an audit log with timestamp and action. Never
  log passwords, authentication tokens, or reset links.
- Admin pages are protected by server-side admin authentication and authorization
  on every request, not by hiding buttons in the browser.

## 9. Logon and activity records

- Keep a logon table with one row per successful registered login and one row
  per anonymous session start. Store the user/anonymous principal, session
  identifier hash, start timestamp, last-activity timestamp, expiry timestamp,
  and logout/expiry result.
- A reset request is an audit event, not a successful logon.
- Define counters from recorded events so reports can be recomputed and audited.
- Update the sliding expiry and last-activity timestamp on every user GET or
  POST request that uses the session. A heartbeat is only needed if the page
  must count an idle-but-open tab as active.
- Count puzzle events idempotently. Reloading a page or retrying a request must
  not count a second attempt, puzzle entry, or completion.
- “Puzzle solved” means a complete board with no row, column, or box conflicts.
  Recording this metric must not add an unsolicited completion message to the
  gameplay UI.
- Retain security events only as long as needed for abuse investigation and
  operations. Keep aggregate counts after detailed anonymous session data is
  deleted.

## 10. Sharing and using other puzzles

These are later feature requirements; the initial account work should leave room
for them in the data model.

- A private puzzle is visible only to its owner.
- An owner can share a puzzle as read-only or grant edit access. The owner can
  revoke access.
- Sharing does not expose the owner's login credentials, private account data,
  or unrelated puzzles.
- A user can save a puzzle shared by another user into their own library.
- Proposed distinction: **open shared puzzle** for a shared reference;
  **copy to my puzzles** creates an independent puzzle/attempt and preserves
  source attribution.
- Access is checked on every server request. A puzzle identifier alone grants
  no access.
- Collaborative edits use a puzzle revision number. A mutation based on an old
  revision returns a conflict and the latest state instead of overwriting newer
  work.
- Undo/redo is scoped to the current user's attempt or edit history. One
  collaborator's undo must not silently reverse another collaborator's work.
- A later public puzzle catalog must define search visibility, attribution,
  removal, and abuse reporting separately from private share links.

## 11. Proposed persistence model

Move from the current opaque per-workspace JSON records toward a versioned
SQLite schema. The exact columns can change during implementation, but the
concepts should remain separate:

- Keep account functionality out of `app.py`. Registration, login, OTP,
  password recovery, account sessions, and admin authentication belong in a
  separate Python module named `accounts.py`. The CGI request adapter calls
  that module rather than duplicating authentication rules. The standalone
  adapter can call it if account support is added there later. `app.py` remains
  focused on Sudoku state, rules, and its standalone server.

- `users`: normalized username/email, verification state, password hash, status,
  creation time, successful login count, and completed reset count.
- `auth_sessions`: hashed opaque session identifier, user/principal, created,
  last activity, sliding expiry, and revocation time.
- `auth_tokens`: hashed email verification/reset token, purpose, issue/expiry,
  and consumed time.
- `puzzles`: stable ID, owner, givens, visibility, revision, provenance, and
  timestamps.
- `attempts`: puzzle ID, user/principal, current solving state, and lifecycle
  timestamps.
- `puzzle_access`: explicit viewer/editor grants or share-link records.
- `puzzle_events`: deduplicated entry, attempt-start, completion, and sharing
  events used by counters and reports.
- `security_events`: reset requests, rate-limit decisions, admin actions, and
  relevant outcomes with retention rules.
- `admin_credentials`: **not in SQLite**; admin credentials stay in the
  protected separate file so changing that file is the only password-reset
  operation for admin.

Use SQLite transactions for multi-row changes. Keep the live database on local
storage with correct CGI permissions; do not serve it as a static file. Add a
schema version and a migration path before account data is introduced.

## 12. Security and operational requirements

- Require HTTPS for registration, login, reset, admin, and authenticated puzzle
  use. Session cookies carry `Secure`, `HttpOnly`, and `SameSite` attributes.
- Enforce session expiry on the server and rotate IDs at authentication
  boundaries. Clearing a browser cookie alone is not session revocation.
- Protect state-changing endpoints against cross-site request forgery.
- Rate-limit login attempts as well as password-reset requests. Do not lock an
  account solely because someone else knows its email address.
- Use generic responses for unknown emails and recovery requests to prevent
  account enumeration.
- Use constant-time hash comparisons where applicable. Keep tokens random,
  single-use, short-lived, and hashed at rest.
- Do not put secret values in source control, URLs, analytics, or ordinary logs.
- Use server-provided request IP only under a documented proxy trust policy.
- Keep localstorage and credential files outside public URLs even if filesystem
  permissions also restrict access.
- Provide a protected, tested backup and restore plan for SQLite data. A code
  deploy must not overwrite puzzle/user data.

## 13. Implementation phases

Phases 1–5 cover the approved account work. Puzzle library expansion and
sharing remain future work unless separately scoped.

1. **Access hardening:** deny `localstorage`, source files, dotfiles, and
   deployment credentials through Apache routing; document equivalent Nginx
   rules; verify URL access is blocked.
2. **Schema foundation:** add versioned migrations, named puzzle/attempt/user
   concepts, and clear session expiry semantics while preserving current
   anonymous gameplay.
3. **Identity:** implement registration, email verification/password setup,
   email and nine-digit OTP login, logout, sliding one-hour server-side
   sessions, guest-workspace claim, and normal-user password recovery in a
   separate account/authentication module, not in `app.py`.
4. **Admin:** separate credential file and offline reset utility, single-admin
   authorization, user table, account disable/delete, and audit events.
5. **Metrics:** define and implement deduplicated puzzle events, anonymous
   aggregation, active-now estimate, and alert aggregation.
6. **Puzzle library:** multiple private puzzles/attempts per user.
7. **Independent product work:** responsive layouts, language catalogs,
   documentation, and solving-technique improvements.
8. **Future sharing concept:** do not implement until separately requested and
   specified. A later concept can add shared references, copies, and
   collaboration rules.

## 14. Confirmed decisions

- **Original confirmed decision:** Email is the sign-in identifier; username is
  a unique display name. Password sign-in was later expanded to accept username
  too; see Section 17. Email remains the identifier for OTP and recovery.
- **Confirmed:** The one-hour session timeout slides forward on every user GET
  or POST. Re-authentication is required only after one hour of inactivity.
- **Confirmed:** “Logged on now” means activity in the last five minutes.
- **Confirmed:** Password-reset requests are limited to five per hour per
  cookie, five per hour per email, and twenty per hour per source IP. Exceeding
  any bucket blocks only password-reset requests from that bucket for 24 hours.
  Anonymous play remains available.
- **Confirmed:** Send an admin email for every reset request that exceeds a
  limit; no scheduler or digest is required.
- **Confirmed:** Add `puzzles solved` and `puzzles entered` to the admin table.
- **Confirmed:** Password reset sets a password; it does not log the user in.
  Users may also choose a nine-digit, one-time email OTP to log in. An OTP
  expires after 15 minutes or when replaced by a newly generated code, and is
  invalidated after five failed entries.
- **Confirmed:** OTP login-code email requests are limited to ten per hour per
  recovery cookie and eighty per hour per source IP. Exceeding either limit
  blocks OTP email requests from that bucket for 24 hours, without blocking
  password login or anonymous play.
- **Confirmed:** No external dependencies. Use standard-library password
  hashing.
- **Confirmed:** Account deletion removes all puzzles owned by the account.
- **Confirmed:** Do not implement puzzle sharing or a public puzzle catalog in
  the initial account work.
- There are no remaining product-level decisions in this section. During
  implementation, use concise wait messages that identify which recovery
  action is blocked and when that action can be tried again.

## 15. Append-only concept changes

Add future changes below with date, goal, decision, affected data/API behavior,
migration, and compatibility impact.

### YYYY-MM-DD — Concept change title

- **Goal:**
- **Decision:**
- **Affected requirements:**
- **Data/API changes:**
- **Migration:**
- **Compatibility impact:**
- **Open questions:**

## 16. Initial implementation record — 2027-01-01

- Account, password, OTP, session, rate-limit, and admin use cases live in
  `accounts.py`. `index.py` is the CGI request adapter. `app.py` remains the
  Sudoku engine and standalone gameplay server; its CGI store records puzzle
  activity events.
- The CGI SQLite schema starts at version 1 and is stored in
  `localstorage/sudoku_cgi.sqlite3`. Account data, auth sessions, email tokens,
  one-time codes, rate-limit buckets, audit events, puzzle attempts, and puzzle
  events use SQLite transactions. The current puzzle-store format still keeps
  one current state and a history list per workspace; a normalized multi-puzzle
  library remains a later migration.
- The administrator credential file defaults to
  `localstorage/admin_credentials.json`. Run `python admin_credentials.py` on a
  machine with filesystem access to create or replace it. The utility prompts
  for the admin email and password, stores only a salted `hashlib.scrypt` hash,
  atomically replaces the file, and changes the credential version to revoke
  existing admin sessions. `deploy_ftp.py` uploads the salted hash file to the
  protected `localstorage/admin_credentials.json` path; the plaintext password
  is never part of the deployment.
- Email delivery needs deployment environment settings: `SUDOKU_PUBLIC_URL`,
  `SUDOKU_SMTP_HOST`, `SUDOKU_SMTP_PORT` (default 587), `SUDOKU_SMTP_FROM`,
  optional `SUDOKU_SMTP_USERNAME` and `SUDOKU_SMTP_PASSWORD`, and
  `SUDOKU_SMTP_STARTTLS` (default enabled). Keep SMTP settings outside source
  control. Without a configured relay, account email actions report delivery
  failure; no email service or scheduler is bundled.
- Verification and password-reset tokens stay in the URL fragment. Browsers
  send the fragment to the page script but do not include it in the HTTP
  request or ordinary web-server access logs.
- Registered sessions and anonymous play sessions use separate opaque cookies
  and server-side expiry. Registered sessions slide one hour on each request
  using them. Anonymous session detail is rolled into an aggregate login count
  and pruned after 48 hours past expiry when a later request performs cleanup.
- Logon rows retain an end timestamp and reason for logout, expiry, password
  reset, account disablement, administrator credential replacement, or account
  deletion.
- Recovery quotas are 5 per hour per recovery cookie and 5 per hour per email
  for password reset, plus 20 per hour per source IP. OTP login-code emails
  allow 10 per hour per recovery cookie and 80 per hour per IP. Exceeded
  buckets are blocked for 24 hours. Password, OTP, and admin-login failures
  use 10 per hour per cookie and 30 per hour per IP; those buckets block
  sign-in attempts for one hour and never lock an account by email. Anonymous
  gameplay remains available.
- The `logged on now` view uses the approved five-minute activity window.
  Puzzle entry, attempt start, and valid completion events are recorded
  idempotently. `Saved puzzles shared` reports zero until sharing is separately
  specified and implemented.
- Account and admin pages are currently served through the CGI deployment.
  `python app.py` keeps its existing standalone gameplay and JSON persistence
  behavior; standalone account sign-in is not enabled because its shared JSON
  store does not provide per-account puzzle isolation.
- Account, admin, reset, and authenticated gameplay endpoints require HTTPS
  outside localhost/loopback development. Set the CGI `HTTPS` variable when a
  reverse proxy terminates TLS so cookies receive the `Secure` attribute.
- Apache access control is in `.htaccess`. Nginx must apply equivalent denies
  in its own server configuration because it ignores `.htaccess`. In either
  case, only `index.py` should execute as CGI and `localstorage/` must not be
  exposed as static content.
- Puzzle sharing, public catalogs, and collaborative editing remain out of
  scope. Admin user disable and delete are implemented; deletion removes the
  account's puzzle state, history, puzzle metrics, sessions, and auth tokens.

## 17. Account UI and deployment update — 2027-01-01

- Password sign-in accepts a registered username or email address. OTP and
  password recovery still use email. The account page is also the admin sign-in
  page; entering the fixed `admin` username uses the separately stored admin
  credential file.
- After a successful password or OTP sign-in, a regular user returns to
  gameplay. Anonymous players see a **Log In** button; signed-in players see
  their username button. The account page hides sign-in forms for authenticated
  users, shows their login history, and only offers **Attach anonymous puzzle**
  when the guest puzzle can be attached without replacing an account puzzle.
- Sign-out sends its POST to the CGI API and, after any successful 2xx response,
  the frontend navigates to `/` without waiting for or parsing a JSON response
  body. This avoids blocking navigation on an incomplete response body.
- Password-reset requests and successful password changes from reset links
  return to `/`. Email verification returns to sign-in after the initial
  password is set.
- Admin user management uses row checkboxes and bulk deletion. CGI environment
  display is not part of the admin page.
- Apache root routing uses `DirectoryIndex index.py` and the existing catch-all
  rewrite. There is no separate root rewrite that adds a second `route` query
  parameter; preserving `route=/account` is required for reset links.
- IIS `web.config` sets `index.py` as the default document and preserves CGI
  response bodies. CGI environment values belong in the application's IIS
  application-pool environment variables, not in an active per-script CGI
  block in `web.config`.
- On ICDSoft, `.htaccess` uses `SSL_SUDOKU_*` names to survive suEXEC's
  environment filtering; `accounts.py` maps those names to the application's
  `SUDOKU_*` settings. The FTP deployment uploads `.htaccess` and the salted
  admin credential file to `localstorage/`, but does not deploy user, session,
  or puzzle data.

## 18. Account e-mail throttling update — 2027-01-01

- **Goal:** Limit repeated password-reset and OTP login-code e-mails.
- **Decision:** Keep password-reset limits at five per hour per recovery
  cookie, five per hour per email address, and twenty per hour per source IP.
  Set OTP login-code e-mail limits to ten per hour per recovery cookie and
  eighty per hour per source IP. Existing 24-hour bucket blocks and admin
  notifications remain in effect.
- **Affected requirements:** Section 6 and the account implementation record.
- **Data/API changes:** None; use the existing server-side rate-limit buckets.
- **Migration:** None. Previously blocked OTP buckets remain blocked until
  their recorded block expires.
- **Compatibility impact:** OTP e-mail requests now allow the higher limits;
  password-reset limits are unchanged.

## References

- [Apache 2.4 access control](https://httpd.apache.org/docs/2.4/howto/access.html)
- [Apache `.htaccess` guidance](https://httpd.apache.org/docs/2.4/en/howto/htaccess.html)
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)
- [OWASP Email Validation and Verification Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Email_Validation_and_Verification_Cheat_Sheet.html)
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
