"use strict";

// Cache the page elements that rendering and event handlers update.
const boardElement = document.querySelector("#board");
const accountLink = document.querySelector("#account-link");
const selectionLabel = document.querySelector("#selection-label");
const statusMessage = document.querySelector("#status-message");
const numberPad = document.querySelector("#number-pad");
const entryMode = document.querySelector("#entry-mode");
const entryModeToggle = document.querySelector("#entry-mode-toggle");
const entryMainLabel = document.querySelector("#entry-main-label");
const entryFreeLabel = document.querySelector("#entry-free-label");
const candidateDisplay = document.querySelector("#candidate-display");
const hintButton = document.querySelector("#hint-button");
const puzzleStringSection = document.querySelector("#puzzle-string-section");
const puzzleStringToggle = document.querySelector("#puzzle-string-toggle");
const puzzleStringDisplay = document.querySelector("#puzzle-string-display");
const puzzleStringOutput = document.querySelector("#puzzle-string-output");
const puzzleStringEntry = document.querySelector("#puzzle-string-entry");
const puzzleStringInput = document.querySelector("#puzzle-string-input");
const givenNumberFill = document.querySelector("#given-number-fill");
const givenNumberColor = document.querySelector("#given-number-color");
const enteredNumberColor = document.querySelector("#entered-number-color");
const helperOptions = document.querySelector("#helper-options");
const showReasonToggle = document.querySelector("#show-reason");
const highlightReasonToggle = document.querySelector("#highlight-reason");
const numberStyleOptions = document.querySelector(".number-style-options");
const startSolvingButton = document.querySelector("#start-solving");
const returnToEntryButton = document.querySelector("#return-to-entry");
const solveOneButton = document.querySelector("#solve-one");
const undoButton = document.querySelector("#undo");
const redoButton = document.querySelector("#redo");
const undoEntryButton = document.querySelector("#undo-entry");
const redoEntryButton = document.querySelector("#redo-entry");
const workflowHistoryButton = document.querySelector("#workflow-history-button");
const markCheckpointButton = document.querySelector("#mark-checkpoint");
const restoreCheckpointButton = document.querySelector("#restore-checkpoint");
const markCheckpointEntryButton = document.querySelector("#mark-checkpoint-entry");
const restoreCheckpointEntryButton = document.querySelector("#restore-checkpoint-entry");
const checkpointStatus = document.querySelector("#checkpoint-status");
const clearCellFreeButton = document.querySelector("#clear-cell-free");
const clearAllFreeButton = document.querySelector("#clear-all-free");
const removeMainButton = document.querySelector("#remove-main");
const clearDialog = document.querySelector("#clear-dialog");
const historyDialog = document.querySelector("#history-dialog");
const helpDialog = document.querySelector("#help-dialog");
const helpToggle = document.querySelector("#help-button");
const helpCloseButton = document.querySelector("#help-close");
const historyList = document.querySelector("#history-list");
const emptyHistory = document.querySelector("#empty-history");
const workspace = document.querySelector(".workspace");
const layoutToggle = document.querySelector("#layout-toggle");
const responsiveLayoutToggle = document.querySelector("#responsive-layout-toggle");
const workflowToggle = document.querySelector("#workflow-toggle");
const workflowControls = document.querySelector("#workflow-controls");
const responsiveDisplaySlot = document.querySelector("#responsive-display-slot");
const candidateDisplayRow = document.querySelector(".candidate-display-row");
const candidateDisplayHome = document.querySelector("#candidate-display-home");
const numberAppearanceReturnAnchor = document.querySelector("#number-appearance-home-anchor");
const workflowContent = document.querySelector("#workflow-content");
const selectedCellInfo = document.querySelector("#selected-cell-info");
const tacticsPanel = document.querySelector("#tactics-panel");
const techniqueGroups = document.querySelector("#technique-groups");
const allTechniquesToggle = document.querySelector("#all-techniques");
const techniqueStatus = document.querySelector("#technique-status");
const techniqueExplanation = document.querySelector("#technique-explanation");
const techniqueExplanationTitle = document.querySelector("#technique-explanation-title");
const techniqueExplanationText = document.querySelector("#technique-explanation-text");
const TECHNIQUE_GROUP_LABELS = {
  "very-simple": "Very Simple",
  simple: "Simple",
  advanced: "Advanced",
  "very-advanced": "Very Advanced",
};
const TECHNIQUE_DESCRIPTIONS = {
  "naked-single": "A cell with just one remaining candidate must contain that digit.",
  "hidden-single": "A digit that can fit in only one cell of a row, column, or box must go there.",
  "naked-pair": "Two cells in one unit share the same two candidates, removing them from other cells in that unit.",
  "hidden-pair": "Two digits appear only in the same two cells of a unit, so other candidates can be removed from those cells.",
  "naked-triple": "Three cells in one unit collectively contain only three candidates; remove those digits from other cells.",
  "hidden-triple": "Three digits are confined to three cells in a unit; remove other candidates from those cells.",
  "naked-quad": "Four cells in a unit collectively contain only four candidates; remove those digits from other cells.",
  "hidden-quad": "Four digits are confined to four cells in a unit; remove other candidates from those cells.",
  "locked-candidates-1": "Pointing: candidates in a box lie in one row or column, so remove that digit outside the box along that line.",
  "locked-candidates-2": "Claiming: candidates in a row or column lie in one box, so remove that digit from the rest of the box.",
  "x-wing": "Two rows (or columns) place a digit in the same two cover lines, allowing eliminations elsewhere.",
  "xy-wing": "A bivalue pivot sees two bivalue pincers; their shared candidate can be removed from cells seeing both pincers.",
  "xyz-wing": "A trivalue pivot and two bivalue pincers force their shared candidate out of cells seeing all three.",
  "w-wing": "Two matching bivalue cells linked by a strong candidate link force an elimination from their shared peers.",
  "sue-de-coq": "A locked box-line intersection forms complementary candidate groups that constrain the remaining cells.",
  skyscraper: "Two strong links in parallel rows or columns create endpoints that eliminate a candidate from shared peers.",
  "two-string-kite": "A row strong link and a column strong link connected through a box create an endpoint elimination.",
  "turbot-fish": "Two strong links connected by a weak link form a short alternating chain.",
  "unique-rectangle": "A deadly four-cell pattern is avoided by removing a candidate that would allow two solutions.",
  "avoidable-rectangle": "A uniqueness pattern involving solved digits prevents a rectangle with multiple solutions.",
  "x-cycle": "An alternating chain of strong and weak links for one digit produces a placement or elimination.",
  "xy-cycle": "A loop of bivalue cells passes candidates around the loop to force placements or eliminations.",
  swordfish: "Three rows (or columns) constrain a digit to the same three cover lines.",
  jellyfish: "Four rows (or columns) constrain a digit to the same four cover lines.",
  squirmbag: "Five rows (or columns) constrain a digit to the same five cover lines.",
  fin: "A finned fish pattern still eliminates candidates in cover lines that see the fin.",
  "empty-rectangle": "A box candidate pattern and strong links in its row and column create an endpoint elimination.",
  bug: "In a Bivalue Universal Grave, one extra candidate identifies the value in the single trivalue cell.",
  "triple-chute": "Three boxes in a band or stack constrain a digit's placements across intersecting lines.",
  "als-xz": "Two almost-locked sets share a restricted candidate, allowing a second shared candidate elimination.",
  "als-xy-wing": "Three almost-locked sets connected by restricted candidates force an elimination.",
  "death-blossom": "A stem links to almost-locked sets whose shared candidates force an elimination.",
  aic: "An alternating inference chain combines strong and weak candidate links to prove a move.",
  "forcing-chains": "Follow each candidate assumption through its consequences; a common result or contradiction proves a move.",
  nishio: "Assume a candidate and follow consequences; if it creates a contradiction, eliminate it.",
  template: "A digit's valid whole-grid placement patterns identify candidates that cannot occur in any valid pattern.",
  backtracking: "Try candidate choices recursively, undoing choices that lead to a contradiction.",
  "brute-force": "Systematically test candidate assignments until a valid completion is found.",
};
const DETAILED_TECHNIQUE_DESCRIPTIONS = {
  "naked-single": "Only one digit remains possible in this cell. The other digits are blocked by existing numbers in its row, column, or 3-by-3 box.",
  "hidden-single": "This digit may still fit in other units, but within the named row, column, or box it has just one possible cell.",
  "naked-pair": "Both cells must contain the same two digits, in either order. That uses both digits, so no other cell in their shared unit can contain either one.",
  "hidden-pair": "These two digits can go only in these two cells. The cells therefore contain the pair, even if they currently show other candidates too.",
  "locked-candidates-1": "All positions for this digit inside one box line up in a single row or column. The digit must use one of those positions, so it is ruled out from the rest of that line.",
  "locked-candidates-2": "All positions for this digit in a row or column lie inside one box. The digit must use one of those positions, so it is ruled out from the rest of that box.",
  "x-wing": "Two rows each restrict this digit to the same two columns. One of the two rows must use each column, so the digit can be removed from those columns in all other rows. The pattern also works with rows and columns reversed.",
  "xy-wing": "The pivot has candidates X and Y. One pincer has X and Z; the other has Y and Z. If the pivot is X, the Y/Z pincer must be Z; if it is Y, the X/Z pincer must be Z. Either way, Z is in one pincer, so cells seeing both pincers cannot be Z.",
  "xyz-wing": "The pivot has X, Y, and Z; its two pincers have X/Z and Y/Z. If the pivot is X or Y, the matching pincer must be Z; if it is Z, the pivot itself is Z. A cell seeing all three cannot contain Z.",
  "w-wing": "The two matching bivalue cells contain the same pair. A strong link means exactly one of two linked cells must contain one candidate; this connects the pair and rules out the other candidate from cells that see both.",
  "unique-rectangle": "The four corners form two rows, two columns, and exactly two boxes. If all corners could be the same two candidates, those candidates could swap and produce two solutions. The displayed elimination prevents that pattern.",
  "avoidable-rectangle": "Three already-entered (non-given) numbers form three corners of the swap pattern. The candidate that would complete the pattern would create an alternative solution, so it is removed.",
  "als-xz": "An almost-locked set (ALS) is a group of N cells with N+1 candidate digits. The restricted link between the two sets means one set must use the linking digit; that forces the other shared digit into a set and removes it from cells seeing both sets.",
  aic: "Each link says either 'one of these candidates must be true' (strong) or 'these two cannot both be true' (weak). Following alternating links reaches a contradiction for the displayed assumption, proving the move.",
  "forcing-chains": "Try each candidate in the starting cell as a temporary assumption, then follow what Sudoku rules force. The same result follows from both choices, so that result is certain.",
};
const FISH_TERMS =
  "Fish vocabulary: a unit is a row, column, or 3-by-3 box. A base unit is one of the rows (or columns) where we count possible positions for the digit. The cover units are the crossing columns (or rows) those positions fall in. A cover line is just one of these cover units. Since every base unit needs the digit, the cover lines must contain it within the bases, so it can be removed elsewhere on those lines.";

