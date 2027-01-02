# CGI Deployment Design

This document records the CGI deployment requirements and decisions for Sudoku
Helper. It is intentionally structured so future capabilities can be appended
as new sections without changing the decisions already recorded here.

## 1. Purpose and scope

- Provide a real CGI entry point at `index.py` with the interpreter line
  `#!/usr/bin/python3`.
- Keep `app.py` as the application backend and preserve its standalone mode:
  `python app.py` continues to run the standard-library HTTP server.
- Do not require a persistent Python application process in CGI deployments.
- Keep the application code independent of Apache or Nginx specific request APIs.
- Use only the Python standard library.
- Keep anonymous browser workspaces private and separate. Registered accounts
  have their own persistent workspace so the same puzzle can continue after
  signing in from another browser.

## 2. Request lifecycle and routing

- The web server starts `index.py` for each CGI request and supplies the usual
  CGI environment variables and request body.
- `index.py` imports `app.py`, constructs the request's store, routes the
  request, writes CGI response headers and a response body, then exits.
- The page, stylesheet, JavaScript, and JSON API are all routed through the CGI
  script. The application uses a `route` query parameter so the public URL can
  remain the same script URL for every resource.
- Supported page and asset routes are `/`, `/account`, `/admin`, `/app.js`,
  `/account.js`, `/admin.js`, `/styles.css`, and `/gear.svg`. The gear SVG is
  served from the repository root through the approved CGI asset route.
  Gameplay APIs are `/api/state`, `/api/history`, and `/api/action`; account
  and admin APIs are handled by the dedicated `accounts.py` service through
  `index.py`.
- `GET` is used for page, assets, current state, and history. `POST` is used for
  actions. Action bodies remain bounded JSON requests.
- CGI output must contain valid headers before the blank line and body. Logs and
  tracebacks go to standard error, never standard output.
- `index.py` parses the CGI environment directly. It does not import Python's
  removed `cgi` module.

## 3. Application and persistence model

- `app.py` owns puzzle rules, state transitions, helper analysis, technique
  analysis, history behavior, and the standalone HTTP server.
- `index.py` owns CGI request parsing, response formatting, cookie handling,
  route selection, and construction of the CGI-backed store.
- CGI persistence uses Python's built-in `sqlite3` module. No package install is
  required.
- Each anonymous browser workspace has a random opaque identifier and its own
  puzzle state and history rows. Each registered account has a separate
  persistent workspace assigned at registration. Gameplay requests use the
  signed-in account workspace when authenticated and the guest workspace
  otherwise. A URL or request parameter cannot select another workspace.
- A separate browser-session identifier keys the undo/redo timeline and
  checkpoints. The workspace identifier persists across browser restarts so
  the puzzle and history remain available; the session identifier is a
  browser-session cookie so a new browser session starts with an empty
  undo/checkpoint timeline.
- SQLite transactions serialize request updates and atomically save puzzle
  state, history, and the active session timeline.
- The standalone server continues to use its existing JSON data file and
  in-process store. CGI data is kept separately in
  `localstorage/sudoku_cgi.sqlite3` by default.
- Set `SUDOKU_CGI_DATABASE` to select another SQLite database path. The CGI
  worker must be able to read and write that database and its containing
  directory. Deployments should place it outside the web document root.
- The initial CGI implementation does not import standalone JSON data. A future
  migration feature can be appended if deployments need to carry existing
  standalone data into CGI workspaces.

## 4. Cookies and workspace privacy

- `sudoku_workspace` is a random, long-lived, HTTP-only, same-site cookie that
  selects the anonymous browser's guest puzzle store. While signed in, gameplay
  uses the account workspace from the server-validated login session instead.
- `sudoku_browser_session` is a random, HTTP-only, same-site cookie without a
  persistent expiry. It selects the session-only undo and checkpoint timeline.
- Set the `Secure` cookie attribute when the CGI environment indicates HTTPS.
- Cookie values are opaque random tokens. They are identifiers, not user names
  or puzzle data.
- Registered login (`sudoku_login`), anonymous activity
  (`sudoku_anonymous_session`), and recovery throttling
  (`sudoku_recovery_client`) use separate cookies. Login and anonymous activity
  sessions slide forward one hour on requests that use them. Cookies are
  `HttpOnly`, `SameSite=Lax`, and `Secure` under HTTPS.
