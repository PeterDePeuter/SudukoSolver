# Sudoku Helper Implementation Requirements

These requirements define which part of the application owns each behavior.
They supplement [requirements.md](./requirements.md), which defines user-visible
behavior.

## 1. Component boundaries

- Implement Sudoku rules, gameplay transitions, the standalone HTTP server, and
  `PuzzleStore` in `app.py` using only the Python standard library.
- Keep `index.py` as the CGI request and response adapter. Put account, mail,
  authentication, session, and admin service logic in `accounts.py` rather than
  growing the gameplay module with those concerns.
- Implement browser interaction and presentation in JavaScript, HTML, and CSS.
- Treat the Python backend as the authoritative source for puzzle state,
  candidate calculations, conflict detection, undo/redo, checkpoints, and
  persisted history.
- Do not duplicate Sudoku rule calculations or puzzle-state transitions in
  JavaScript.
- Implement gameplay browser event handling and API communication in
  `web/app.js`; implement account and admin page behavior in `web/account.js`
  and `web/admin.js`.
- Define the browser controls and dialogs in `web/index.html`, and their layout
  and appearance in `web/styles.css`.
- Keep the frontend responsible for rendering backend state and translating
  user actions into backend requests.
- Implement the header's **Github** link in the frontend HTML and style it with
  the other header actions. It must open
  `https://github.com/PeterDePeuter/SudukoSolver`.
- Render the header account link as an inline-flex button so its font and
  alignment match the other ribbon actions. Use 14px text for action buttons
  and consistent button typography; preserve the larger number-pad digits.
- Use a rightmost gear icon button to open and close the Workflow and
  appearance panel. Keep its accessible name and `aria-expanded` state in sync;
  use an inline SVG with `currentColor` so the icon remains visible when the
  button colors invert while the panel is open. Match the other ribbon buttons'
  height.
- Make Responsive the default layout. Show the Responsive/Frozen checkbox only
  on recognized PC platforms; force Responsive and hide the checkbox on other
  devices. Restore explicit PC choices from browser storage.
- Hide the application title in Responsive, use the compact **Github** link,
  and label the tactics switch **Tactics** / **Play** according to its action.

## 2. Python backend

### 2.1 HTTP server and API

- Serve the application page, JavaScript, stylesheet, and gameplay
  API from the local Python HTTP server in standalone mode. In CGI mode, route
  the same gameplay behavior through `index.py`, which imports and uses
  `app.py` without starting a persistent backend process.
- Provide JSON endpoints for current state, saved puzzle history, and user
  actions.
- Serve current state from `GET /api/state`, saved history from
  `GET /api/history`, and mutations through `POST /api/action`.
- Skip solving-technique discovery for state requests by default. Run it only
  when the client explicitly requests technique findings for the tactics view;
  helper and blinking-candidate calculation remains available on every state.
- Serve the browser interface from `/` and its JavaScript and stylesheet from
  `/app.js` and `/styles.css`.
- In CGI mode, route the gameplay, account, admin, asset, and JSON API requests
  through `index.py` using the `route` query parameter. Keep session, cookie,
  HTTP response, and admin authorization checks in the CGI adapter/service
  boundary rather than in browser code.
- Support the `set_main`, `toggle_free`, `clear_free`, `clear_all_free`,
  `import_puzzle_string`, `start_solving`, `clear_attempt`, `new_puzzle`,
  `load_history`, `undo`, `redo`, `mark_checkpoint`, and `restore_checkpoint`
  actions.
- Validate action names, cell indexes, digits, modes, and saved puzzle data
  before applying them.
- Import Sudoku strings only in data-entry mode on an empty board. Normalize
  whitespace, require exactly 81 cells, accept digits 1-9 and `0` or `.` for
  empty cells, and apply the imported givens atomically.
- Return clear client errors for invalid actions, explicit server errors for
  failed writes, and a clear startup failure for unreadable persisted data.

### 2.2 Puzzle state and Sudoku analysis

- Use `empty_state` to create the initial board and `validate_state` to validate
  and normalize persisted board data.
- Use `peer_indices` to define row, column, and box peers; use `analyze_state`
  to calculate helpers, conflicts, blinking digits, and explanations.
- Own the canonical 81-cell puzzle state, including each cell's main number,
  given status, and free numbers.
- Calculate helper candidates from the current main numbers for empty cells in
  solving mode.
- Detect duplicate main numbers in rows, columns, and 3-by-3 boxes without
  rejecting or removing conflicting input.
- Determine every reason a helper digit blinks: a cell has only one candidate,
  or a candidate is the only possible location in a row, column, or box.
- Return a stable catalog of the 38 named solving techniques, grouped by
  difficulty, with availability and the current placements, eliminations,
  candidate digits, impacted cells, and explanation for each detected move.
- Calculate technique deductions from backend candidates. Keep technique
  enablement, focus, layout, and display preferences in the frontend.
- Persist enabled technique IDs in browser storage, including an empty list
  when the user turns all techniques off.
