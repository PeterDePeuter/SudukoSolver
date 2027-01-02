# Frontend Responsiveness Requirements

**Status:** First responsive implementation in place; real-device validation
pending  
**Scope:** Game UI, layout, and static-asset delivery. No puzzle or account-flow
behavior changes are in scope.

This document records the responsive behavior and validation plan for making
Sudoku Helper usable on phones, tablets, small windows, touch-only devices, and
devices with a hardware keyboard. It complements `requirements.md` and
`implementation_requirements.md`, which now describe the same layout modes.

## 1. Existing layout constraints

- Frozen retains the legacy 1240px minimum body width, fixed-width side columns,
  650px minimum board width, and horizontal scrolling below the combined
  columns.
- Responsive removes those minimum widths and reflows the workspace; viewport
  size alone does not switch a user out of Frozen.
- The game has keyboard controls and an on-screen number pad. Hover provides
  helper explanations; the **Show helper for cell** action provides a
  touch-accessible way to reveal candidates.
- Account pages have their own narrow-screen styling. The first Responsive
  implementation now also reflows the game board and controls.

The layout modes below distinguish Frozen's preserved desktop constraints from
Responsive's smaller-screen behavior.

## 2. Goals

- Keep all game actions usable without horizontal page scrolling on supported
  phone and tablet widths.
- Keep the Sudoku board square, centered, legible, and the primary focus.
- Reflow controls to fit the available space instead of shrinking text and
  controls until they are difficult to use.
- Make all actions available through touch or another pointer, with no
  dependency on hover, right-click, or a physical keyboard.
- Preserve and improve hardware-keyboard navigation and number entry.
- Support portrait and landscape layouts, browser zoom, and short viewports.
- Retain the current desktop workflow when there is enough room.

## 3. Responsive layout and controls

Use content-driven breakpoints and a mobile-first layout. The board and its
controls should be arranged according to available space, not a user-agent
check.

### Layout modes

- **Frozen** is the existing three-column layout, with its current board sizing
  and control placement. It remains unchanged when Responsive is off.
- **Responsive** is a separate layout selected by the **Responsive** checkbox
  in the top ribbon. Checked means Responsive; unchecked means Frozen.
- Show this layout choice only on recognized PC platforms. On other devices,
  hide the choice and always use Responsive.
- A new visitor starts in Responsive. Save an explicit layout choice in that
  browser so the selected mode is restored on the next visit.
- A gear button at the right end of the top ribbon opens or closes the
  workflow panel in either layout. Its icon/button colors invert while open.
  It starts open in Frozen and closed in Responsive.
- Hide the application title in Responsive mode and use the compact
  `Github` repository link. Label the tactics toggle **Tactics** normally and
  **Play** when it returns from tactics to the puzzle.
- Responsive CSS and control rearrangement must be scoped to Responsive mode;
  viewport width alone must not silently change a Frozen layout.
- Frozen retains its three-column layout and control placement. The
  workflow gear button and moving the reason switches into that panel are
  intentional additions in either mode.

### Wide screens

- Retain the existing three-column workflow / board / entry layout when all
  three columns fit comfortably.
- Keep the tactics view as a board-and-techniques layout at wide widths.
- Let the board use available space up to a sensible maximum; remove minimum
  widths that force the page wider than its viewport.

### Medium screens and tablets

- Use a two-column layout where it fits: board as the primary column and
  controls in a secondary column or below the board.
- Let the workflow controls collapse into clearly labeled sections when the
  secondary column is too narrow or tall.
- In tactics view, place the technique selector below or beside the board based
  on available width. Preserve the selected technique and current board state
  during reflow.

### Phones and narrow windows

- Use a single-column layout with compact page gutters.
- Keep the mode status and essential actions in a compact, wrapping header.
  Hide the application title and do not let secondary actions push the board
  off-screen horizontally.
- Place the board before secondary controls. Size it to the available width
  while preserving its 1:1 aspect ratio.