const NUMBER_APPEARANCE_COOKIE = "sudoku_number_appearance";
const NUMBER_APPEARANCE_COOKIE_MAX_AGE = 60 * 60 * 24 * 365;
const HELP_SHOWN_COOKIE = "sudoku_help_shown";
const HELP_SHOWN_COOKIE_MAX_AGE = 60 * 60 * 24 * 365;
const ENABLED_TECHNIQUES_STORAGE_KEY = "sudoku_enabled_techniques";
const LAYOUT_MODE_STORAGE_KEY = "sudoku_layout_mode";

// Keep transient browser state separate from the authoritative backend state.
let state = null;
let selectedIndex = null;
let mutationQueue = Promise.resolve();
let hoveredHelperCauseIndices = null;
let temporaryHelperReveal = null;
let hintActive = false;
let hintedCellIndex = null;
let enabledTechniqueIds = null;
let focusedTechniqueId = null;
let activeTechnique = null;
let tacticsLayoutActive = false;
let responsiveLayoutActive = false;
let puzzleStringVisible = false;

// Convert a zero-based cell index to the row/column label shown in the UI.
function cellName(index) {
  return `Row ${Math.floor(index / 9) + 1}, column ${(index % 9) + 1}`;
}

function explanationForTechnique(technique) {
  const description =
    DETAILED_TECHNIQUE_DESCRIPTIONS[technique.id] ||
    TECHNIQUE_DESCRIPTIONS[technique.id] ||
    technique.name;
  const parts = [description];
  if (
    ["x-wing", "swordfish", "jellyfish", "squirmbag", "fin", "triple-chute"].includes(
      technique.id,
    )
  ) {
    parts.push(FISH_TERMS);
  }
  const finding = technique.finding;
  if (!finding) return parts.join("\n\n");

  parts.push(`In this puzzle: ${finding.explanation}`);
  const moves = techniqueMovesForCell(finding, selectedIndex);
  if (moves.length) {
    const moveText = moves
      .map((move) =>
        move.action === "place"
          ? `place ${move.number}`
          : `eliminate candidate ${move.number}`,
      )
      .join(" and ");
    parts.push(`${cellName(selectedIndex)}: ${moveText}.`);
    const linkedIndices = [
      ...new Set(moves.flatMap((move) => move.linked_cells || [])),
    ].sort((first, second) => first - second);
    if (linkedIndices.length) {
      const links = linkedIndices.map((index) => {
        const linkedCell = state.cells[index];
        if (linkedCell.main === null) return cellName(index);
        const kind = linkedCell.given ? "given" : "entered";
        return `${cellName(index)} (contains ${kind} ${linkedCell.main})`;
      });
      parts.push(`The linked cells for this move are: ${links.join("; ")}.`);
    } else {
      parts.push("This deduction does not rely on any other currently filled cells.");
    }
  } else if (finding.targets?.length) {
    parts.push(
      "The purple cells are where this technique can act. Select one to see the specific candidate and only the cells linked to that move.",
    );
  }
  return parts.join("\n\n");
}