- For each blinking helper, return the zero-based indexes of main-number cells
  that cause it to be unique, including candidate blockers for single-candidate
  cells and same-digit blockers for unique unit positions.
- Return candidate lists, blinking digits and their reasons, conflict flags,
  undo/redo availability, and checkpoint information as state for the frontend.
- Include each cell's main number, given status, free numbers, helpers,
  blinking helpers, blinking-helper reasons and cause-cell indexes, and
  conflict status in the returned board state.

### 2.3 Editing, undo, and checkpoints

- Implement puzzle transitions and their validation in `PuzzleStore`; request
  handlers must not modify cell data directly.
- Treat numbers entered in data-entry mode as givens and prevent their editing
  in solving mode.
- Keep free-number edits separate from main-number edits and exclude them from
  undo/redo history.
- Record solving main-number changes in an edit timeline with a cursor so that
  undo and redo can move through edits in either direction.
- Discard the redo branch after a new main-number edit and discard checkpoints
  positioned in that abandoned branch.
- Store checkpoint positions in the edit timeline. Restoring the latest
  checkpoint must move the timeline cursor to that position, preserve givens
  and free numbers, remove the restored checkpoint, and return its cell index
  to the frontend.
- Keep the edit timeline and checkpoints session-only. Renumber remaining
  checkpoints consecutively after removal.

### 2.4 Persistence and history

- In standalone mode, persist the current puzzle and puzzle-history entries as
  JSON on disk.
- In CGI mode, persist each private browser/account workspace in SQLite under
  `localstorage/`; keep account records, authentication sessions, logons,
  recovery tokens, rate limits, audit events, and puzzle activity there too.
- Keep account and admin services in `accounts.py`. Do not make standalone
  `python app.py` depend on the CGI account database or login flow.
- Write saved state atomically so an interrupted write does not leave a
  partially written data file.
- Save a history snapshot when solving begins only if its 81-cell given
  signature is not already in history. Deduplicate legacy history on load,
  retaining the newest snapshot for each given signature and persisting the
  cleanup.
- Return each history entry's given-number array, given count, and stable
  identifier from the history endpoint.
- Recalculate helpers and conflicts from persisted puzzle data instead of
  storing derived analysis as authoritative state.

## 3. JavaScript frontend

### 3.1 Rendering and presentation

- Use `initialize` to load initial state, `render` to synchronize controls, and
  `renderBoard` to draw the cells from backend data.
- Provide a show/hide control in data-entry mode for the canonical
  81-character row-major string (`0` for empty cells). Generate it on request,
  not during solving gameplay. Show an import field only when the board is
  empty in data-entry mode, and submit imports through `request`.
- Render the 9-by-9 board and all 81 cells from the state returned by Python.
- Size main numbers and candidate digits relative to the rendered board. Fill
  empty cells with a full-cell 3-by-3 candidate grid; fit free notes in the
  lower cell area when a main number is also present.
- Render **Solve one** in the right-side controls above the Main number/Free
  number radio choices. Keep those choices accessible as a named group without
  a visible group heading.
- Keep the layout-mode checkbox PC-only and Responsive by default; hide the
  checkbox and force Responsive on other devices. Hide the title in Responsive
  while retaining the current puzzle-mode status.
- In Hidden and Helpers displays, center entered solving numbers in the full
  cell using the same large font size as given numbers.
- Put the **Display** label to the left of its dropdown on the same line, and
  provide Hidden, Helpers, Hints only, Hints & Free Numbers, and Free numbers
  choices in that order.
- In Hints only mode, render the green background for blinking-helper cells
  without rendering candidate digits. Preserve the Helpers mini-grid and main
  number layout.
- In Hints & Free Numbers mode, hide calculated helper digits, show
  blinking-helper backgrounds, and render user-entered free numbers over those
  backgrounds. Keep this display selected when a free number is entered.
- When Hints only is selected, uncheck both reason switches but leave them
  enabled so the user can turn them on at will.
- When Hints & Free Numbers is selected, uncheck and disable both reason
  switches.
- In Hints only, retain the helper candidate-grid spacing without rendering any
  helper digits. In Hints & Free Numbers, render only user-entered free numbers
  in that grid while preserving blinking-helper backgrounds.
- Suppress context menus across the entire Sudoku board. On right-button press
  over a cell with calculated candidates, temporarily render all of them,
  preserving blink styling even when the selected display hides them. Do
  nothing when the cell has no helpers. On pointer release/cancel or window
  blur, restore the original child elements without sending an API action or
  changing display or reason-switch settings.
- Provide a **Show helper for cell** button to the right of the selected-cell
  number controls. Enable it only when the selected cell has helpers; while
  pressed, reveal them with the same temporary renderer as right-click and
  restore the original child elements on release. Support pointer and keyboard
  press/release, and restore on blur.
- In Free numbers and Hints & Free Numbers modes, render free notes alongside
  any main number; split the cell between the main number and free-number grid.
