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
- Keep each browser's puzzle store private and separate for the initial CGI
  implementation.

## 2. Request lifecycle and routing

- The web server starts `index.py` for each CGI request and supplies the usual
  CGI environment variables and request body.
- `index.py` imports `app.py`, constructs the request's store, routes the
  request, writes CGI response headers and a response body, then exits.
- The page, stylesheet, JavaScript, and JSON API are all routed through the CGI
  script. The application uses a `route` query parameter so the public URL can
  remain the same script URL for every resource.
- Supported page and asset routes are `/`, `/account`, `/admin`, `/app.js`,
  `/account.js`, `/admin.js`, and `/styles.css`. Gameplay APIs are `/api/state`,
  `/api/history`, and `/api/action`; account and admin APIs are handled by the
  dedicated `accounts.py` service through `index.py`.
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
- Each persistent browser workspace has a random opaque identifier and its own
  puzzle state and history rows. One browser workspace cannot load another
  workspace's puzzle by choosing a URL or request parameter.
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
  selects the browser's private puzzle store.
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
- Puzzle stores are private by browser identifier, not protected by an account
  login. A person with access to a browser's workspace cookie can access that
  workspace.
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
| Puzzle ownership | One private persistent workspace per browser | Prevents users from sharing or overwriting one global puzzle. |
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