// Display an action or network error in the shared status area.
function setStatus(message = "") {
  statusMessage.textContent = message;
}

// Apply the selected given-number fill and main-number colors to the board.
function updateNumberStyles() {
  boardElement.style.setProperty(
    "--given-number-color",
    givenNumberColor.value,
  );
  boardElement.style.setProperty(
    "--given-number-fill",
    givenNumberFill.checked ? givenNumberColor.value : "transparent",
  );
  boardElement.style.setProperty(
    "--entered-number-color",
    enteredNumberColor.value,
  );
}

// Persist the fill switch and both selected number colors in a browser cookie.
function saveNumberAppearance() {
  const appearance = {
    fill: givenNumberFill.checked,
    givenColor: givenNumberColor.value,
    enteredColor: enteredNumberColor.value,
  };
  document.cookie = `${NUMBER_APPEARANCE_COOKIE}=${encodeURIComponent(
    JSON.stringify(appearance),
  )}; Max-Age=${NUMBER_APPEARANCE_COOKIE_MAX_AGE}; Path=/; SameSite=Lax`;
}

// Restore valid appearance settings from the cookie, retaining defaults if absent.
function loadNumberAppearance() {
  const storedCookie = document.cookie
    .split(";")
    .map((part) => part.trim())
    .find((part) => part.startsWith(`${NUMBER_APPEARANCE_COOKIE}=`));
  if (!storedCookie) return;

  try {
    const appearance = JSON.parse(
      decodeURIComponent(storedCookie.slice(NUMBER_APPEARANCE_COOKIE.length + 1)),
    );
    if (
      typeof appearance?.fill !== "boolean" ||
      !/^#[\da-f]{6}$/i.test(appearance.givenColor) ||
      !/^#[\da-f]{6}$/i.test(appearance.enteredColor)
    ) {
      throw new Error("Invalid saved number appearance.");
    }
    givenNumberFill.checked = appearance.fill;
    givenNumberColor.value = appearance.givenColor;
    enteredNumberColor.value = appearance.enteredColor;
  } catch {
    document.cookie = `${NUMBER_APPEARANCE_COOKIE}=; Max-Age=0; Path=/; SameSite=Lax`;
    setStatus("Saved number appearance settings were invalid and have been reset.");
  }
}

// Apply appearance changes immediately and save them for the next visit.
function handleNumberAppearanceChange() {
  updateNumberStyles();
  saveNumberAppearance();
}

// Read the selected mouse number-pad action, defaulting to main-number entry.
function selectedEntryAction() {
  return entryModeToggle.checked ? "free" : "main";
}

// Keep helper-sized cells aligned across the helper and hint-only displays.
function usesHelperLayout() {
  return ["helpers", "hints_only", "hints_helpers"].includes(
    candidateDisplay.value,
  );
}

// Identify display modes that reset the reason controls when selected.
function usesHintsDisplay() {
  return ["hints_only", "hints_helpers"].includes(candidateDisplay.value);
}

// Make new free numbers visible without leaving Hints & Free Numbers mode.
function showFreeCandidates() {
  if (candidateDisplay.value === "hints_helpers") return;
  if (candidateDisplay.value !== "free") {
    candidateDisplay.value = "free";
    render();
  }
}

function getEnabledTechniques() {
  if (!state?.techniques) return [];
  return state.techniques.filter(
    (technique) => enabledTechniqueIds?.has(technique.id),
  );
}

function getActiveTechnique() {
  const enabled = getEnabledTechniques();
  if (focusedTechniqueId !== null) {
    return enabled.find((technique) => technique.id === focusedTechniqueId) ?? null;
  }
  return enabled.find((technique) => technique.available) ?? null;
}

function shouldIncludeTechniqueFindings() {
  return tacticsLayoutActive && enabledTechniqueIds?.size > 0;
}

// Keep standalone paths intact and route CGI requests through one script URL.
function appUrl(path, query = {}) {
  const extra =
    query instanceof URLSearchParams ? query : new URLSearchParams(query);
  const cgiEndpoint = window.SUDOKU_CGI_ENDPOINT;
  if (!cgiEndpoint) {
    const suffix = extra.toString();
    return suffix ? `${path}?${suffix}` : path;
  }
  const params = new URLSearchParams({ route: path });
  extra.forEach((value, key) => params.append(key, value));
  return `${cgiEndpoint}?${params.toString()}`;
}

function syncAccountStatus(account) {
  if (!accountLink || !account) return;
  accountLink.textContent = account.principal === "anonymous" ? "Log In" : account.username;
  accountLink.href = appUrl("/account");
}

syncAccountStatus(window.SUDOKU_ACCOUNT);

function techniqueMovesForCell(finding, index) {
  return finding?.candidates.filter((candidate) => candidate.index === index) || [];
}

// Send an action in order with earlier mutations, then render the returned state.
function request(action, extra = {}) {
  const perform = async () => {
    setStatus("");
    const enteredMainNumber =
      action === "set_main" &&
      extra.number !== null &&
      extra.number !== undefined;
    const enteredFreeNumber =
      action === "toggle_free" &&
      Number.isInteger(extra.index) &&
      Number.isInteger(extra.number) &&
      !state?.cells[extra.index]?.free.includes(extra.number);
    try {
      const response = await fetch(appUrl("/api/action"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          action,
          ...extra,
          include_techniques: shouldIncludeTechniqueFindings(),
        }),
      });
      const result = await response.json();
      if (!response.ok) {
        if (result.session_expired) syncAccountStatus({ username: "anonymous" });
        throw new Error(result.error || "The action failed.");
      }
      state = result.state;
      if (enteredMainNumber || enteredFreeNumber) hintActive = false;
      syncAccountStatus(result.account);
      if (Number.isInteger(result.restored_checkpoint_index)) {
        selectedIndex = result.restored_checkpoint_index;
      }
      if (
        puzzleStringVisible &&
        state.mode === "data_entry" &&
        ["set_main", "import_puzzle_string", "new_puzzle", "clear_attempt"].includes(
          action,
        )
      ) {
        refreshPuzzleStringOutput();
      }
      render();
      return true;
    } catch (error) {
      setStatus(error.message);
      return false;
    }
  };
  mutationQueue = mutationQueue.then(perform, perform);
  return mutationQueue;
}