- Present number entry as a prominent, touch-friendly keypad near the board.
  Use a sticky bottom keypad on phones; ensure it never covers the board,
  status, dialogs, or an active text input.
- Collapse the workflow panel by default in Responsive mode; open it with the
  gear button at the right end of the top ribbon.
- Put puzzle history beside Undo/Redo in the Responsive workflow controls.
- Put mark/restore checkpoint actions on one row.
- Move number appearance into the left workflow column above checkpoints.
- Put the **Show reason** and **Highlight reason** switches in the workflow
  panel.
- Move the Display dropdown into the top ribbon and omit the persistent
  “Selected cell” panel in Responsive mode.
- Keep all other essential number-entry and cell-edit controls reachable.
- Ensure opening a section, dialog, or on-screen keyboard does not leave the
  primary action behind an overlay or below an inaccessible scroll boundary.

## 4. Board sizing and legibility

- Responsive mode must not impose a desktop minimum width. Frozen intentionally
  retains its legacy desktop minimum width.
- The board must fit within the available inline space, including page gutters
  and safe-area insets, and remain square.
- Use viewport height as an additional limit in short landscape layouts; do not
  make the board taller than the usable screen area merely because it fits the
  width.
- Keep all 81 cells interactive and independently selectable at touch sizes.
- Scale main numbers, candidates, borders, and focus/selection indicators with
  the board. Helper candidates and free numbers in empty cells should use the
  full cell area; free numbers alongside a main number must fit in the
  remaining cell area without clipping. Preserve readable candidate digits;
  do not solve narrow layouts by shrinking the entire interface without limit.
- Keep candidate digits in their normal cell grids; do not add a separate
  selected-cell detail panel or candidate magnifier in this iteration.
- Leave native browser pinch zoom and panning available so users can enlarge
  and inspect the board. Never disable browser zoom through the viewport meta
  tag.
- Support browser zoom and text enlargement without clipping the board or
  controls.

## 5. Input across devices

### Touch and pointer input

- Provide a visible number keypad and all essential edit actions for users
  without a physical keyboard.
- Make interactive controls at least 44 by 44 CSS pixels where practical, with
  adequate spacing to reduce accidental taps.
- Selecting a cell must remain a simple tap/click. Selecting a number and
  applying the selected entry mode must be possible without hover.
- Replace hover-only helper explanations and right-click-only candidate reveal
  with explicit, discoverable actions (for example, a selected-cell details
  control and a toggle to reveal candidates temporarily).
- Preserve mouse hover and right-click enhancements on devices that support
  them, but do not require them.
- Support pointer cancellation and touch scrolling without leaving a temporary
  reveal or pressed state stuck on.

### Hardware keyboard

- Preserve number entry, Shift-number free-note entry, deletion, and arrow-key
  cell navigation.
- Keep visible focus indication and predictable focus when the board is
  re-rendered or a dialog closes.
- Do not intercept keyboard input while focus is in a text field, select,
  dialog control, or other editable control.
- Provide keyboard-accessible equivalents for every touch-only action.
- If an on-screen keypad is visible while a hardware keyboard is attached, it
  must not obscure the board or disrupt keyboard focus.

### Input-mode adaptation

- Use capability signals such as coarse pointer and hover support only to tune
  target size or reveal optional affordances.
- Keep gameplay controls and functionality available across device types.
  The layout-mode checkbox is the exception: show it only on recognized PC
  platforms; other devices always use Responsive.

## 6. Accessibility and interaction

- Keep semantic buttons, labels, headings, and dialog relationships intact.
- Ensure all controls can be reached and operated by keyboard and touch.
- Do not use color alone to communicate selected, conflicting, checkpoint,
  cause, or technique-target states; retain a visible outline, icon, label, or
  other cue.
- Respect `prefers-reduced-motion`, including candidate and conflict blinking.
  Reduced motion must not remove the information conveyed by those animations.
- Preserve adequate contrast and clear focus indicators at every responsive
  size.
