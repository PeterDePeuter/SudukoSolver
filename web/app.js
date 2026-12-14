"use strict";

// Cache the page elements that rendering and event handlers update.
const boardElement = document.querySelector("#board");
const modeLabel = document.querySelector("#mode-label");
const selectionLabel = document.querySelector("#selection-label");
const statusMessage = document.querySelector("#status-message");
const numberPad = document.querySelector("#number-pad");
const entryMode = document.querySelector("#entry-mode");
const candidateDisplay = document.querySelector("#candidate-display");
const givenNumberFill = document.querySelector("#given-number-fill");
const givenNumberColor = document.querySelector("#given-number-color");
const enteredNumberColor = document.querySelector("#entered-number-color");
const helperOptions = document.querySelector("#helper-options");
const showReasonToggle = document.querySelector("#show-reason");
const highlightReasonToggle = document.querySelector("#highlight-reason");
const startSolvingButton = document.querySelector("#start-solving");
const returnToEntryButton = document.querySelector("#return-to-entry");
const undoButton = document.querySelector("#undo");
const redoButton = document.querySelector("#redo");
const markCheckpointButton = document.querySelector("#mark-checkpoint");
const restoreCheckpointButton = document.querySelector("#restore-checkpoint");
const checkpointStatus = document.querySelector("#checkpoint-status");
const clearCellFreeButton = document.querySelector("#clear-cell-free");
const clearAllFreeButton = document.querySelector("#clear-all-free");
const removeMainButton = document.querySelector("#remove-main");
const clearDialog = document.querySelector("#clear-dialog");
const historyDialog = document.querySelector("#history-dialog");
const historyList = document.querySelector("#history-list");
const emptyHistory = document.querySelector("#empty-history");

// Keep transient browser state separate from the authoritative backend state.
let state = null;
let selectedIndex = null;
let mutationQueue = Promise.resolve();
let hoveredHelperCauseIndices = null;

// Convert a zero-based cell index to the row/column label shown in the UI.
function cellName(index) {
  return `Row ${Math.floor(index / 9) + 1}, column ${(index % 9) + 1}`;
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

// Read the selected mouse number-pad action, defaulting to main-number entry.
function selectedEntryAction() {
  return document.querySelector('input[name="entry-action"]:checked')?.value ?? "main";
}

// Make newly entered free numbers visible by switching to their display mode.
function showFreeCandidates() {
  if (candidateDisplay.value !== "free") {
    candidateDisplay.value = "free";
    renderBoard();
  }
}

// Send an action in order with earlier mutations, then render the returned state.
function request(action, extra = {}) {
  const perform = async () => {
    setStatus("");
    try {
      const response = await fetch("/api/action", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action, ...extra }),
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || "The action failed.");
      state = result.state;
      if (Number.isInteger(result.restored_checkpoint_index)) {
        selectedIndex = result.restored_checkpoint_index;
      }
      render();
    } catch (error) {
      setStatus(error.message);
    }
  };
  mutationQueue = mutationQueue.then(perform, perform);
  return mutationQueue;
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

// Recreate the board from backend state, including selection and annotations.
function renderBoard() {
  hoveredHelperCauseIndices = null;
  highlightHelperCauses([]);
  boardElement.replaceChildren();
  const checkpointByCell = new Map();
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
    const checkpoint = checkpointByCell.get(index);
    if (checkpoint) {
      button.classList.add(`checkpoint-color-${checkpoint.color}`);
      button.title = `Checkpoint ${checkpoint.number}`;
    }
    if (
      state.mode === "solving" &&
      candidateDisplay.value === "helpers" &&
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
        if (highlightReasonToggle.checked) {
          highlightHelperCauses(hoveredHelperCauseIndices);
        }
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
      if (candidateDisplay.value === "helpers") {
        button.append(
          makeMiniGrid(
            cell.helpers,
            "helpers",
            cell.blinking_helpers,
            cell.blinking_helper_reasons,
            showReasonToggle.checked,
          ),
        );
      } else if (candidateDisplay.value === "free") {
        button.append(makeMiniGrid(cell.free, "free-numbers"));
      }
    } else if (cell.main !== null) {
      const main = document.createElement("span");
      // In Helpers mode, main numbers occupy the whole cell like givens.
      const helperModeClass =
        !cell.given &&
        state.mode === "solving" &&
        candidateDisplay.value === "helpers"
          ? " helper-mode"
          : "";
      main.className = `main-number ${cell.given ? "given" : "user-number"}${helperModeClass}`;
      main.textContent = String(cell.main);
      button.append(main);
    }
    boardElement.append(button);
  });
  if (selectedIndex !== null) {
    boardElement.children[selectedIndex].focus({ preventScroll: true });
  }
}