function refreshState() {
  const perform = async () => {
    try {
      const includeTechniques = shouldIncludeTechniqueFindings();
      const response = await fetch(
        appUrl("/api/state", {
          include_techniques: includeTechniques ? "1" : "0",
        }),
        { cache: "no-store" },
      );
      const result = await response.json();
      if (!response.ok) {
        if (result.session_expired) syncAccountStatus({ username: "anonymous" });
        throw new Error(result.error || "Could not refresh puzzle.");
      }
      state = result;
      syncAccountStatus(result.account);
      render();
    } catch (error) {
      setStatus(error.message);
    }
  };
  mutationQueue = mutationQueue.then(perform, perform);
  return mutationQueue;
}

function loadEnabledTechniques(techniques) {
  try {
    const stored = localStorage.getItem(ENABLED_TECHNIQUES_STORAGE_KEY);
    if (stored === null) return new Set(techniques.map((technique) => technique.id));
    const parsed = JSON.parse(stored);
    if (
      !Array.isArray(parsed) ||
      parsed.some((id) => typeof id !== "string")
    ) {
      throw new Error("Saved solving technique settings are invalid.");
    }
    const availableIds = new Set(techniques.map((technique) => technique.id));
    return new Set(parsed.filter((id) => availableIds.has(id)));
  } catch (error) {
    setStatus(`Could not load solving technique settings: ${error.message}`);
    return new Set(techniques.map((technique) => technique.id));
  }
}

function saveEnabledTechniques() {
  try {
    localStorage.setItem(
      ENABLED_TECHNIQUES_STORAGE_KEY,
      JSON.stringify([...enabledTechniqueIds]),
    );
  } catch (error) {
    setStatus(`Could not save solving technique settings: ${error.message}`);
  }
}

function loadResponsiveLayoutPreference() {
  try {
    return localStorage.getItem(LAYOUT_MODE_STORAGE_KEY) !== "frozen";
  } catch (error) {
    setStatus(`Could not load layout preference: ${error.message}`);
    return true;
  }
}

function isPcDevice() {
  const platform =
    navigator.userAgentData?.platform || navigator.platform || "";
  const userAgent = navigator.userAgent || "";
  const mobileUserAgent =
    navigator.userAgentData?.mobile === true ||
    /Android|iPhone|iPad|iPod/i.test(userAgent);
  const desktopPlatform =
    /^(Windows|Win|macOS|Mac|Linux|X11|Chrome OS|CrOS)/i.test(platform);
  const iPadDesktopMode =
    /^Mac/i.test(platform) && (navigator.maxTouchPoints || 0) > 1;

  return desktopPlatform && !mobileUserAgent && !iPadDesktopMode;
}

function setWorkflowPanelOpen(open) {
  workflowControls.hidden = !open;
  workflowToggle.setAttribute("aria-expanded", String(open));
  document.body.classList.toggle("workflow-panel-closed", !open);
}

function applyResponsiveLayout(enabled, persist = false) {
  responsiveLayoutActive = enabled;
  responsiveLayoutToggle.checked = enabled;
  document.body.classList.toggle("responsive-layout", enabled);
  setWorkflowPanelOpen(!enabled);
  selectedCellInfo.hidden = enabled;
  workflowHistoryButton.hidden = !enabled;
  document.querySelector("#history-button").hidden = enabled;
  responsiveDisplaySlot.hidden = !enabled;

  if (enabled) {
    responsiveDisplaySlot.append(candidateDisplayRow);
    workflowContent.insertBefore(numberStyleOptions, helperOptions);
  } else {
    candidateDisplayHome.before(candidateDisplayRow);
    numberAppearanceReturnAnchor.before(numberStyleOptions);
  }

  if (persist) {
    try {
      localStorage.setItem(
        LAYOUT_MODE_STORAGE_KEY,
        enabled ? "responsive" : "frozen",
      );
    } catch (error) {
      setStatus(`Could not save layout preference: ${error.message}`);
    }
  }
}

function syncResponsiveTextInputFocus() {
  const focused = document.activeElement;
  const textInput =
    focused instanceof HTMLTextAreaElement ||
    (focused instanceof HTMLInputElement &&
      ["text", "email", "search", "url", "tel", "number", "password"].includes(
        focused.type,
      ));
  document.body.classList.toggle(
    "native-input-active",
    responsiveLayoutActive && textInput,
  );
}

function refreshPuzzleStringOutput() {
  puzzleStringOutput.value = state.cells
    .map((cell) => cell.main ?? 0)
    .join("");
}

function syncPuzzleStringControls(emptyDataEntryBoard) {
  const inDataEntry = state.mode === "data_entry";
  puzzleStringSection.hidden = !inDataEntry;
  if (!inDataEntry) {
    puzzleStringVisible = false;
    puzzleStringOutput.value = "";
  }
  puzzleStringDisplay.hidden = !puzzleStringVisible;
  puzzleStringToggle.textContent = puzzleStringVisible
    ? "Hide Sudoku string"
    : "Show Sudoku string";
  puzzleStringToggle.setAttribute("aria-expanded", String(puzzleStringVisible));
  puzzleStringEntry.hidden = !emptyDataEntryBoard;
}

// Build one 3-by-3 candidate grid and attach explanations to blinking digits.
function makeMiniGrid(
  numbers,
  className,
  blinkingNumbers = [],
  blinkingReasons = {},
  showBlinkReasons = true,
) {
  const grid = document.createElement("span");
  grid.className = `mini-grid ${className}`;
  grid.setAttribute("aria-hidden", "true");
  for (let number = 1; number <= 9; number += 1) {
    const item = document.createElement("span");
    item.className = "mini-number";
    item.textContent = numbers.includes(number) ? String(number) : "";
    if (blinkingNumbers.includes(number)) {
      item.classList.add("blink-candidate");
      if (showBlinkReasons) {
        item.title = [
          "Why this helper is blinking:",
          ...(blinkingReasons[number] || []),
        ].join("\n");
      }
    }
    grid.append(item);
  }
  return grid;
}

// Highlight the board cells whose main numbers explain a blinking helper.
function highlightHelperCauses(indices) {
  boardElement.querySelectorAll(".helper-cause").forEach((cell) => {
    cell.classList.remove("helper-cause");
  });
  indices.forEach((index) => {
    const causeCell = boardElement.children[index];
    if (causeCell) causeCell.classList.add("helper-cause");
  });
}

// Restore the exact cell content saved before a temporary helper reveal.
function restoreTemporaryHelperReveal() {
  if (!temporaryHelperReveal) return;
  const { cellElement, originalChildren } = temporaryHelperReveal;
  if (cellElement.isConnected) cellElement.replaceChildren(...originalChildren);
  temporaryHelperReveal = null;
}

// Temporarily show all calculated helpers in the requested board cell.
function revealHelperCandidates(cellElement, cell) {
  if (!cell.helpers.length) return;
  restoreTemporaryHelperReveal();
  temporaryHelperReveal = {
    cellElement,
    originalChildren: [...cellElement.childNodes],
  };
  cellElement.replaceChildren(
    makeMiniGrid(
      cell.helpers,
      "helpers",
      cell.blinking_helpers,
      cell.blinking_helper_reasons,
      showReasonToggle.checked,
    ),
  );
}

