# Sudoku Helper

Use the deployed Sudoku Helper at [sudoku.depeuter.org](https://sudoku.depeuter.org).

## What it does

Sudoku Helper is intended to help you solve a Sudoku puzzle you already have,
for example, one printed on paper. It can be useful when you are stuck, have
made mistakes, or find your handwritten candidate notes hard to read.

The helper does not check the puzzle as a whole for validity or solvability.
It flags duplicate numbers in a row, column, or 3-by-3 box, but otherwise
does not stop you from entering an incorrect number.

The **Display** selector offers several levels of help:

- **Hidden** hides helper candidates and free-number notes.
- **Helpers** shows possible candidates in empty cells. When a naked or hidden
  single is available, its digit blinks so you can spot the placement directly.
- **Hints only** highlights cells where a naked or hidden single is available
  without showing candidate digits, leaving you to work out the number.
- **Hints & Free Numbers** keeps those single-cell highlights while showing
  your own free-number notes.
- **Free numbers** shows only notes you enter yourself, with no calculated
  candidates or single hints, so you solve the puzzle without that assistance.

For more help:

- If you get stuck, open **Tactics** to explore common solving techniques.
  Select a technique and a highlighted cell to see whether it applies and how
  the move works; the explanation may help you recognize the pattern next time.
- **Solve one** enters one available naked or hidden single. Depending on the
  puzzle's difficulty, repeating this may solve the entire puzzle.

## How to start

1. Open the Workflow panel with the gear in the top-right corner if it is
   closed. Use **Puzzle history** to load a puzzle you saved earlier.
2. To enter a new puzzle, start with an empty board. If you are already solving
   a puzzle, choose **Return to data entry**, then **Enter new puzzle**.
3. If you have an 81-character Sudoku string, use **Show Sudoku string** to
   enter it. Otherwise, select cells and type the given numbers in their
   corresponding positions.
   With a keyboard, use the arrow keys to move between cells and `1`–`9` to
   enter numbers. Or click cells and use the on-screen number pad; you can mix
   the two input methods.
4. When you have finished entering the puzzle, choose **Start solving** in the
   top ribbon. The gear collapses or opens the Workflow panel; **Play** returns
   from the Tactics view to the puzzle.
5. To abandon a solve, choose **Return to data entry**. Select **Clear solve
   attempt** to restart the same puzzle, or **Enter new puzzle** to clear it
   and enter another. Use **Puzzle history** whenever you want to load a saved
   puzzle.

### Showing helpers in “Hints only”

Choose **Hints only**; green cells are the ones with an easy-to-find solution.
To see the candidates, tap **Hint** beside the Display selector to reveal
them in one green cell. Hint stays active until tapped again or a main or free
number is entered. While active, the reveal follows the selected green cell;
if the selected cell is not green or no cell is selected, it shows the
top-left green cell instead. Selecting another green cell moves the reveal
there and hides it in the previous cell. The rest of the board stays in
**Hints only**. The button is unavailable when there are no green cells.

### Taking it easy with “Solve one”

When you choose **Hints only** or **Helpers**, cells with an easy-to-find
solution are highlighted. With **Helpers**, the solution number also blinks.
Press **Solve one** to fill the selected cell if it can be solved; otherwise,
it fills the top-left solvable cell. With **Hints only**, you can select a
highlighted cell and solve it without revealing the solution numbers in other
cells.

### Taking a guess with checkpoints

If you want to try an uncertain number, select its cell and choose **Mark
checkpoint on selected cell** before entering it. If the guess leads to a
dead end, choose **Restore latest checkpoint** to undo main-number edits made
since that checkpoint. You can mark another checkpoint before your next guess;
restoring again takes you back to an earlier checkpoint. Checkpoints do not
change the puzzle's givens or your free-number notes.

A dependency-free Sudoku assistant with a Python standard-library HTTP server.
It calculates candidates and flags conflicts, but never fills in a solution
automatically.

## Project layout

- `requirements/` contains product, frontend, CGI, and implementation documents.
- `src/python/` contains the standalone server and CGI Python modules.
- `src/web/` contains the HTML, JavaScript, CSS, and SVG assets.
- `tests/` contains unit tests.
- `deploy/` contains FTP automation and server configuration examples.
- `runtime/` contains local runtime data and credential files; it is excluded from Git.

## Run

Requires Python 3.10 or later; there are no packages to install.

```powershell
python src/python/app.py
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000) in a browser. Responsive
is the default layout. On recognized PC platforms, use the Responsive checkbox
to switch between Responsive and Frozen; the explicit choice is saved in that
browser. Other devices always use Responsive. To use a different port or
persistence file:

```powershell
python src/python/app.py --port 8080 --data C:\Users\you\sudoku-data.json
```

The application header includes a **Github** link to the
[project repository](https://github.com/PeterDePeuter/SudokuSolver).
The rightmost gear opens and closes the Workflow and appearance panel; its
colors invert while open. The header's **Tactics** button opens the technique
view; **Play** returns to the puzzle.

The active puzzle and puzzle history are saved to `runtime/.sudoku_data.json`
by default. Undo and redo stacks intentionally exist only in the running
application session.

## CGI deployment

`src/python/index.py` is a CGI entry point that imports `app.py` and handles each request
without a persistent Python backend process. Its private per-browser puzzle
stores use SQLite from Python's standard library. See
[requirements/cgi_requirements.md](./requirements/cgi_requirements.md) for the CGI routing, cookie,
storage, and web-server integration design. Apache can run the script as CGI;
Nginx needs a CGI adapter such as `fcgiwrap`. The account and admin pages are
available in CGI mode; `python src/python/app.py` keeps its existing standalone gameplay
and JSON persistence behavior.

CGI account features need a configured SMTP relay and the canonical HTTPS CGI
URL in `SUDOKU_PUBLIC_URL` (for example, `https://your-host/index.py`). Set
`SUDOKU_SMTP_HOST`, `SUDOKU_SMTP_FROM`, and
optionally `SUDOKU_SMTP_PORT` (default `587`), `SUDOKU_SMTP_USERNAME`,
`SUDOKU_SMTP_PASSWORD`, and `SUDOKU_SMTP_STARTTLS` (default enabled) in the CGI
process environment. Keep real values out of the repository.

Password sign-in accepts a registered username or email address; quick-code
sign-in and recovery use the email address. Registration asks for a username
and email, then emails a one-time link for email verification and initial
password setup. Successful sign-in returns to gameplay. The account page shows
login history and offers to attach the anonymous puzzle only when one can be
attached. Successful sign-out and password-reset flows return to `/`.

For Apache, `deploy/.htaccess` sets the current `SSL_SUDOKU_*` values. ICDSoft runs
CGI through suEXEC, which filters environment variables; the `SSL_` prefix is
preserved by suEXEC, and the application maps these names back to its
`SUDOKU_*` settings. Keep any real SMTP password in the server copy of
`.htaccess` only. For other Apache hosts, the application also accepts plain
`SUDOKU_*` names. For IIS, the
placeholders in `deploy/web.config` are comments because the current `CgiModule`
handler does not accept a per-script environment block there. Set the values
on the IIS application pool in the server's `applicationHost.config` and
recycle that pool. `deploy/web.config` sets `index.py` as the default document and
preserves CGI response bodies. The account feature reads these settings under
both servers.

The admin page uses the shared sign-in screen and provides account management,
including checkbox selection and bulk account deletion. It does not expose SMTP
diagnostics or CGI environment details.

Create or reset the one private administrator credential file by running
`python src/python/admin_credentials.py` on a machine with filesystem access to the
deployment data directory. It prompts for the admin email and password and
stores only a salted scrypt hash in `runtime/admin_credentials.json`.
To check a password against the file without echoing it, run
`python src/python/admin_credentials.py --check` on the same machine and with the same
`SUDOKU_ADMIN_CREDENTIALS` setting as the CGI process.
The FTP deploy script transfers that credential file to the server's
`localstorage/` directory. User, session, and puzzle data stay in
`runtime/sudoku_cgi.sqlite3` locally and `localstorage/sudoku_cgi.sqlite3` on the
server, and are not part of deployments.

If IIS returns HTTP 500, `deploy/web.config` asks IIS to preserve the CGI response so
the app's JSON error can be seen. Detailed Python tracebacks are appended to
`localstorage/cgi_errors.log`; the log contains exception details, so read it
on the server and keep the directory inaccessible over HTTP. The IIS
application-pool identity needs write permission to `localstorage/` for the
database and this diagnostic log. The password, request body, and cookies are
not written to this log.

## Use

- In data-entry mode, use **Show Sudoku string** to reveal the current board as
  81 row-major characters (`0` means empty). On a blank board, paste an
  81-cell string using `0` or `.` for empty cells; whitespace is ignored.
- Select a cell, then use the on-screen number pad or press `1`–`9` to enter a
  main number.
- Candidate notes are hidden by default. Choose **Helpers**, **Free numbers**,
  or a hints display from the **Display** dropdown while solving.
- Choose **Tactics** in the header to replace the side controls with a
  four-section technique selector. Each technique can be enabled separately;
  **All techniques** toggles the full set, and selections persist after refresh.
  Technique discovery runs only when the tactics view requests it, leaving
  normal gameplay state loads fast. Techniques that can make progress now are
  marked **NOW**. Selecting a technique highlights its target cells;
  selecting a target highlights the linked cells and shows a cell-specific
  explanation.
- In the tactics view, choose **Play** in the header to return to the puzzle.
- The tactics selector includes 38 techniques grouped from very simple to very
  advanced. Technique focus does not change Helpers, Hints only, Space, or
  **Solve one**: the displays still show all helper candidates and blinking
  cells, while the solve actions still use the original blinking-helper data.
- The compact selector uses multiple columns. The board stays on the left and
  the focused technique explanation appears beneath it.
- **Hints only** shows blinking-helper backgrounds without candidate digits and
  keeps the same layout as **Helpers**. **Hints & Free Numbers** also hides
  computed helper digits, but shows your free-number notes over those hint
  backgrounds.
- Right-click and hold a cell with helpers to reveal all its candidates,
  including blinking ones; release to restore the previous display. Right-click
  anywhere on the board suppresses the browser context menu.
- Use **Show helper for cell** to reveal candidates in the selected cell while
  the button is held; release to restore its previous display.
- In **Free numbers** display, notes can appear beneath a given or entered main
  number. Candidate digits use the full cell when it is empty; notes alongside
  a main number scale to fit the lower area.
- Hover over a blinking helper to see why it is blinking. Hover over its green
  cell to highlight the numbers causing it. If multiple Sudoku rules make it
  blink, all reasons and their cause cells are shown.
- Use the **Show reason** and **Highlight reason** switches to enable or disable
  the explanation tooltip and cause-cell highlighting independently. Both are
  enabled by default. Entering **Hints only** switches both off but leaves them
  available to turn on; **Hints & Free Numbers** switches them off and disables
  them.
- In **Hidden** and **Helpers** displays, givens and solving numbers share the
  same large, centered size. The given-number color controls their outline and
  optional fill; solving numbers use their selected solid color.
- Use **Fill** to fill the given-number interior with its chosen color or make it
  transparent. The adjacent color squares choose the given outline/fill and
  entered-number colors. These appearance settings are saved in a browser
  cookie and restored on the next visit.
- In solving mode, choose **Free number** to make keyboard digits and the
  number pad toggle free numbers; choose **Main number** for main-number entry.
  `Shift` + `1`–`9` also toggles a free number. Entry switches the display to
  **Free numbers**, except in
  **Hints & Free Numbers**, where notes appear over the hint backgrounds.
- Press Space to enter the selected cell's single blinking helper. The
  **Solve one** button appears in the right column above the Main number/Free
  number choices when a blinking helper exists; it fills the topmost, then
  leftmost, unambiguous blinking cell.
- Use the arrow keys to move the selected cell; movement stops at board edges.
- Use `Backspace`/`Delete` or **Remove main number** to remove a solving number.
- Select a cell and use **Mark checkpoint on selected cell** to bookmark the
  current solving-edit position. **Restore checkpoint** rewinds main-number
  edits to the newest checkpoint; restore again to reach earlier checkpoints.
  Checkpoint restore does not change givens or free notes, and checkpoints are
  kept only for the current application session.
- Given numbers are entered in data-entry mode and become read-only in solving
  mode.
- Use **Return to data entry** to clear the solve attempt or begin a new puzzle.
- Puzzle history keeps one entry per distinct arrangement of givens and shows a
  small board thumbnail beside each saved puzzle.

Run the focused tests with:

```powershell
python -m unittest discover -s tests -v
```
