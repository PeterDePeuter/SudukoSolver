# Sudoku Helper Requirements

## 1. Overview

The Sudoku Helper is a browser-based application that lets a user enter a Sudoku
puzzle and work through it one step at a time.

The allocation of behavior between backend and frontend is specified in
[implementation_requirements.md](./implementation_requirements.md).

### 1.1 Scope

- Use Python for the backend.
- Use a web interface for the frontend.
- Use no external dependencies.
- Support desktop, tablet, and phone browsers. Responsive is the default layout
  on non-PC devices and when no layout preference is saved.
- Show the Responsive/Frozen choice only on recognized PC platforms; force
  Responsive on other devices. Preserve an explicit PC user's saved choice.
- Frozen retains its 1240px minimum width and horizontal scrolling below its
  combined desktop columns. Responsive is intended to fit widths down to 320 CSS
  pixels.
- Do not automatically solve the puzzle.
- Leave puzzle completion decisions to the user.

### 1.2 Application layout

- Show the application title and current mode at the upper left in Frozen. Hide
  the title, but retain the current mode, in Responsive.
- Put global actions in the top ribbon, including the **Github** repository
  link and a rightmost gear button that opens or closes Workflow and
  appearance. Invert the gear/button colors while that panel is open. Use
  **Tactics** to enter the tactics layout and **Play** to return to the puzzle.
- Align the account login link with other ribbon buttons and use the same
  readable button typography.
- Keep the Responsive/Frozen choice in the ribbon on recognized PC platforms
  only. Non-PC devices always use Responsive.
- In Responsive, move Display to the ribbon, collapse Workflow and appearance
  by default, and put puzzle history beside Undo/Redo in that panel. Keep number
  appearance and the Show reason/Highlight reason switches in that panel.
- In Frozen, use the existing three-column workspace in one horizontal row:
  - Place edit history, checkpoints, and start-over controls in the left column,
    in that order.
  - Place the Sudoku grid in the center column.
  - Place selected-cell information, candidate display, entry-mode choices,
    number pad, cell-edit controls, and action status in the right column.
- Keep the three columns in one row at the supported desktop viewport sizes.
- Do not resize the board or controls to accommodate this layout; allow
  horizontal scrolling when the available viewport is narrower than the
  combined columns.
- In Responsive, reflow to three columns on wide screens, two columns on
  medium screens, and one column on narrow screens. Keep the board square and
  fit to available width; use a sticky number keypad on phones.
- In Responsive, omit the persistent Selected cell panel and keep all cell
  editing controls reachable.
- Place **Solve one** in the right column above the Main number/Free number
  choices; omit a visible heading for those self-explanatory choices.
- Provide a tactics layout that keeps the board on the left,
  places the technique selector in the full right column, and shows the
  focused technique explanation beneath the board. Use compact multiple
  columns in the selector to minimize scrolling.
- Group the technique checkboxes into **Very Simple**, **Simple**,
  **Advanced**, and **Very Advanced** sections. Provide an all-techniques
  switch and mark techniques that can currently make progress.
- A focused technique highlights the cells where it can act. Selecting one of
  those target cells highlights only the linked cells in a distinct color and
  explains the selected move using the actual candidate and any relevant
  placed numbers.
- Keep solving-technique discovery off the regular gameplay state-loading path;
  run it only while requesting technique previews in the Solving Tactics view.
  Remember enabled/disabled technique selections after refresh.
- Technique focus must not alter Helpers, Hints only, Space, or **Solve one**.
  Helpers and Hints only retain their all-candidate and all-blinking displays;
  Space and **Solve one** continue to use the original blinking-helper data.
- Keep confirmation and puzzle-history dialogs above the main workspace.
- In data-entry mode, provide a button to show or hide the current board as an
  81-character, row-major Sudoku string, using `0` for empty cells. Generate
  the string only when requested, not during solving gameplay.
- When the board is empty in data-entry mode, allow importing an 81-cell
  Sudoku string. Accept `0` or `.` for empty cells and ignore whitespace;
  reject malformed input and imports into a non-empty or solving board.

## 2. Board

### 2.1 Board layout

- Display a 9-by-9 grid.
- Divide the grid into nine 3-by-3 boxes.
- Render the boundaries between 3-by-3 boxes thicker than the regular grid lines.