function findHintTargetIndex() {
  if (!state || state.mode !== "solving") return null;
  const isGreenCell = (cell) =>
    cell.main === null && cell.blinking_helpers.length > 0;
  if (selectedIndex !== null && isGreenCell(state.cells[selectedIndex])) {
    return selectedIndex;
  }
  const firstGreenCell = state.cells.findIndex(isGreenCell);
  return firstGreenCell === -1 ? null : firstGreenCell;
}

// Recreate the board from backend state, including selection and annotations.
function renderBoard() {
  restoreTemporaryHelperReveal();
  hoveredHelperCauseIndices = null;
  highlightHelperCauses([]);
  boardElement.replaceChildren();
  const checkpointByCell = new Map();
  const finding = tacticsLayoutActive ? activeTechnique?.finding : null;
  const targetCells = new Set(finding?.targets || []);
  const selectedIsTarget = targetCells.has(selectedIndex);
  const linkedCells = new Set(
    selectedIsTarget
      ? techniqueMovesForCell(finding, selectedIndex).flatMap(
          (move) => move.linked_cells || [],
        )
      : [],
  );
  state.checkpoints.forEach((checkpoint) => {
    checkpointByCell.set(checkpoint.index, checkpoint);
  });
  state.cells.forEach((cell, index) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "cell";
    button.setAttribute("role", "gridcell");
    button.tabIndex = selectedIndex === index || (selectedIndex === null && index === 0) ? 0 : -1;
    button.setAttribute("aria-selected", String(selectedIndex === index));
    button.setAttribute("aria-label", `${cellName(index)}${cell.main ? `, ${cell.main}` : ", empty"}${cell.conflict ? ", conflicting number" : ""}`);
    if (selectedIndex === index) button.classList.add("selected");
    if (cell.conflict) button.classList.add("conflict");
    if (
      targetCells.has(index) &&
      (!selectedIsTarget || selectedIndex === index)
    ) {
      button.classList.add("technique-target");
    }
    if (linkedCells.has(index)) button.classList.add("technique-linked");
    const checkpoint = checkpointByCell.get(index);
    if (checkpoint) {
      button.classList.add(`checkpoint-color-${checkpoint.color}`);
      button.title = `Checkpoint ${checkpoint.number}`;
    }
    if (
      state.mode === "solving" &&
      usesHelperLayout() &&
      cell.main === null &&
      cell.blinking_helpers.length > 0
    ) {
      button.classList.add("has-blinking-helper");
      const causeIndices = new Set();
      cell.blinking_helpers.forEach((number) => {
        (cell.blinking_helper_causes[number] || []).forEach((causeIndex) => {
          causeIndices.add(causeIndex);
        });
      });
      button.addEventListener("mouseenter", () => {
        hoveredHelperCauseIndices = [...causeIndices];
        if (highlightReasonToggle.checked) highlightHelperCauses(hoveredHelperCauseIndices);
      });
      button.addEventListener("mouseleave", () => {
        hoveredHelperCauseIndices = null;
        highlightHelperCauses([]);
      });
    }
    button.addEventListener("click", () => {
      selectedIndex = index;
      render();
    });

    if (cell.main === null && state.mode === "solving") {
      if (
        candidateDisplay.value === "helpers" ||
        (hintActive &&
          candidateDisplay.value === "hints_only" &&
          index === hintedCellIndex)
      ) {
        button.append(
          makeMiniGrid(
            cell.helpers,
            "helpers",
            cell.blinking_helpers,
            cell.blinking_helper_reasons,
            showReasonToggle.checked,
          ),
        );
      } else if (
        ["free", "hints_helpers"].includes(candidateDisplay.value)
      ) {
        button.append(makeMiniGrid(cell.free, "free-numbers"));
      } else if (usesHelperLayout()) {
        button.append(makeMiniGrid([], "helpers"));
      }
    } else if (cell.main !== null) {
      const main = document.createElement("span");
      const showFreeNumbers =
        state.mode === "solving" &&
        ["free", "hints_helpers"].includes(candidateDisplay.value) &&
        cell.free.length > 0;
      // Hidden and helper-layout modes give solving numbers the same full-cell size as givens.
      const helperModeClass =
        !cell.given &&
        state.mode === "solving" &&
        (usesHelperLayout() || candidateDisplay.value === "hidden") &&
        !showFreeNumbers
          ? " helper-mode"
          : "";
      const splitCellClass = showFreeNumbers ? " split-cell" : "";
      main.className = `main-number ${cell.given ? "given" : "user-number"}${helperModeClass}${splitCellClass}`;
      main.textContent = String(cell.main);
      button.append(main);
      if (showFreeNumbers) {
        button.append(makeMiniGrid(cell.free, "free-numbers split-free-numbers"));
      }
    }
    boardElement.append(button);
  });
  if (selectedIndex !== null) {
    boardElement.children[selectedIndex].focus({ preventScroll: true });
  }
}

// Enable keypad entry on selected givens only when editing free numbers.
function syncNumberPadAvailability() {
  if (!state) return;
  const selectedCell =
    selectedIndex === null ? null : state.cells[selectedIndex];
  const enteringFreeNumbers =
    state.mode === "solving" && selectedEntryAction() === "free";
  numberPad.querySelectorAll("button").forEach((button) => {
    button.disabled =
      !selectedCell ||
      (state.mode === "solving" && selectedCell.given && !enteringFreeNumbers);
  });
}

