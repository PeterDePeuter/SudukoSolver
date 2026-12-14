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

The active puzzle and puzzle history are saved to `.sudoku_data.json` beside
`app.py` by default. Undo and redo stacks intentionally exist only in the
running application session.

## Use

- Select a cell, then use the on-screen number pad or press `1`–`9` to enter a
  main number.
- Candidate notes are hidden by default. Choose **Helpers** or **Free numbers**
  in the candidate display control to show that type of note in empty cells
  while solving. Only one type is shown at a time; candidate digits are bold.
- Hover over a blinking helper to see why it is blinking. Hover over its green
  cell to highlight the numbers causing it. If multiple Sudoku rules make it
  blink, all reasons and their cause cells are shown.
- Use the **Show reason** and **Highlight reason** switches to enable or disable
  the explanation tooltip and cause-cell highlighting independently. Both are
  enabled by default.
- In **Helpers** display, givens and solving numbers share the same large,
  centered size. The given-number color controls their outline and optional
  fill; solving numbers use their selected solid color.
- Use **Fill givens** to fill the given-number interior with its chosen color or
  make it transparent. The adjacent color squares choose the given outline/fill
  and entered-number colors.
- In solving mode, choose **Free number** on the number pad or press
  `Shift` + `1`–`9` to toggle a free number. Free-number entry automatically
  switches the candidate display to **Free numbers** so the result is visible.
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