### 2.2 Sudoku rules

- A completed valid board contains digits 1 through 9 exactly once in every row,
  column, and 3-by-3 box.
- Each main number must be between 1 and 9.
- Conflicting input must remain visible and must be marked for the user.
- The application must not reject or erase conflicting input.

## 3. Cell Content

Each cell may contain:

| Content | Meaning | Area |
| --- | --- | --- |
| Main number | The number occupying the cell | Full cell for givens and Hidden/Helpers; top area with free notes |
| Helper numbers | Candidates calculated from the current main numbers | Full-cell 3-by-3 grid in an empty cell |
| Free numbers | Candidates entered and controlled by the user | Full-cell 3-by-3 grid in an empty cell or a fitted lower area below a main number |

- Center given numbers vertically and horizontally and let them use the full
  cell unless free numbers are also shown in that cell.
- In Hidden and Helpers displays, center solving numbers in the full cell using
  the same large font size as given numbers.
- In Free numbers display, position solving numbers at the top of the cell with
  minimal margin.
- Let candidate grids fill an empty cell and scale their digits with the board;
  fit free notes in the lower part of a cell when it also contains a main
  number.
- Make candidate digits as large as possible without overlapping the main number.
- Label the candidate selector **Display**, with the label to the left of the
  dropdown on the same line.
- Provide five display choices in this order: Hidden, Helpers, Hints only,
  Hints & Free Numbers, and Free numbers.
- Hints only shows the light-green background on cells with blinking helpers,
  without rendering candidate digits. Preserve the same mini-grid and main
  number layout as Helpers.
- Hints & Free Numbers also hides calculated candidate digits and shows the
  light-green background for blinking-helper cells. Show user-entered free
  numbers in the candidate grid over that background without changing the
  selected display mode.
- When Hints only is selected, switch off Show reason and Highlight reason but
  leave both switches enabled so the user can turn them on at will.
- When Hints & Free Numbers is selected, switch off and disable both switches.
- Hide both types of candidate numbers by default to keep the board uncluttered.
- Reset the candidate display to Hidden when the application page is loaded.
- Never show helper and free numbers at the same time.
- When visible, show the selected candidate type in a bold 3-by-3 arrangement
  within empty cells.
- In Free numbers display, allow main numbers and free-number notes to appear
  simultaneously. Put the main number in the top area and the free-number grid
  in the lower area of the cell, scaling the notes to fit without clipping.

### 3.1 Main numbers

- A main number is either a puzzle-given number or a solving number.
- Display given numbers using the selected given-number color for their outline
  and, when filled, their interior. Display solving numbers in their selected
  solid color. Keep both types bold so they remain visually distinct.
- Provide a **Fill** switch that fills the given-number interior with the
  selected given-number color when enabled and makes it transparent when
  disabled. Default to fill enabled.
- Provide two color chooser squares beside the fill switch. The given-number
  chooser changes the outline color, and the entered-number chooser changes the
  color of solving numbers. Default to black outlines and dark green entered
  numbers.
- Apply fill and color choices immediately while the user changes them.
- Save the fill choice and both selected colors in a browser cookie, and restore
  them when the application is opened again.
- In Helpers display, give solving numbers the same large font size as given
  numbers; in other displays, keep solving numbers smaller.
- Make given numbers read-only during solving.
- A cell can contain at most one main number.

### 3.2 Helper numbers

- Calculate helpers from the current main numbers.
- Show a helper number only when it does not conflict with a main number in the
  same row, column, or 3-by-3 box.
- Do not calculate or display helpers in data-entry mode.
- Calculate helpers for all empty, non-given cells when solving begins.
- Recalculate all helpers whenever a main number is added or removed.
- If an empty cell has exactly one helper number, blink that digit, not the cell.
- In a row, column, or 3-by-3 box, if a candidate digit appears in exactly one
  empty cell's helper numbers, blink that digit in that cell, not the cell.
- When **Show reason** is enabled, hovering over a blinking helper shows every
  reason it is blinking, including when it is the only candidate in its cell or
  the only possible location in a row, column, or 3-by-3 box.