// Render the compact technique selector and mark every currently useful rule.
function renderTechniquePanel() {
  const techniques = state.techniques || [];
  if (enabledTechniqueIds === null) {
    enabledTechniqueIds = loadEnabledTechniques(techniques);
  }
  techniqueGroups.replaceChildren();
  Object.entries(TECHNIQUE_GROUP_LABELS).forEach(([groupId, label]) => {
    const members = techniques.filter((technique) => technique.group === groupId);
    if (!members.length) return;
    const section = document.createElement("section");
    section.className = "technique-group";
    const heading = document.createElement("h3");
    heading.textContent = label;
    const options = document.createElement("div");
    options.className = "technique-options";
    members.forEach((technique) => {
      const row = document.createElement("div");
      row.className = `technique-option ${technique.available ? "available" : "unavailable"}`;
      const checkbox = document.createElement("input");
      checkbox.type = "checkbox";
      checkbox.id = `technique-${technique.id}`;
      checkbox.checked = enabledTechniqueIds.has(technique.id);
      checkbox.disabled = state.mode !== "solving";
      checkbox.setAttribute("aria-label", `Enable ${technique.name}`);
      const focus = document.createElement("button");
      focus.type = "button";
      focus.className = "technique-focus";
      focus.textContent = technique.name;
      focus.setAttribute("aria-pressed", String(focusedTechniqueId === technique.id));
      focus.title = TECHNIQUE_DESCRIPTIONS[technique.id] || technique.name;
      const solves = document.createElement("span");
      solves.className = "technique-solves";
      solves.textContent = technique.available ? "NOW" : "";
      solves.setAttribute("aria-label", technique.available ? "Can solve now" : "");
      row.append(checkbox, focus, solves);
      checkbox.addEventListener("change", () => {
        if (checkbox.checked) {
          enabledTechniqueIds.add(technique.id);
          focusedTechniqueId = technique.id;
        } else {
          enabledTechniqueIds.delete(technique.id);
          if (focusedTechniqueId === technique.id) focusedTechniqueId = null;
        }
        saveEnabledTechniques();
        render();
        if (tacticsLayoutActive) refreshState();
      });
      focus.addEventListener("click", () => {
        focusedTechniqueId = technique.id;
        render();
      });
      options.append(row);
    });
    section.append(heading, options);
    techniqueGroups.append(section);
  });
  const enabledCount = enabledTechniqueIds.size;
  allTechniquesToggle.checked = enabledCount === techniques.length;
  allTechniquesToggle.indeterminate = enabledCount > 0 && enabledCount < techniques.length;
  if (focusedTechniqueId === null) {
    focusedTechniqueId =
      techniques.find(
        (technique) =>
          technique.available && enabledTechniqueIds.has(technique.id),
      )?.id ?? null;
  }
  activeTechnique = getActiveTechnique();
  const focused = techniques.find(
    (technique) => technique.id === focusedTechniqueId,
  );
  if (focused) {
    techniqueExplanation.hidden = false;
    techniqueExplanationTitle.textContent = focused.name;
    techniqueExplanationText.textContent = explanationForTechnique(focused);
  } else {
    techniqueExplanation.hidden = true;
  }
  if (state.mode !== "solving") {
    techniqueStatus.textContent = "Start solving to see which techniques apply.";
  } else if (activeTechnique?.finding) {
    techniqueStatus.textContent =
      `Board preview: ${activeTechnique.name}. Green NOW markers show other techniques that can also make progress.`;
  } else if (focused && !enabledTechniqueIds.has(focused.id)) {
    techniqueStatus.textContent = `${focused.name} is switched off. Enable it to preview its candidates.`;
  } else {
    techniqueStatus.textContent = "No enabled technique currently has a placement or candidate elimination.";
  }
}

// Synchronize controls and labels with the latest puzzle state and selection.
function render() {
  if (!state) return;
  const solving = state.mode === "solving";
  if (tacticsLayoutActive) renderTechniquePanel();
  const emptyDataEntryBoard =
    !solving && state.cells.every((cell) => cell.main === null);
  syncPuzzleStringControls(emptyDataEntryBoard);
  tacticsPanel.hidden = !tacticsLayoutActive;
  techniqueExplanation.hidden = !tacticsLayoutActive || !focusedTechniqueId;
  workspace.classList.toggle("tactics-layout", tacticsLayoutActive);
  layoutToggle.setAttribute("aria-pressed", String(tacticsLayoutActive));
  layoutToggle.textContent = tacticsLayoutActive ? "Play" : "Tactics";
  const hintsAndFreeNumbers = candidateDisplay.value === "hints_helpers";
  if (hintsAndFreeNumbers) {
    showReasonToggle.checked = false;
    highlightReasonToggle.checked = false;
  }
  showReasonToggle.disabled = hintsAndFreeNumbers;
  highlightReasonToggle.disabled = hintsAndFreeNumbers;
  helperOptions.hidden = !solving;
  startSolvingButton.hidden = solving;
  returnToEntryButton.hidden = !solving;
  solveOneButton.hidden =
    !solving ||
    !state.cells.some((cell) => cell.blinking_helpers.length > 0);
  const hintsOnly = solving && candidateDisplay.value === "hints_only";
  hintButton.hidden = !hintsOnly;
  hintedCellIndex = hintsOnly ? findHintTargetIndex() : null;
  if (!hintsOnly || hintedCellIndex === null) hintActive = false;
  hintButton.disabled = hintedCellIndex === null;
  hintButton.setAttribute("aria-pressed", String(hintActive));
  entryMode.hidden = !solving;
  undoButton.disabled = !state.can_undo;
  redoButton.disabled = !state.can_redo;
  undoEntryButton.disabled = !state.can_undo;
  redoEntryButton.disabled = !state.can_redo;
  const freeEntrySelected = selectedEntryAction() === "free";
  entryMainLabel.classList.toggle("active", !freeEntrySelected);
  entryFreeLabel.classList.toggle("active", freeEntrySelected);
  const latestCheckpoint = state.checkpoints[state.checkpoints.length - 1];
  markCheckpointButton.disabled = selectedIndex === null;
  restoreCheckpointButton.disabled = !latestCheckpoint;
  markCheckpointEntryButton.disabled = selectedIndex === null;
  restoreCheckpointEntryButton.disabled = !latestCheckpoint;
  restoreCheckpointButton.textContent = latestCheckpoint
    ? `Restore checkpoint ${latestCheckpoint.number}`
    : "Restore latest checkpoint";
  checkpointStatus.textContent = latestCheckpoint
    ? `Latest: checkpoint ${latestCheckpoint.number} at ${cellName(latestCheckpoint.index)}. ${
        state.checkpoints.length > 1
          ? `${state.checkpoints.length - 1} earlier checkpoint(s) remain.`
          : "No earlier checkpoints."
      }`
    : "Select a cell, then mark a checkpoint.";
  clearAllFreeButton.disabled = !solving;
  if (selectedIndex === null) {
    selectionLabel.textContent = "Select a cell on the board";
  } else {
    const cell = state.cells[selectedIndex];
    selectionLabel.textContent = `${cellName(selectedIndex)}${cell.main === null ? " — empty" : ` — ${cell.main}${cell.given ? " (given)" : ""}`}`;
  }
  const selectedCell = selectedIndex === null ? null : state.cells[selectedIndex];
  const canRemoveMain =
    selectedCell &&
    selectedCell.main !== null &&
    (!solving || !selectedCell.given);
  removeMainButton.disabled = !canRemoveMain;
  clearCellFreeButton.disabled = !solving || selectedIndex === null;
  syncNumberPadAvailability();
  renderBoard();
}

// Enter a unique blinking helper, or explain why an ambiguous one was skipped.
function enterBlinkingHelper(index) {
  const blinkingNumbers = state.cells[index].blinking_helpers;
  if (blinkingNumbers.length !== 1) {
    setStatus(
      blinkingNumbers.length > 1
        ? "Multiple helpers are blinking in this cell; choose one manually."
        : "There is no blinking helper in this cell.",
    );
    return;
  }
  request("set_main", { index, number: blinkingNumbers[0] });
}