- Avoid layout shifts that move the selected cell or active control during
  updates.

## 7. Responsive behavior for secondary views

- Keep history and confirmation dialogs within the visible viewport, with
  internal scrolling when their content is taller than the screen.
- Show the introductory Help dialog automatically on a visitor's first page
  visit, then remember that it was shown in a first-party cookie for one year.
  Explain in the dialog that the **?** button beside the gear reopens it.
- Make the tactics selector usable in a single column on narrow screens; its
  text and controls must not depend on the current compact desktop grid.
- Allow the account login-history and admin tables to scroll within their own
  containers when needed, without causing page-wide horizontal overflow.
- Keep puzzle-string text areas and account forms within the viewport and
  usable with mobile keyboards.

## 8. Implementation and validation status

1. **Layout modes and responsive foundations:** implemented. Responsive is the
   default; the layout checkbox is PC-only, and explicit PC choices persist.
   Responsive sizing and reflow are scoped to that mode.
2. **Main-game control reflow:** implemented in the first pass, including the
   ribbon gear, workflow panel, display selector, keypad, and candidate sizing.
3. **Touch and tactics behavior:** implemented in the first pass; verify
   interactions and short viewports on real devices.
4. **Browser/device validation:** pending. Start with Firefox and Edge on the
   user's PC, Firefox on Android, and Chrome on iPad; add cases when observed
   behavior or regressions call for them.
5. **Product requirements:** synchronized in `requirements.md` and
   `implementation_requirements.md`.

## 9. Acceptance criteria

- Frozen retains its current desktop layout on recognized PC platforms and
  remains available at every PC viewport, including horizontal scrolling on
  narrow screens.
- Responsive has no page-wide horizontal overflow at 320, 360, 390, 768, 1024,
  and 1280 CSS pixels wide. Any intentionally scrollable table or panel scrolls
  inside its own container.
- The board is fully visible within the page width, remains square, and does
  not overlap controls at each tested width.
- At narrow widths, all core actions are reachable without a mouse or physical
  keyboard and without zooming the page.
- In landscape with a short viewport, the board and controls remain reachable;
  no sticky control covers content.
- Every cell can be selected and edited using touch, mouse, and keyboard.
- Hover/right-click-only behavior has a usable non-hover, non-right-click
  alternative.
- The Responsive preference survives a reload; a browser without a saved
  preference starts in Responsive.
- Hardware keyboard shortcuts work as before and do not steal input from form
  fields or dialogs.
- The introductory Help dialog appears only until its first-visit cookie is
  set, and the **?** button beside the gear can reopen it on demand.
- Dialogs, tactics, history, account pages, and admin tables remain usable at
  narrow widths and high zoom.
- Reduced-motion preferences stop nonessential blinking while preserving
  equivalent visual meaning.

## 10. Agreed first-pass decisions

- **Mode:** Responsive is the default. Recognized PC platforms can switch
  between Responsive and Frozen with the ribbon checkbox; other devices hide
  that choice and always use Responsive. Explicit PC choices are stored per
  browser.
- **Narrow layout:** use a sticky keypad; collapse the workflow panel by
  default behind the top-ribbon gear button; put history beside Undo/Redo; place
  number appearance above checkpoints; put Show reason and Highlight reason in
  the workflow panel; keep checkpoint actions on one line; move Display to the
  ribbon; omit the persistent Selected cell panel.
- **Candidate visibility:** keep candidates in their grid cells and rely on
  native pinch zoom/panning rather than adding a details panel in this
  iteration.
- **Initial hands-on matrix:** Firefox and Edge on the user's PC, Firefox on
  Android, and Chrome on iPad. Test case by case and expand the matrix when
  observed behavior justifies it. Chrome on iPad uses the platform's WebKit
  engine, so it is a useful real-device check but not a second independent iOS
  browser engine.
- **Responsive viewport sweep:** 320, 360, 390, 768, 1024, and 1280 CSS pixels;
  include short landscape layouts and browser zoom.