- Provide separate **Show reason** and **Highlight reason** switches while
  solving. Both are enabled by default to preserve the existing helper behavior.
- **Show reason** controls whether hovering over a blinking helper displays its
  textual explanation.
- **Highlight reason** independently controls whether hovering over a green cell
  highlights the main-number cells causing its blinking helper digits to be
  unique.
- When **Highlight reason** is enabled, hovering over a green cell highlights
  the main-number cells causing its blinking helper digits to be unique. For a
  single-candidate cell, highlight peers that eliminate its other candidates;
  for a unique position in a row, column, or box, highlight same-digit blockers
  that prevent other empty cells in that unit from using the digit.
- When enabled, remove the cause highlights when the pointer leaves the green
  cell.
- When a cell has one or more blinking helper digits, color the entire cell
  background light green.
- Suppress the browser's default context menu anywhere in the Sudoku playfield.
- While the user holds the right mouse button on a cell with calculated
  helpers, temporarily show all of its candidates, including blinking
  candidates, regardless of the selected display mode. If the cell has no
  helpers, do not reveal anything. On release, restore the cell's exact prior
  contents without changing puzzle state or display settings.
- Continue calculating helpers after conflicts instead of stopping at a
  contradiction.

### 3.3 Free numbers

- Free numbers are user-controlled and independent of helpers.
- Free numbers must not change when main numbers or helpers change.
- Allow free numbers in any cell while solving, including cells with given or
  entered main numbers. Free-number edits must not change the main number or its
  given status.
- Show free numbers alongside a main number in Free numbers display, splitting
  the cell into top and lower areas. Keep givens read-only even when their free
  notes can be edited.
- Provide a control to clear free numbers in the selected cell.
- Provide a control to clear all free numbers on the board.
- Place a **Show helper for cell** button to the right of the selected-cell
  number controls. While pressed, temporarily reveal all helpers in the
  selected cell, including blinking candidates. Restore its prior contents on
  release, and disable the button when the selected cell has no helpers.

## 4. Application Modes

### 4.1 Data-entry mode

- Enter puzzle-given numbers into cells.
- Treat entered numbers as given numbers.
- Do not calculate helper numbers in this mode.
- Provide a control to switch from data-entry mode to solving mode.

### 4.2 Solving mode

- Allow the user to add and remove solving main numbers.
- Allow the user to enter and remove free numbers.
- Recalculate helpers after every main-number change.
- Keep given numbers read-only and visually distinct.
- Disable main-number editing controls when a given cell is selected.

## 5. Input

### 5.1 Mouse input

- The user can select a cell with the mouse.
- Show the selected cell's row and column, its number if occupied, and identify
  given numbers as givens.
- Provide a number pad containing digits 1 through 9.
- Provide **Main number** and **Free number** radio choices without a visible
  group heading. Apply the selected choice to both the number pad and
  unshifted keyboard digits.

When the main-number action is selected:

- Enter the chosen digit into the selected cell.
- Replace an existing main number with the chosen digit.

When the free-number action is selected:

- Remove a free number if it is already present.
- Add a free number if it is not already present.
- Allow the mouse number pad to edit free numbers in cells with or without a
  main number, including given cells.
- Make the changed note visible. Switch the display to Free numbers unless
  Hints & Free Numbers is selected; keep that display selected and show the note
  over the blinking-helper background.

### 5.2 Keyboard input

- Pressing the up, down, left, or right arrow key moves selection and keyboard
  focus to the adjacent cell. At a board edge, selection stays on the boundary
  cell and does not wrap to the opposite side.
- Pressing a digit 1 through 9 while a cell is selected follows the selected
  Main number or Free number choice.
- Pressing Shift plus a digit toggles that digit in the selected cell's free
  numbers, including when its main number is present or given.
- Make free-number notes visible after a Shift-plus-digit entry. Keep
  Hints & Free Numbers selected and display its hint background with entered notes.
- Pressing Space on a selected cell with exactly one blinking helper enters
  that digit as its main number.
- If multiple helpers blink in the selected cell, Space does not choose one and
  shows a message asking the user to choose manually.
- Show a **Solve one** button in the right column, above the Main number/Free
  number choices, only while at least one cell has a blinking helper. It fills
  the topmost, then leftmost blinking cell when that cell has exactly one
  blinking digit. If it has multiple blinking digits, show a message and do
  not enter a digit.