// Prefer a uniquely solvable selected cell, then keep the existing row-major fallback.
function solveTopLeftBlinkingCell() {
  if (
    selectedIndex !== null &&
    state.cells[selectedIndex].blinking_helpers.length === 1
  ) {
    enterBlinkingHelper(selectedIndex);
    return;
  }
  const index = state.cells.findIndex(
    (cell) => cell.blinking_helpers.length > 0,
  );
  if (index !== -1) enterBlinkingHelper(index);
}

// Apply a chosen digit as either a main number or a free-number toggle.
function selectedNumber(number) {
  if (selectedIndex === null) {
    setStatus("Select a cell first.");
    return;
  }
  const cell = state.cells[selectedIndex];
  if (state.mode === "solving" && selectedEntryAction() === "free") {
    showFreeCandidates();
    request("toggle_free", { index: selectedIndex, number });
  } else if (state.mode === "solving" && cell.given) {
    setStatus("Given numbers cannot be changed while solving.");
  } else {
    request("set_main", { index: selectedIndex, number });
  }
}

// Hide a modal dialog after a button or keyboard dismissal.
function closeDialog(dialog) {
  const wasOpen = !dialog.hidden;
  dialog.hidden = true;
  if (dialog === helpDialog && wasOpen) helpToggle.focus();
}

function openHelpDialog() {
  helpDialog.hidden = false;
  helpCloseButton.focus();
}

function showHelpOnFirstVisit() {
  const hasSeenHelp = document.cookie
    .split(";")
    .some((part) => part.trim() === `${HELP_SHOWN_COOKIE}=1`);
  if (hasSeenHelp) return;

  document.cookie = `${HELP_SHOWN_COOKIE}=1; Max-Age=${HELP_SHOWN_COOKIE_MAX_AGE}; Path=/; SameSite=Lax`;
  openHelpDialog();
}

// Load saved puzzle summaries and populate the history-selection dialog.
async function showHistory() {
  try {
    const response = await fetch(appUrl("/api/history"), { cache: "no-store" });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || "Could not load history.");
    historyList.replaceChildren();
    emptyHistory.hidden = result.history.length !== 0;
    result.history.forEach((entry) => {
      const item = document.createElement("li");
      const button = document.createElement("button");
      const time = document.createElement("time");
      const thumbnail = document.createElement("span");
      const info = document.createElement("span");
      const details = document.createElement("span");
      button.type = "button";
      button.className = "history-entry";
      time.dateTime = entry.id;
      time.textContent = new Date(entry.id).toLocaleString();
      thumbnail.className = "history-thumbnail";
      thumbnail.setAttribute("aria-hidden", "true");
      entry.givens.forEach((number) => {
        const cell = document.createElement("span");
        cell.className = "history-thumbnail-cell";
        if (number !== null) {
          cell.classList.add("has-given");
          cell.textContent = String(number);
        }
        thumbnail.append(cell);
      });
      info.className = "history-entry-info";
      details.className = "history-entry-count";
      details.textContent = `${entry.given_count} given numbers`;
      info.append(time, details);
      button.append(thumbnail, info);
      button.addEventListener("click", async () => {
        await request("load_history", { id: entry.id });
        closeDialog(historyDialog);
      });
      item.append(button);
      historyList.append(item);
    });
    historyDialog.hidden = false;
  } catch (error) {
    setStatus(error.message);
  }
}

// Build the mouse number pad with one button for each Sudoku digit.
for (let number = 1; number <= 9; number += 1) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "number-button";
  button.textContent = String(number);
  button.setAttribute("aria-label", `Enter ${number}`);
  button.addEventListener("click", () => selectedNumber(number));
  numberPad.append(button);
}

// Suppress the browser menu throughout the board; only candidate cells reveal.
boardElement.addEventListener("contextmenu", (event) => {
  event.preventDefault();
});
boardElement.addEventListener("pointerdown", (event) => {
  if (event.button !== 2) return;
  event.preventDefault();
  const cellElement =
    event.target instanceof Element ? event.target.closest(".cell") : null;
  if (!cellElement || !boardElement.contains(cellElement)) return;
  const index = Array.prototype.indexOf.call(boardElement.children, cellElement);
  if (hintActive && index !== hintedCellIndex) return;
  const cell = state?.cells[index];
  if (cell) revealHelperCandidates(cellElement, cell);
});

// Keep free-number entry and its visible candidate display in sync.
entryModeToggle.addEventListener("change", () => {
  if (entryModeToggle.checked) showFreeCandidates();
  entryMainLabel.classList.toggle("active", !entryModeToggle.checked);
  entryFreeLabel.classList.toggle("active", entryModeToggle.checked);
  syncNumberPadAvailability();
});

// Connect the main controls to their corresponding API actions.
layoutToggle.addEventListener("click", () => {
  tacticsLayoutActive = !tacticsLayoutActive;
  render();
  refreshState();
});
responsiveLayoutToggle.addEventListener("change", () => {
  applyResponsiveLayout(responsiveLayoutToggle.checked, true);
  render();
});
workflowToggle.addEventListener("click", () => {
  setWorkflowPanelOpen(workflowControls.hidden);
});
helpToggle.addEventListener("click", () => {
  openHelpDialog();
});
puzzleStringToggle.addEventListener("click", () => {
  puzzleStringVisible = !puzzleStringVisible;
  if (puzzleStringVisible) refreshPuzzleStringOutput();
  else puzzleStringOutput.value = "";
  puzzleStringDisplay.hidden = !puzzleStringVisible;
  puzzleStringToggle.textContent = puzzleStringVisible
    ? "Hide Sudoku string"
    : "Show Sudoku string";
  puzzleStringToggle.setAttribute("aria-expanded", String(puzzleStringVisible));
});
document
  .querySelector("#puzzle-string-import")
  .addEventListener("click", async () => {
    const imported = await request("import_puzzle_string", {
      value: puzzleStringInput.value,
    });
    if (imported) puzzleStringInput.value = "";
  });
