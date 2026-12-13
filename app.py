from __future__ import annotations

import argparse
import copy
import json
import logging
import os
import tempfile
import threading
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse


ROOT = Path(__file__).resolve().parent
WEB_ROOT = ROOT / "web"
DIGITS = set(range(1, 10))
CELL_COUNT = 81


def empty_state() -> dict[str, Any]:
    return {
        "mode": "data_entry",
        "cells": [
            {"main": None, "given": False, "free": []}
            for _ in range(CELL_COUNT)
        ],
    }


def validate_state(state: Any) -> dict[str, Any]:
    if not isinstance(state, dict) or state.get("mode") not in {
        "data_entry",
        "solving",
    }:
        raise ValueError("Invalid saved puzzle state.")
    cells = state.get("cells")
    if not isinstance(cells, list) or len(cells) != CELL_COUNT:
        raise ValueError("Saved puzzle must contain exactly 81 cells.")

    validated_cells = []
    for cell in cells:
        if not isinstance(cell, dict):
            raise ValueError("Invalid cell in saved puzzle.")
        main = cell.get("main")
        given = cell.get("given")
        free = cell.get("free")
        if main is not None and (type(main) is not int or main not in DIGITS):
            raise ValueError("Main numbers must be digits from 1 through 9.")
        if type(given) is not bool or not isinstance(free, list):
            raise ValueError("Invalid cell metadata in saved puzzle.")
        if given and main is None:
            raise ValueError("A given cell must contain a main number.")
        if any(type(number) is not int or number not in DIGITS for number in free):
            raise ValueError("Free numbers must be digits from 1 through 9.")
        validated_cells.append(
            {"main": main, "given": given, "free": sorted(set(free))}
        )
    return {"mode": state["mode"], "cells": validated_cells}