- Pressing Backspace or Delete removes the selected solving main number.
- Keyboard and mouse main-number entry must behave identically.
- Entering a digit replaces an existing main number rather than removing or
  rejecting it.

### 5.3 Candidate controls

- Provide a control to clear free numbers in the selected cell.
- Provide a control to clear all free numbers on the board.

## 6. Validation and Feedback

- Show a visible error message when an action cannot be completed.
- Detect duplicate main numbers in each row.
- Detect duplicate main numbers in each column.
- Detect duplicate main numbers in each 3-by-3 box.
- Blink every conflicting main number.
- Do not display a completion or success message when the board is full.
- Keep blinking as the initial visual treatment.
- Do not add an alternate non-blinking indicator unless a future requirement
  explicitly requests one.

## 6.1 Checkpoint possibility

- Allow the user to mark a checkpoint during any application phase, attached to
  the currently selected cell.
- Assign checkpoints sequential, unique numbers starting at 1 for the current
  puzzle attempt.
- Keep active checkpoint numbers consecutive. When a checkpoint is removed,
  decrease the counter so the next checkpoint reuses the next available number.
- Give each checkpoint cell a thick colored border. Use a distinct color for
  each of the first seven checkpoints, then reuse those colors in sequence.
- Allow the user to restore only the most recently marked checkpoint. Restore
  it by undoing or redoing solving main-number edits until its undo-history
  position is reached, then remove that checkpoint so the previous checkpoint
  becomes the most recent one.
- Checkpoint restore changes only solving main numbers tracked by undo/redo. It
  does not change puzzle-given numbers or free numbers.
- After restoring a checkpoint, return selection and keyboard focus to its
  marked cell.
- If a new solving main-number edit discards a redo branch, also discard
  checkpoints positioned in that abandoned branch.
- Checkpoints and their undo-history positions are session-only.
  
## 7. Undo and Redo

- Track each main-number edit made during solving, including adding, removing,
  or changing a number in a cell.
- Undo the most recent main-number edit:
  - Undoing an addition removes the added number.
  - Undoing a change restores the previous number.
  - Undoing a removal restores the removed number.
- Redo reapplies the most recently undone edit.
- Redo is available only after an edit has been undone.
- If a new main-number edit is made after one or more undos, discard the redo
  chain; the discarded edits can no longer be redone.
- Exclude given-number changes from undo and redo.
- Exclude free-number changes from undo and redo.
- Exclude helper-number changes from undo and redo.
- Keep undo and redo history only for the active browser session.
- Do not require undo and redo history to survive a browser restart.

## 8. Restarting and Clearing

### 8.1 Entering data-entry mode

- Provide a data-entry button during solving.
- Before clearing puzzle data, ask the user to confirm.
- Offer both of the following clear options:

### 8.2 Clear solve attempt

- Keep all given numbers.
- Clear all solving main numbers.
- Clear all helper numbers.
- Keep all free numbers unchanged.

### 8.3 Enter new puzzle

- Clear all given numbers.
- Clear all solving main numbers.
- Clear all helper numbers.
- Clear all free numbers.
- Enter data-entry mode.

## 9. Saving and History

### 9.1 Puzzle persistence

- Save every puzzle step.
- Preserve the current puzzle across browser restarts.
- Persist main numbers, given/solving status, mode, and free numbers.
- Restore helper numbers as calculated data; they do not need to be stored
  separately.
- Keep only one history entry for each distinct arrangement of given numbers
  and their values. Replaying a puzzle with identical givens must not create
  another entry; a different given arrangement is a distinct puzzle.
- When loading old persisted history, remove duplicate given arrangements and
  preserve the newest snapshot for each puzzle.
- Give each newly stored history entry a unique timestamp identifier.

### 9.2 History browsing

- Provide a history button.
- Show the saved puzzles in the history view, each with a small 9-by-9
  thumbnail of its saved givens beside the save time and given count.
- Show each history entry's save time and number of given cells.
- Reload the selected history entry when the user chooses it.
- Allow a loaded solve attempt to be cleared and replayed.
- When replay begins and the user switches to solving again, save it as a new
  history entry.