- Render given main numbers with the selected color for their outline and,
  when fill is enabled, their interior; render solving numbers in their
  selected solid color. Preserve mode-specific size, alignment, and bold weight.
- Provide a frontend **Fill** switch and given/entered number color
  inputs. Apply the given color to the outline and, when enabled, the interior;
  otherwise use a transparent interior. Apply the entered color to solving
  number text and update the board immediately when these controls change.
- Persist the fill choice and both colors in a browser cookie from JavaScript,
  and restore them before the initial board render. Keep these display
  preferences client-side rather than adding them to puzzle persistence.
- Render only the selected candidate type in empty cells.
- Render blinking helper digits and expose their backend-provided reasons on
  hover.
- Provide independent **Show reason** and **Highlight reason** switches,
  enabled by default and managed entirely in the frontend.
- When **Show reason** is enabled, show the backend-provided explanation when a
  blinking helper digit is hovered; otherwise omit its tooltip text.
- When **Highlight reason** is enabled, hovering a green helper cell highlights
  the corresponding backend cause-cell indexes and clears them when hover ends.
- Render a small 9-by-9 givens thumbnail beside each history entry using its
  given-number array from the history endpoint.
- Render conflict indication, selected-cell state, checkpoint borders, mode
  labels, undo/redo availability, checkpoint status, and history dialogs from
  backend state.
- Render the alternate tactics layout with all technique checkboxes,
  an all-techniques switch, current-availability markers, focused explanation,
  target-cell highlights, and selected-target linked-cell highlights.
- Use **Tactics** on the header control to enter that layout and **Play** to
  return to the puzzle.
- Keep technique previews separate from standard helper rendering and solve
  actions. Helpers and Hints only continue to use all backend helper candidates
  and blinking singles, while Space and **Solve one** continue to use the
  original blinking-helper data regardless of tactic focus.
- On checkpoint restoration, return focus to the cell index provided by the
  backend.
- Keep visual styling in the stylesheet rather than duplicating it in
  JavaScript.

### 3.2 User input and navigation

- Use `request` to serialize and send mutations, and `selectedNumber` to route
  mouse number-pad entry according to the selected entry mode.
- Route keyboard digits according to the selected entry-mode radio. Allow
  free-number keyboard entry, including Shift-plus-digit, to toggle notes in
  occupied cells and givens without changing their main numbers.
- Make free-number notes visible after keyboard entry. Keep Hints & Free Numbers
  selected and preserve its hint backgrounds when notes are entered.
- Allow digit key events while an entry-mode radio has focus; leave its
  arrow-key and Space-key interactions to the radio control.
- On Space, enter a selected cell's helper only when exactly one digit blinks;
  otherwise show an explanatory message when multiple digits blink.
- Show **Solve one** only when a blinking helper exists. Choose the topmost,
  then leftmost blinking cell and enter its digit only when unambiguous;
  otherwise report the ambiguity without changing the board.
- Place the **Solve one** button in the right-side controls above the entry-mode
  radios. Give the Main number/Free number radio group an accessible name but
  no visible heading.
- Maintain the currently selected cell in the browser and move selection and
  focus with mouse clicks and arrow keys without wrapping at board edges.
- Provide mouse and keyboard entry for main numbers and free numbers, following
  the selected entry mode and current application mode.
- Send each state-changing action to the Python API and render the returned
  state.
- Serialize state-changing requests so rapid user actions are applied in order.
- Display backend or network errors in the application status area instead of
  treating failed actions as successful.
- Manage confirmation dialogs for clearing an attempt or starting a new puzzle.

## 4. Frontend and backend contract

- Use zero-based cell indexes from 0 through 80 in API requests and responses.
- Represent main numbers and free numbers as digits 1 through 9; use `null` for
  an empty main number.
- Return the current mode, all cell state and analysis, undo/redo availability,
  and active checkpoints in the state response.
- Keep API action inputs and returned state compatible with both mouse and
  keyboard interaction.
- Keep HTML element identifiers used by JavaScript unique and stable when
  rearranging the page layout.

## 5. CGI account and admin behavior

- Support password sign-in by registered username or email. Quick-code and
  recovery flows use email. Registration collects username and email, then
  verifies the email and sets the initial password through a one-time link.
- Use one shared sign-in screen for users and the fixed `admin` username.
  Enforce admin authorization in `index.py` on each protected API request.
- After successful user password or OTP sign-in, return to gameplay. The
  signed-in account page hides sign-in forms, displays personal logon history,
  and offers anonymous-puzzle attachment only when it will not overwrite an
  existing account puzzle.
- Sign-out sends its POST to the CGI API and navigates to `/` after a successful
  HTTP response. Do not wait for or require a JSON response body to navigate.
- After a password-reset request succeeds, return to `/`. After a password is
  successfully changed from a reset link, also return to `/`; email
  verification returns to sign-in after the initial password is set.
- Admin user management includes row-selection checkboxes and bulk deletion.
  The admin page does not expose CGI environment details.
