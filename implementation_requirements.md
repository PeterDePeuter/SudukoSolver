# Sudoku Helper Implementation Requirements

These requirements define which part of the application owns each behavior.
They supplement [requirements.md](./requirements.md), which defines user-visible
behavior.

## 1. Component boundaries

- Implement the application backend and `PuzzleStore` in `app.py` using only
  the Python standard library.
- Implement browser interaction and presentation in JavaScript, HTML, and CSS.
- Treat the Python backend as the authoritative source for puzzle state,
  candidate calculations, conflict detection, undo/redo, checkpoints, and
  persisted history.
- Do not duplicate Sudoku rule calculations or puzzle-state transitions in
  JavaScript.
- Implement browser event handling and API communication in `web/app.js`.
- Define the browser controls and dialogs in `web/index.html`, and their layout
  and appearance in `web/styles.css`.
- Keep the frontend responsible for rendering backend state and translating
  user actions into backend requests.

## 2. Python backend

### 2.1 HTTP server and API

- Serve the application page, JavaScript, and stylesheet from the local Python
  HTTP server.
- Provide JSON endpoints for current state, saved puzzle history, and user
  actions.
- Serve current state from `GET /api/state`, saved history from
  `GET /api/history`, and mutations through `POST /api/action`.
- Serve the browser interface from `/` and its JavaScript and stylesheet from
  `/app.js` and `/styles.css`.
- Support the `set_main`, `toggle_free`, `clear_free`, `clear_all_free`,
  `start_solving`, `clear_attempt`, `new_puzzle`, `load_history`, `undo`,
  `redo`, `mark_checkpoint`, and `restore_checkpoint` actions.
- Validate action names, cell indexes, digits, modes, and saved puzzle data
  before applying them.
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

- Persist the current puzzle and puzzle-history entries as JSON on disk.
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
- Render the 9-by-9 board and all 81 cells from the state returned by Python.
- Render given main numbers with the selected color for their outline and,
  when fill is enabled, their interior; render solving numbers in their
  selected solid color. Preserve mode-specific size, alignment, and bold weight.
- Provide a frontend **Fill givens** switch and given/entered number color
  inputs. Apply the given color to the outline and, when enabled, the interior;
  otherwise use a transparent interior. Apply the entered color to solving
  number text and update the board immediately when these controls change.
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
- On checkpoint restoration, return focus to the cell index provided by the
  backend.
- Keep visual styling in the stylesheet rather than duplicating it in
  JavaScript.

### 3.2 User input and navigation

- Use `request` to serialize and send mutations, and `selectedNumber` to route
  mouse number-pad entry according to the selected entry mode.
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