// Synchronize controls and labels with the latest puzzle state and selection.
function render() {
  if (!state) return;
  const solving = state.mode === "solving";
  modeLabel.textContent = solving ? "Solving puzzle" : "Data entry";
  helperOptions.hidden = !solving;
  startSolvingButton.hidden = solving;
  returnToEntryButton.hidden = !solving;
  entryMode.hidden = !solving;
  undoButton.disabled = !state.can_undo;
  redoButton.disabled = !state.can_redo;
  const latestCheckpoint = state.checkpoints[state.checkpoints.length - 1];
  markCheckpointButton.disabled = selectedIndex === null;
  restoreCheckpointButton.disabled = !latestCheckpoint;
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
  const canEditSelected = solving && selectedCell && !selectedCell.given;
  removeMainButton.disabled = !canEditSelected || selectedCell.main === null;
  clearCellFreeButton.disabled = !solving || selectedIndex === null;
  numberPad.querySelectorAll("button").forEach((button) => {
    button.disabled = !selectedCell || (solving && selectedCell.given);
  });
  renderBoard();
}

// Apply a chosen digit as either a main number or a free-number toggle.
function selectedNumber(number) {
  if (selectedIndex === null) {
    setStatus("Select a cell first.");
    return;
  }
  const cell = state.cells[selectedIndex];
  if (state.mode === "solving" && cell.given) {
    setStatus("Given numbers cannot be changed while solving.");
    return;
  }
  if (state.mode === "solving" && selectedEntryAction() === "free") {
    if (cell.main !== null) {
      setStatus("Free numbers can only be edited in an empty cell.");
      return;
    }
    showFreeCandidates();
    request("toggle_free", { index: selectedIndex, number });
  } else {
    request("set_main", { index: selectedIndex, number });
  }
}

// Hide a modal dialog after a button or keyboard dismissal.
function closeDialog(dialog) {
  dialog.hidden = true;
}

// Load saved puzzle summaries and populate the history-selection dialog.
async function showHistory() {
  try {
    const response = await fetch("/api/history", { cache: "no-store" });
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

// Keep free-number entry and its visible candidate display in sync.
document.querySelectorAll('input[name="entry-action"]').forEach((input) => {
  input.addEventListener("change", () => {
    if (input.checked && input.value === "free") showFreeCandidates();
  });
});

// Connect the main controls to their corresponding API actions.
startSolvingButton.addEventListener("click", () => request("start_solving"));
candidateDisplay.addEventListener("change", renderBoard);
givenNumberFill.addEventListener("change", updateNumberStyles);
givenNumberColor.addEventListener("input", updateNumberStyles);
enteredNumberColor.addEventListener("input", updateNumberStyles);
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
document.querySelector("#clear-attempt").addEventListener("click", async () => {
  await request("clear_attempt");
  selectedIndex = null;
  closeDialog(clearDialog);
});
document.querySelector("#new-puzzle").addEventListener("click", async () => {
  await request("new_puzzle");
  selectedIndex = null;
  closeDialog(clearDialog);
});
undoButton.addEventListener("click", () => request("undo"));
redoButton.addEventListener("click", () => request("redo"));
markCheckpointButton.addEventListener("click", () => {
  if (selectedIndex !== null) {
    request("mark_checkpoint", { index: selectedIndex });
  }
});
restoreCheckpointButton.addEventListener("click", () => {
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

// Let cancel buttons and backdrop clicks dismiss either modal.
document.querySelectorAll(".cancel-dialog").forEach((button) => {
  button.addEventListener("click", () => {
    closeDialog(clearDialog);
    closeDialog(historyDialog);
  });
});

document.querySelectorAll(".dialog-backdrop").forEach((backdrop) => {
  backdrop.addEventListener("click", (event) => {
    if (event.target === backdrop) closeDialog(backdrop);
  });
});

// Handle arrow-key navigation, digit entry, deletion, and modal dismissal.
document.addEventListener("keydown", (event) => {
  if (!state || clearDialog.hidden === false || historyDialog.hidden === false) return;
  if (
    event.target instanceof HTMLInputElement ||
    event.target instanceof HTMLTextAreaElement ||
    event.target instanceof HTMLSelectElement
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
  const codeDigit = event.code.match(/^(?:Digit|Numpad)([1-9])$/)?.[1];
  const digit = /^[1-9]$/.test(event.key) ? event.key : codeDigit;
  if (digit) {
    event.preventDefault();
    if (selectedIndex === null) {
      setStatus("Select a cell first.");
      return;
    }
    const cell = state.cells[selectedIndex];
    if (state.mode === "solving" && cell.given) {
      setStatus("Given numbers cannot be changed while solving.");
      return;
    }
    const number = Number(digit);
    if (event.shiftKey) {
      if (state.mode !== "solving") {
        setStatus("Free numbers are available while solving.");
      } else if (cell.main !== null) {
        setStatus("Free numbers can only be edited in an empty cell.");
      } else {
        showFreeCandidates();
        request("toggle_free", { index: selectedIndex, number });
      }
    } else {
      request("set_main", { index: selectedIndex, number });
    }
  } else if ((event.key === "Backspace" || event.key === "Delete") && selectedIndex !== null) {
    event.preventDefault();
    request("set_main", { index: selectedIndex, number: null });
  } else if (event.key === "Escape") {
    closeDialog(clearDialog);
    closeDialog(historyDialog);
  }
});

updateNumberStyles();

// Fetch the persisted board before drawing the initial application view.
async function initialize() {
  try {
    const response = await fetch("/api/state", { cache: "no-store" });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || "Could not load puzzle.");
    state = result;
    render();
  } catch (error) {
    modeLabel.textContent = "Could not load puzzle";
    setStatus(error.message);
  }
}

initialize();