def peer_indices(index: int) -> set[int]:
    row, column = divmod(index, 9)
    peers = {row * 9 + other for other in range(9)}
    peers.update(other * 9 + column for other in range(9))
    box_row, box_column = (row // 3) * 3, (column // 3) * 3
    peers.update(
        (box_row + r) * 9 + box_column + c
        for r in range(3)
        for c in range(3)
    )
    peers.discard(index)
    return peers


def analyze_state(state: dict[str, Any]) -> dict[str, Any]:
    cells = copy.deepcopy(state["cells"])
    conflicts: set[int] = set()

    units: list[tuple[str, list[int]]] = []
    units.extend(
        (
            f"row {row + 1}",
            [row * 9 + col for col in range(9)],
        )
        for row in range(9)
    )
    units.extend(
        (
            f"column {column + 1}",
            [row * 9 + column for row in range(9)],
        )
        for column in range(9)
    )
    for box_row in (0, 3, 6):
        for box_column in (0, 3, 6):
            units.append(
                (
                    (
                        f"3-by-3 box (rows {box_row + 1}-{box_row + 3}, "
                        f"columns {box_column + 1}-{box_column + 3})"
                    ),
                    [
                        (box_row + row) * 9 + box_column + column
                        for row in range(3)
                        for column in range(3)
                    ],
                )
            )
    for _, unit in units:
        positions_by_number: dict[int, list[int]] = {}
        for index in unit:
            number = cells[index]["main"]
            if number is not None:
                positions_by_number.setdefault(number, []).append(index)
        for positions in positions_by_number.values():
            if len(positions) > 1:
                conflicts.update(positions)

    blinking_helpers: list[set[int]] = [set() for _ in range(CELL_COUNT)]
    blinking_helper_reasons: list[dict[int, list[str]]] = [
        {} for _ in range(CELL_COUNT)
    ]
    for index, cell in enumerate(cells):
        helpers = []
        if state["mode"] == "solving" and cell["main"] is None:
            occupied = {
                cells[peer]["main"]
                for peer in peer_indices(index)
                if cells[peer]["main"] is not None
            }
            helpers = sorted(DIGITS - occupied)
            if len(helpers) == 1:
                number = helpers[0]
                blinking_helpers[index].add(number)
                blinking_helper_reasons[index].setdefault(number, []).append(
                    "Only candidate in this cell."
                )
        cell["helpers"] = helpers
        cell["conflict"] = index in conflicts

    if state["mode"] == "solving":
        for unit_name, unit in units:
            candidate_positions: dict[int, list[int]] = {}
            for index in unit:
                for number in cells[index]["helpers"]:
                    candidate_positions.setdefault(number, []).append(index)
            for number, positions in candidate_positions.items():
                if len(positions) == 1:
                    index = positions[0]
                    blinking_helpers[index].add(number)
                    reason = f"Only possible location for {number} in {unit_name}."
                    reasons = blinking_helper_reasons[index].setdefault(number, [])
                    if reason not in reasons:
                        reasons.append(reason)

    for index, cell in enumerate(cells):
        cell["blinking_helpers"] = sorted(blinking_helpers[index])
        cell["blinking_helper_reasons"] = blinking_helper_reasons[index]

    return {
        "mode": state["mode"],
        "cells": cells,
        "can_undo": False,
        "can_redo": False,
    }


class PuzzleStore:
    """Persist puzzles while keeping undo/redo and checkpoints session-local."""

    def __init__(self, path: Path):
        self.path = path
        self.lock = threading.RLock()
        self.edit_log: list[dict[str, Any]] = []
        self.edit_cursor = 0
        self.checkpoints: list[dict[str, Any]] = []
        self.next_checkpoint_number = 1
        self.history: list[dict[str, Any]] = []
        self.state = empty_state()
        if self.path.exists():
            self._load()

    def _load(self) -> None:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self.state = validate_state(data["state"])
            history = data.get("history", [])
            if not isinstance(history, list):
                raise ValueError("Saved history must be a list.")
            self.history = [
                {
                    "id": str(entry["id"]),
                    "state": validate_state(entry["state"]),
                }
                for entry in history
            ]
        except (OSError, KeyError, TypeError, json.JSONDecodeError) as error:
            raise ValueError(f"Could not read saved puzzle data: {error}") from error

    def _save(self) -> None:
        data = {"state": self.state, "history": self.history}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp_path = None
        try:
            with tempfile.NamedTemporaryFile(
                "w",
                encoding="utf-8",
                dir=self.path.parent,
                delete=False,
                suffix=".tmp",
            ) as output:
                temp_path = Path(output.name)
                json.dump(data, output, separators=(",", ":"))
                output.flush()
                os.fsync(output.fileno())
            os.replace(temp_path, self.path)
        finally:
            if temp_path is not None and temp_path.exists():
                temp_path.unlink()

    def get_state(self) -> dict[str, Any]:
        with self.lock:
            result = analyze_state(self.state)
            result["can_undo"] = self.edit_cursor > 0
            result["can_redo"] = self.edit_cursor < len(self.edit_log)
            result["checkpoints"] = [
                {
                    "number": checkpoint["number"],
                    "index": checkpoint["index"],
                    "color": (checkpoint["number"] - 1) % 7,
                }
                for checkpoint in self.checkpoints
            ]
            return result

    def get_history(self) -> list[dict[str, Any]]:
        with self.lock:
            return [
                {
                    "id": entry["id"],
                    "given_count": sum(
                        cell["given"] for cell in entry["state"]["cells"]
                    ),
                }
                for entry in reversed(self.history)
            ]

    def _cell_index(self, value: Any) -> int:
        if type(value) is not int or not 0 <= value < CELL_COUNT:
            raise ValueError("Cell index must be between 0 and 80.")
        return value

    def set_main(self, index: Any, number: Any) -> None:
        with self.lock:
            index = self._cell_index(index)
            if number is not None and (
                type(number) is not int or number not in DIGITS
            ):
                raise ValueError("Choose a number from 1 through 9, or clear it.")
            cell = self.state["cells"][index]
            if self.state["mode"] == "solving" and cell["given"]:
                raise ValueError("Given numbers cannot be changed while solving.")

            before = {"main": cell["main"], "given": cell["given"]}
            if self.state["mode"] == "data_entry":
                cell["main"] = number
                cell["given"] = number is not None
            else:
                cell["main"] = number
            after = {"main": cell["main"], "given": cell["given"]}
            if before == after:
                return

            if self.state["mode"] == "solving":
                if self.edit_cursor < len(self.edit_log):
                    self.edit_log = self.edit_log[: self.edit_cursor]
                    self.checkpoints = [
                        checkpoint
                        for checkpoint in self.checkpoints
                        if checkpoint["cursor"] <= self.edit_cursor
                    ]
                    self._renumber_checkpoints()
                self.edit_log.append(
                    {"index": index, "before": before, "after": after}
                )
                self.edit_cursor += 1
            self._save()

    def mark_checkpoint(self, index: Any) -> None:
        with self.lock:
            checkpoint = {
                "number": self.next_checkpoint_number,
                "index": self._cell_index(index),
                "cursor": self.edit_cursor,
            }
            self.checkpoints.append(checkpoint)
            self.next_checkpoint_number += 1

    def restore_checkpoint(self) -> int:
        with self.lock:
            if not self.checkpoints:
                raise ValueError("There is no checkpoint to restore.")

            checkpoint = self.checkpoints[-1]
            target_cursor = checkpoint["cursor"]
            while self.edit_cursor > target_cursor:
                self.edit_cursor -= 1
                self._apply_edit(
                    self.edit_log[self.edit_cursor], "before"
                )
            while self.edit_cursor < target_cursor:
                self._apply_edit(self.edit_log[self.edit_cursor], "after")
                self.edit_cursor += 1

            self.checkpoints.pop()
            self._renumber_checkpoints()
            self._save()
            return checkpoint["index"]

    def _apply_edit(self, edit: dict[str, Any], value_key: str) -> None:
        cell = self.state["cells"][edit["index"]]
        cell["main"] = edit[value_key]["main"]
        cell["given"] = edit[value_key]["given"]

    def toggle_free(self, index: Any, number: Any) -> None:
        with self.lock:
            index = self._cell_index(index)
            if type(number) is not int or number not in DIGITS:
                raise ValueError("Choose a free number from 1 through 9.")
            if self.state["mode"] != "solving":
                raise ValueError("Free numbers are available while solving.")
            cell = self.state["cells"][index]
            if number in cell["free"]:
                cell["free"].remove(number)
            else:
                cell["free"].append(number)
                cell["free"].sort()
            self._save()

    def clear_free(self, index: Any | None = None) -> None:
        with self.lock:
            if index is None:
                for cell in self.state["cells"]:
                    cell["free"] = []
            else:
                self.state["cells"][self._cell_index(index)]["free"] = []
            self._save()

    def start_solving(self) -> None:
        with self.lock:
            if self.state["mode"] != "data_entry":
                raise ValueError("The puzzle is already in solving mode.")
            self.state["mode"] = "solving"
            created_at = datetime.now(timezone.utc)
            timestamp = created_at.isoformat(timespec="microseconds")
            existing_ids = {entry["id"] for entry in self.history}
            while timestamp in existing_ids:
                created_at += timedelta(microseconds=1)
                timestamp = created_at.isoformat(timespec="microseconds")
            self.history.append(
                {"id": timestamp, "state": copy.deepcopy(self.state)}
            )
            self.edit_log.clear()
            self.edit_cursor = 0
            self._save()

    def clear_attempt(self) -> None:
        with self.lock:
            for cell in self.state["cells"]:
                if not cell["given"]:
                    cell["main"] = None
            self.state["mode"] = "data_entry"
            self._reset_session_edits()
            self._save()

    def new_puzzle(self) -> None:
        with self.lock:
            self.state = empty_state()
            self._reset_session_edits()
            self._save()

    def load_history(self, entry_id: Any) -> None:
        with self.lock:
            if not isinstance(entry_id, str):
                raise ValueError("Invalid history entry.")
            for entry in self.history:
                if entry["id"] == entry_id:
                    self.state = copy.deepcopy(entry["state"])
                    self._reset_session_edits()
                    self._save()
                    return
            raise ValueError("That history entry was not found.")

    def _reset_session_edits(self) -> None:
        self.edit_log.clear()
        self.edit_cursor = 0
        self.checkpoints.clear()
        self.next_checkpoint_number = 1

    def _renumber_checkpoints(self) -> None:
        for number, checkpoint in enumerate(self.checkpoints, start=1):
            checkpoint["number"] = number
        self.next_checkpoint_number = len(self.checkpoints) + 1

    def undo(self) -> None:
        with self.lock:
            if self.edit_cursor == 0:
                raise ValueError("There is no main-number edit to undo.")
            self.edit_cursor -= 1
            self._apply_edit(self.edit_log[self.edit_cursor], "before")
            self._save()

    def redo(self) -> None:
        with self.lock:
            if self.edit_cursor >= len(self.edit_log):
                raise ValueError("There is no main-number edit to redo.")
            self._apply_edit(self.edit_log[self.edit_cursor], "after")
            self.edit_cursor += 1
            self._save()


class SudokuRequestHandler(BaseHTTPRequestHandler):
    store: PuzzleStore

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/api/state":
            self._send_json(200, self.store.get_state())
        elif path == "/api/history":
            self._send_json(200, {"history": self.store.get_history()})
        elif path in {"/", "/index.html"}:
            self._send_file("index.html", "text/html; charset=utf-8")
        elif path == "/app.js":
            self._send_file("app.js", "text/javascript; charset=utf-8")
        elif path == "/styles.css":
            self._send_file("styles.css", "text/css; charset=utf-8")
        else:
            self._send_json(404, {"error": "Not found."})

    def do_POST(self) -> None:
        if urlparse(self.path).path != "/api/action":
            self._send_json(404, {"error": "Not found."})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 16_384:
                raise ValueError("Request body must be between 1 and 16384 bytes.")
            payload = json.loads(self.rfile.read(length))
            if not isinstance(payload, dict) or not isinstance(
                payload.get("action"), str
            ):
                raise ValueError("Invalid action request.")
            restored_checkpoint_index = self._perform_action(payload)
            result = {"state": self.store.get_state()}
            if restored_checkpoint_index is not None:
                result["restored_checkpoint_index"] = restored_checkpoint_index
            self._send_json(200, result)
        except (ValueError, json.JSONDecodeError) as error:
            self._send_json(400, {"error": str(error)})
        except OSError:
            logging.exception("Could not save Sudoku state")
            self._send_json(500, {"error": "Could not save puzzle data to disk."})

    def _perform_action(self, payload: dict[str, Any]) -> int | None:
        action = payload["action"]
        if action == "set_main":
            self.store.set_main(payload.get("index"), payload.get("number"))
        elif action == "toggle_free":
            self.store.toggle_free(payload.get("index"), payload.get("number"))
        elif action == "clear_free":
            if "index" not in payload:
                raise ValueError("A cell index is required to clear cell notes.")
            self.store.clear_free(payload.get("index"))
        elif action == "clear_all_free":
            self.store.clear_free()
        elif action == "start_solving":
            self.store.start_solving()
        elif action == "clear_attempt":
            self.store.clear_attempt()
        elif action == "new_puzzle":
            self.store.new_puzzle()
        elif action == "load_history":
            self.store.load_history(payload.get("id"))
        elif action == "undo":
            self.store.undo()
        elif action == "redo":
            self.store.redo()
        elif action == "mark_checkpoint":
            self.store.mark_checkpoint(payload.get("index"))
        elif action == "restore_checkpoint":
            return self.store.restore_checkpoint()
        else:
            raise ValueError("Unknown action.")
        return None

    def _send_file(self, name: str, content_type: str) -> None:
        try:
            body = (WEB_ROOT / name).read_bytes()
        except OSError:
            logging.exception("Could not read web asset %s", name)
            self._send_json(500, {"error": "Could not load the application interface."})
            return
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, status: int, data: Any) -> None:
        body = json.dumps(data, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: Any) -> None:
        logging.info("%s - %s", self.address_string(), format % args)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the Sudoku Helper.")
    parser.add_argument("--host", default="127.0.0.1", help="Interface to bind to.")
    parser.add_argument("--port", type=int, default=8000, help="Port to listen on.")
    parser.add_argument(
        "--data",
        type=Path,
        default=ROOT / ".sudoku_data.json",
        help="Path for persisted puzzle and history data.",
    )
    args = parser.parse_args()
    store = PuzzleStore(args.data)

    class Handler(SudokuRequestHandler):
        pass

    Handler.store = store
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    print(f"Sudoku Helper is running at http://{args.host}:{args.port}/")
    print(f"Puzzle data is stored in {args.data.resolve()}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping Sudoku Helper.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