allTechniquesToggle.addEventListener("change", () => {
  enabledTechniqueIds = new Set(
    allTechniquesToggle.checked
      ? state.techniques.map((technique) => technique.id)
      : [],
  );
  saveEnabledTechniques();
  focusedTechniqueId = null;
  render();
  if (tacticsLayoutActive) refreshState();
});
startSolvingButton.addEventListener("click", () => request("start_solving"));
candidateDisplay.addEventListener("change", () => {
  if (usesHintsDisplay()) {
    showReasonToggle.checked = false;
    highlightReasonToggle.checked = false;
  }
  render();
});
hintButton.addEventListener("click", () => {
  if (hintButton.disabled) return;
  hintActive = !hintActive;
  render();
});
givenNumberFill.addEventListener("change", handleNumberAppearanceChange);
givenNumberColor.addEventListener("input", handleNumberAppearanceChange);
enteredNumberColor.addEventListener("input", handleNumberAppearanceChange);
showReasonToggle.addEventListener("change", renderBoard);
highlightReasonToggle.addEventListener("change", () => {
  if (highlightReasonToggle.checked && hoveredHelperCauseIndices) {
    highlightHelperCauses(hoveredHelperCauseIndices);
  } else {
    highlightHelperCauses([]);
  }
});
returnToEntryButton.addEventListener("click", () => {
  clearDialog.hidden = false;
});
solveOneButton.addEventListener("click", solveTopLeftBlinkingCell);
document.querySelector("#clear-attempt").addEventListener("click", async () => {
  if (await request("clear_attempt")) {
    selectedIndex = null;
    closeDialog(clearDialog);
  }
});
document.querySelector("#new-puzzle").addEventListener("click", async () => {
  if (await request("new_puzzle")) {
    selectedIndex = null;
    closeDialog(clearDialog);
  }
});
undoButton.addEventListener("click", () => request("undo"));
redoButton.addEventListener("click", () => request("redo"));
undoEntryButton.addEventListener("click", () => request("undo"));
redoEntryButton.addEventListener("click", () => request("redo"));
markCheckpointButton.addEventListener("click", () => {
  if (selectedIndex !== null) {
    request("mark_checkpoint", { index: selectedIndex });
  }
});
restoreCheckpointButton.addEventListener("click", () => {
  request("restore_checkpoint");
});
markCheckpointEntryButton.addEventListener("click", () => {
  if (selectedIndex !== null) request("mark_checkpoint", { index: selectedIndex });
});
restoreCheckpointEntryButton.addEventListener("click", () => {
  request("restore_checkpoint");
});
removeMainButton.addEventListener("click", () => {
  if (selectedIndex !== null) request("set_main", { index: selectedIndex, number: null });
});
clearCellFreeButton.addEventListener("click", () => {
  if (selectedIndex !== null) request("clear_free", { index: selectedIndex });
});
clearAllFreeButton.addEventListener("click", () => request("clear_all_free"));
document.querySelector("#history-button").addEventListener("click", showHistory);
workflowHistoryButton.addEventListener("click", showHistory);

// Let cancel buttons and backdrop clicks dismiss either modal.
document.querySelectorAll(".cancel-dialog").forEach((button) => {
  button.addEventListener("click", () => {
    closeDialog(clearDialog);
    closeDialog(historyDialog);
    closeDialog(helpDialog);
  });
});

document.querySelectorAll(".dialog-backdrop").forEach((backdrop) => {
  backdrop.addEventListener("click", (event) => {
    if (event.target === backdrop) closeDialog(backdrop);
  });
});

document.addEventListener("pointerup", restoreTemporaryHelperReveal);
document.addEventListener("pointercancel", restoreTemporaryHelperReveal);
window.addEventListener("blur", restoreTemporaryHelperReveal);
document.addEventListener("focusin", syncResponsiveTextInputFocus);
document.addEventListener("focusout", () => {
  window.requestAnimationFrame(syncResponsiveTextInputFocus);
});

// Handle arrow-key navigation, digit entry, deletion, and modal dismissal.
document.addEventListener("keydown", (event) => {
  const dialogs = [clearDialog, historyDialog, helpDialog];
  const dialogOpen = dialogs.some((dialog) => !dialog.hidden);
  if (event.key === "Escape" && dialogOpen) {
    dialogs.forEach(closeDialog);
    return;
  }
  if (!helpDialog.hidden && event.key === "Tab") {
    const focusable = [
      ...helpDialog.querySelectorAll(
        'a[href], button:not([disabled]), input:not([disabled]), textarea:not([disabled]), select:not([disabled])',
      ),
    ];
    const first = focusable[0];
    const last = focusable[focusable.length - 1];
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (
      !event.shiftKey &&
      (document.activeElement === last || !helpDialog.contains(document.activeElement))
    ) {
      event.preventDefault();
      first.focus();
    }
    return;
  }
  if (!state || dialogOpen) return;
  const entryActionFocused = event.target === entryModeToggle;
  if (
    (event.target instanceof HTMLInputElement && !entryActionFocused) ||
    event.target instanceof HTMLTextAreaElement ||
    event.target instanceof HTMLSelectElement
  ) return;
  if (
    entryActionFocused &&
    !/^[1-9]$/.test(event.key) &&
    !/^(?:Digit|Numpad)[1-9]$/.test(event.code)
  ) return;
  const arrowDeltas = {
    ArrowUp: [-1, 0],
    ArrowDown: [1, 0],
    ArrowLeft: [0, -1],
    ArrowRight: [0, 1],
  };
  if (arrowDeltas[event.key] && selectedIndex !== null) {
    event.preventDefault();
    const [rowDelta, columnDelta] = arrowDeltas[event.key];
    const row = Math.floor(selectedIndex / 9);
    const column = selectedIndex % 9;
    const nextRow = row + rowDelta;
    const nextColumn = column + columnDelta;
    if (nextRow >= 0 && nextRow < 9 && nextColumn >= 0 && nextColumn < 9) {
      selectedIndex = nextRow * 9 + nextColumn;
      render();
    }
    return;
  }
  if (event.code === "Space") {
    if (
      event.target instanceof HTMLButtonElement &&
      !event.target.classList.contains("cell")
    ) return;
    if (state.mode === "solving" && selectedIndex !== null) {
      event.preventDefault();
      enterBlinkingHelper(selectedIndex);
    }
    return;
  }
  const codeDigit = event.code.match(/^(?:Digit|Numpad)([1-9])$/)?.[1];
  const digit = /^[1-9]$/.test(event.key) ? event.key : codeDigit;
  if (digit) {
    event.preventDefault();
    if (selectedIndex === null) {
      setStatus("Select a cell first.");
      return;
    }
    const cell = state.cells[selectedIndex];
    const number = Number(digit);
    if (event.shiftKey || selectedEntryAction() === "free") {
      if (state.mode !== "solving") {
        setStatus("Free numbers are available while solving.");
      } else {
        showFreeCandidates();
        request("toggle_free", { index: selectedIndex, number });
      }
    } else if (state.mode === "solving" && cell.given) {
      setStatus("Given numbers cannot be changed while solving.");
    } else {
      request("set_main", { index: selectedIndex, number });
    }
  } else if ((event.key === "Backspace" || event.key === "Delete") && selectedIndex !== null) {
    event.preventDefault();
    request("set_main", { index: selectedIndex, number: null });
  }
});

loadNumberAppearance();
updateNumberStyles();
const isPc = isPcDevice();
document.querySelector(".responsive-layout-toggle").hidden = !isPc;
applyResponsiveLayout(isPc ? loadResponsiveLayoutPreference() : true);
showHelpOnFirstVisit();

// Fetch the persisted board before drawing the initial application view.
async function initialize() {
  try {
    const response = await fetch(appUrl("/api/state"), { cache: "no-store" });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || "Could not load puzzle.");
    state = result;
    render();
  } catch (error) {
    setStatus(error.message);
  }
}

initialize();