- Anonymous puzzle stores are private by browser identifier. A person with
  access to that browser's workspace cookie can access its guest workspace.
  Registered account workspaces are selected by the authenticated server-side
  login session and can be used across browsers after sign-in.
- Workspace puzzle/history rows survive browser restarts. Session timeline rows
  may be deleted after a period of inactivity; deleting a timeline never
  deletes the workspace puzzle or history.

## 5. Concurrency and failure behavior

- CGI processes may overlap. The store starts an SQLite write transaction before
  loading state so a request acts on the latest committed version.
- Use SQLite's busy timeout and return a clear temporary-storage error if the
  database remains locked.
- Invalid requests return a client error. Storage failures return a server
  error. Diagnostics are written to standard error.
- Keep SQLite on a local filesystem that supports SQLite locking. Do not place
  the live database on a network filesystem unless its locking behavior has
  been verified.
- Keep the database path configurable so deployments can place it in a
  protected writable data directory.

## 6. Web-server integration boundary

- Apache can map the CGI script URL using its CGI handler or `ScriptAlias`.
- Nginx does not execute ordinary CGI programs directly. Use a CGI adapter such
  as `fcgiwrap` to execute `index.py` through FastCGI.
- These server-specific activation settings belong in deployment instructions
  for the selected host. They do not change the CGI request and routing contract
  implemented by `index.py`.
- The script must be executable in the target environment and its shebang must
  point to the deployed Python interpreter.
- Do not expose the SQLite file or Python source as static web files.
- `localstorage/` contains the SQLite database and administrator credential
  file. Keep it writable by the CGI identity and inaccessible over HTTP.
- Unexpected CGI exceptions are logged to `localstorage/cgi_errors.log` so
  IIS deployments that hide standard error still have a protected traceback.
  Keep that file inaccessible over HTTP and grant the CGI identity write
  access to the directory. `web.config` sets `httpErrors` to `PassThrough` so
  IIS preserves the app's response body; detailed exceptions remain server
  side.
- `.htaccess` denies `localstorage/`, dotfiles, source files, and backup/database
  files before routing remaining requests to `index.py`. Only `index.py` should
  have the CGI execution permission.
- `web.config` maps `index.py` to IIS `CgiModule`, sets it as the default
  document, and preserves the CGI response body with `httpErrors` passthrough.
  This makes the IIS site root resolve to the gameplay route.
- The CGI process needs `SUDOKU_PUBLIC_URL` and SMTP environment values for
  registration, password reset, OTP, and admin alerts. See `README.md` for the
  setting names. Deploy the admin credential hash file to protected
  `localstorage/`; user, session, and puzzle data remain server-local.
