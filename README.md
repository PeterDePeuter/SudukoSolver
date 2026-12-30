# Sudoku Helper

A dependency-free Sudoku assistant with a Python standard-library HTTP server.
It calculates candidates and flags conflicts, but never fills in a solution
automatically.

## Run

Requires Python 3.10 or later; there are no packages to install.

```powershell
python app.py
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000) in a desktop browser. To use
a different port or persistence file:

```powershell
python app.py --port 8080 --data C:\Users\you\sudoku-data.json
```

The application header includes a **Sudoku Helper on GitHub** link to the
[project repository](https://github.com/PeterDePeuter/SudukoSolver).

The active puzzle and puzzle history are saved to `.sudoku_data.json` beside
`app.py` by default. Undo and redo stacks intentionally exist only in the
running application session.

## Use

- In data-entry mode, use **Show Sudoku string** to reveal the current board as
  81 row-major characters (`0` means empty). On a blank board, paste an
  81-cell string using `0` or `.` for empty cells; whitespace is ignored.
- Select a cell, then use the on-screen number pad or press `1`–`9` to enter a
  main number.
- Candidate notes are hidden by default. Choose **Helpers**, **Free numbers**,
  or a hints display from the **Display** dropdown while solving.
- Choose **Solving Tactics** in the header to replace the side controls with a
  four-section technique selector. Each technique can be enabled separately;
  **All techniques** toggles the full set, and selections persist after refresh.
  Technique discovery runs only when the tactics view requests it, leaving
  normal gameplay state loads fast. Techniques that can make progress now are
  marked **NOW**. Selecting a technique highlights its target cells;
  selecting a target highlights the linked cells and shows a cell-specific
  explanation.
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
  number. Candidate digits use a bold 3-by-3 layout.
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
- In solving mode, choose **Free number** as the entry action to make keyboard
  digits and the number pad toggle free numbers. `Shift` + `1`–`9` also toggles a
  free number. Entry switches the display to **Free numbers**, except in
  **Hints & Free Numbers**, where notes appear over the hint backgrounds.
- Press Space to enter the selected cell's single blinking helper. **Solve
  one** fills the topmost, then leftmost, unambiguous blinking cell.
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
python -m unittest -v
```