- On ICDSoft, `.htaccess` uses `SSL_SUDOKU_*` names because CGI runs through
  suEXEC, which filters the environment. The application maps these names to
  its internal `SUDOKU_*` settings. Other Apache hosts can use `SUDOKU_*`
  directly when permitted. The current IIS handler is `CgiModule`; the
  placeholder list in
  `web.config` is intentionally commented because CGI does not define a
  per-script environment block there. Set the values on the IIS application
  pool in `applicationHost.config` (IIS 10+) or in the Windows environment used
  to start IIS, then recycle/restart the worker. See the [Apache `mod_env`
  reference](https://httpd.apache.org/docs/2.4/mod/mod_env.html), [IIS CGI
  configuration](https://learn.microsoft.com/en-us/iis/configuration/system.webServer/cgi),
  and [IIS application-pool environment variables](https://learn.microsoft.com/en-us/iis/configuration/system.applicationhost/applicationpools/applicationpooldefaults/environmentvariables/).

## 7. Standalone compatibility

- Running `python app.py` continues to start the current standalone server.
- Standalone mode keeps its current command-line `--host`, `--port`, and `--data`
  options and its JSON persistence behavior.
- CGI mode does not start the standalone HTTP server and does not rely on a
  background `app.py` process.
- The frontend selects CGI routing only when `index.py` injects the CGI endpoint;
  otherwise, it keeps using the standalone server's existing resource paths.

## 8. Future collaboration direction

- Collaboration is out of scope for the initial implementation.
- The current private-workspace model should leave room for multiple browser
  sessions to reference one shared puzzle store later.
- A collaboration extension must define membership and access control, shared
  history behavior, concurrent edit conflict behavior, and how undo/checkpoints
  behave when another person edits the same puzzle.
- Shared puzzle access must be an explicit server-side association. A client
  must not gain access merely by changing a puzzle identifier in a request.

## 9. Design decision log

| Decision | Current choice | Reason |
| --- | --- | --- |
| CGI entry point | `index.py` | Gives the web server a conventional executable CGI script. |
| Backend | `app.py` | Keeps Sudoku logic shared with standalone mode. |
| CGI process model | One process per request | No persistent Python service is required. |
| CGI persistence | SQLite from the Python standard library | Supports process-safe transactions without an extra dependency. |
| Puzzle ownership | Anonymous: one private workspace per browser. Registered: one persistent workspace per account. | Keeps guest puzzles separate while allowing registered users to continue across browsers. |
| Undo/checkpoint lifetime | Browser-session timeline | Keeps the puzzle persistent while resetting transient history on a new browser session. |
| Initial collaboration | Not enabled | Private workspaces are the current product behavior. |

## 10. Append-only enhancement notes

Add future design changes below this line with a date, scope, decision, and any
migration or compatibility impact. Do not silently rewrite an earlier decision;
record the replacement decision and why it changed.

### Enhancement entry template

#### YYYY-MM-DD — Short enhancement name

- **Goal:**
- **Decision:**
- **Data or API changes:**
- **Migration:**
- **Compatibility impact:**
- **Open questions:**

## 11. Account and admin extension — 2027-01-01

- Account logic is in `accounts.py`; `index.py` validates requests and binds
  authentication to the private SQLite workspace. There is no background
  application process or scheduled task.
- Password sign-in accepts either the registered username or email address.
  Quick-code sign-in uses an email address. Registration asks for username and
  email; its email link verifies the address and opens the initial password
  form. Admin sign-in uses the same sign-in screen with the fixed `admin`
  username.
- Successful user password and OTP sign-ins return to gameplay. The account
  page hides sign-in forms for authenticated sessions, shows the user's login
  history, and offers anonymous-puzzle attachment only when a guest puzzle can
  be attached without replacing an account puzzle. Sign-out posts to the CGI
  API, then the frontend navigates to `/` after a successful HTTP response.
- Password-reset requests return to `/` after the API responds; successful
  password changes through reset links also return to `/`. Verification links
  return to the sign-in form after the password is set.
- The admin page has a tabular user view with row checkboxes and bulk deletion.
  SMTP and CGI-environment controls are not exposed in the admin page.
- Account creation uses email verification and initial password setup. Email
  reset and OTP tokens are one use and expire after 15 minutes. Nine-digit OTPs
  are stored only as salted hashes and permit five failed entries.
- Registered sessions slide with a one-hour idle timeout. Anonymous gameplay
  remains available and is reported as one aggregate `anonymous` row. The admin
  view reports account logons, completed resets, active sessions, puzzle starts,
  solves, and entries. Shared-puzzle counts stay zero until sharing is approved
  and built.
- Password reset quotas are enforced in SQLite: 5/hour per recovery cookie,
  5/hour per email, and 20/hour per source IP. OTP login-code email requests
  allow 10/hour per recovery cookie and 80/hour per source IP. Exceeded buckets
  are blocked for 24 hours and trigger an immediate admin email. Failed
  password/OTP/admin sign-ins have separate cookie/IP buckets; they do not lock
  an email account.
- The admin password is provisioned only with `admin_credentials.py` and a
  protected credential file. `deploy_ftp.py` uploads the salted hash file to
  `localstorage/admin_credentials.json`; the plaintext password is not part of
  the deployment. There is no frontend admin reset route.
- Nginx ignores `.htaccess`. A deployment should use equivalent explicit
  locations; for example, with `fcgiwrap` and a Unix socket:

  ```nginx
  location ^~ /localstorage/ { deny all; }
  location ~ ^/(?:\.git|\.ftp_password|\.env)(?:/|$) { deny all; }
  location ~ ^/(?:app|accounts|admin_credentials|deploy_ftp)\.py$ { return 404; }
  location = / {
      rewrite ^ /index.py last;
  }
  location = /index.py {
      include fastcgi_params;
      fastcgi_param SCRIPT_FILENAME $document_root/index.py;
      fastcgi_param SCRIPT_NAME /index.py;
      fastcgi_param HTTPS $https;
      fastcgi_pass unix:/run/fcgiwrap.socket;
  }
  location / { return 404; }
  ```

- Account pages are currently available in CGI mode. The standalone
  `python app.py` mode remains gameplay-only and retains its JSON store, which
  does not support private per-account puzzle isolation.
