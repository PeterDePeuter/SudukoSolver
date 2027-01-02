"""Standard-library HTTP server and authoritative Sudoku application logic."""

from __future__ import annotations

import argparse
import copy
import hashlib
from itertools import combinations
from itertools import product
import json
import logging
import os
import secrets
import sqlite3
import tempfile
import threading
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse


ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = (
    ROOT.parent.parent
    if ROOT.name == "python" and ROOT.parent.name == "src"
    else ROOT
)
WEB_ROOT = PROJECT_ROOT / "src" / "web" if PROJECT_ROOT != ROOT else ROOT
RUNTIME_ROOT = PROJECT_ROOT / "runtime" if PROJECT_ROOT != ROOT else ROOT / "localstorage"
DIGITS = set(range(1, 10))
CELL_COUNT = 81
TECHNIQUE_GROUPS = {
    "very-simple": [
        ("naked-single", "Naked Single"),
        ("hidden-single", "Hidden Single"),
    ],
    "simple": [
        ("naked-pair", "Naked Pair"),
        ("hidden-pair", "Hidden Pair"),
        ("naked-triple", "Naked Triple"),
        ("hidden-triple", "Hidden Triple"),
        ("naked-quad", "Naked Quad"),
        ("hidden-quad", "Hidden Quad"),
        ("locked-candidates-1", "Locked Candidates Type 1"),
        ("locked-candidates-2", "Locked Candidates Type 2"),
    ],
    "advanced": [
        ("x-wing", "X-Wing"),
        ("xy-wing", "XY-Wing"),
        ("xyz-wing", "XYZ-Wing"),
        ("w-wing", "W-Wing"),
        ("sue-de-coq", "Sue de Coq"),
        ("skyscraper", "Skyscraper"),
        ("two-string-kite", "Two-String Kite"),
        ("turbot-fish", "Turbot Fish"),
        ("unique-rectangle", "Unique Rectangle"),
        ("avoidable-rectangle", "Avoidable Rectangle"),
        ("x-cycle", "X-Cycle"),
        ("xy-cycle", "XY-Cycle"),
        ("swordfish", "Swordfish"),
        ("jellyfish", "Jellyfish"),
        ("squirmbag", "Squirmbag"),
        ("fin", "Fin"),
        ("empty-rectangle", "Empty Rectangle"),
        ("bug", "BUG"),
        ("triple-chute", "Triple Chute"),
    ],
    "very-advanced": [
        ("als-xz", "ALS-XZ"),
        ("als-xy-wing", "ALS-XY-Wing"),
        ("death-blossom", "Death Blossom"),
        ("aic", "Alternating Inference Chains"),
        ("forcing-chains", "Forcing Chains"),
        ("nishio", "Nishio"),
        ("template", "Template"),
        ("backtracking", "Backtracking"),
        ("brute-force", "Brute Force"),
    ],
}
TECHNIQUES = [
    {"id": technique_id, "name": name, "group": group}
    for group, techniques in TECHNIQUE_GROUPS.items()
    for technique_id, name in techniques
]


def empty_state() -> dict[str, Any]:
    """Create a fresh data-entry board with 81 empty cells."""
    return {
        "mode": "data_entry",
        "cells": [
            {"main": None, "given": False, "free": []}
            for _ in range(CELL_COUNT)
        ],
    }


def validate_state(state: Any) -> dict[str, Any]:
    """Validate persisted puzzle data and return a normalized copy."""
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
    """Return all other cells sharing the indexed cell's row, column, or box."""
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


def technique_findings(
    cells: list[dict[str, Any]],
    units: list[tuple[str, list[int]]],
) -> list[dict[str, Any]]:
    """Find currently available logical and search-based solving techniques."""
    candidates = {
        index: set(cell["helpers"])
        for index, cell in enumerate(cells)
        if cell["main"] is None
    }
    results: dict[str, dict[str, Any]] = {}

    def record(
        technique_id: str,
        explanation: str,
        placements: list[tuple[int, int]] = [],
        eliminations: list[tuple[int, int]] = [],
        involved: set[int] | None = None,
    ) -> None:
        if not placements and not eliminations:
            return
        candidate_items = [
            {
                "index": index,
                "number": number,
                "action": action,
                "linked_cells": sorted((involved or set()) - {index}),
            }
            for action, moves in (("place", placements), ("eliminate", eliminations))
            for index, number in moves
        ]
        if technique_id in results:
            if technique_id in {"naked-single", "hidden-single"}:
                existing = results[technique_id]
                for key, moves in (
                    ("placements", placements),
                    ("eliminations", eliminations),
                ):
                    known = {
                        (move["index"], move["number"])
                        for move in existing[key]
                    }
                    existing[key].extend(
                        {"index": index, "number": number}
                        for index, number in moves
                        if (index, number) not in known
                    )
                known_candidates = {
                    (move["index"], move["number"], move["action"])
                    for move in existing["candidates"]
                }
                existing["candidates"].extend(
                    item
                    for item in candidate_items
                    if (item["index"], item["number"], item["action"])
                    not in known_candidates
                )
                existing["cells"] = sorted(
                    set(existing["cells"])
                    | (involved or set())
                    | {index for index, _ in placements}
                    | {index for index, _ in eliminations}
                )
                existing["targets"] = sorted(
                    {move["index"] for move in existing["candidates"]}
                )
                existing["linked_cells"] = sorted(
                    {
                        index
                        for move in existing["candidates"]
                        for index in move["linked_cells"]
                    }
                )
            return
        results[technique_id] = {
            "id": technique_id,
            "explanation": explanation,
            "placements": [
                {"index": index, "number": number}
                for index, number in placements
            ],
            "eliminations": [
                {"index": index, "number": number}
                for index, number in eliminations
            ],
            "cells": sorted(
                (involved or set())
                | {index for index, _ in placements}
                | {index for index, _ in eliminations}
            ),
            "targets": sorted(
                {index for index, _ in placements}
                | {index for index, _ in eliminations}
            ),
            "linked_cells": sorted(
                (involved or set())
                - {index for index, _ in placements}
                - {index for index, _ in eliminations}
            ),
            "candidates": candidate_items,
        }

    def find(technique_id: str) -> bool:
        return technique_id in results

    # Singles
    for index, values in candidates.items():
        if len(values) == 1:
            number = next(iter(values))
            blockers = {
                peer for peer in peer_indices(index)
                if cells[peer]["main"] is not None
                and cells[peer]["main"] != number
            }
            record(
                "naked-single",
                f"Cell {index + 1} has only candidate {number}.",
                [(index, number)],
                involved=blockers,
            )
    for unit_name, unit in units:
        positions: dict[int, list[int]] = {}
        for index in unit:
            for number in candidates.get(index, ()):
                positions.setdefault(number, []).append(index)
        for number, indexes in positions.items():
            if len(indexes) == 1:
                blockers = {
                    peer
                    for other in unit
                    if other != indexes[0]
                    and cells[other]["main"] is None
                    and number not in candidates.get(other, ())
                    for peer in peer_indices(other)
                    if cells[peer]["main"] == number
                }
                record(
                    "hidden-single",
                    f"{number} has only one possible position in {unit_name}.",
                    [(indexes[0], number)],
                    involved=blockers,
                )

    # Naked and hidden subsets of sizes two through four.
    subset_ids = {
        (False, 2): "naked-pair",
        (True, 2): "hidden-pair",
        (False, 3): "naked-triple",
        (True, 3): "hidden-triple",
        (False, 4): "naked-quad",
        (True, 4): "hidden-quad",
    }
    for unit_name, unit in units:
        open_cells = [index for index in unit if index in candidates]
        for size in range(2, 5):
            if not find(subset_ids[(False, size)]):
                for selected in combinations(open_cells, size):
                    combined = set().union(*(candidates[index] for index in selected))
                    if len(combined) != size:
                        continue
                    eliminations = [
                        (index, number)
                        for index in open_cells
                        if index not in selected
                        for number in candidates[index] & combined
                    ]
                    if eliminations:
                        record(
                            subset_ids[(False, size)],
                            f"{size} cells in {unit_name} contain the same {size} candidates.",
                            eliminations=eliminations,
                            involved=set(selected),
                        )
                        break
            if not find(subset_ids[(True, size)]):
                for digits in combinations(DIGITS, size):
                    selected = [
                        index for index in open_cells
                        if candidates[index].intersection(digits)
                    ]
                    if len(selected) != size:
                        continue
                    if set().union(*(candidates[index] for index in selected)) & set(digits) != set(digits):
                        continue
                    if any(candidates[index] - set(digits) for index in selected):
                        eliminations = [
                            (index, number)
                            for index in selected
                            for number in candidates[index] - set(digits)
                        ]
                        record(
                            subset_ids[(True, size)],
                            f"{size} digits in {unit_name} are confined to the same {size} cells.",
                            eliminations=eliminations,
                            involved=set(selected),
                        )
                        break

    # Pointing and claiming (locked candidates).
    boxes = [unit for name, unit in units if name.startswith("3-by-3 box")]
    row_units = [(name, unit) for name, unit in units if name.startswith("row")]
    column_units = [
        (name, unit) for name, unit in units if name.startswith("column")
    ]
    rows = [unit for _, unit in row_units]
    columns = [unit for _, unit in column_units]
    for box in boxes:
        box_set = set(box)
        for number in DIGITS:
            positions = [index for index in box if number in candidates.get(index, ())]
            if len(positions) < 2:
                continue
            same_row = len({index // 9 for index in positions}) == 1
            same_column = len({index % 9 for index in positions}) == 1
            if same_row:
                row = rows[positions[0] // 9]
                moves = [(index, number) for index in row if index not in box_set and number in candidates.get(index, ())]
                record("locked-candidates-1", f"Candidate {number} is confined to one row within a box.", eliminations=moves, involved=set(positions))
            if same_column:
                column = columns[positions[0] % 9]
                moves = [(index, number) for index in column if index not in box_set and number in candidates.get(index, ())]
                record("locked-candidates-1", f"Candidate {number} is confined to one column within a box.", eliminations=moves, involved=set(positions))
    for unit_name, unit in row_units + column_units:
        for number in DIGITS:
            positions = [index for index in unit if number in candidates.get(index, ())]
            if len(positions) < 2 or len({(index // 27, index % 9 // 3) for index in positions}) != 1:
                continue
            box = next(box for box in boxes if positions[0] in box)
            moves = [(index, number) for index in box if index not in unit and number in candidates.get(index, ())]
            record("locked-candidates-2", f"Candidate {number} in {unit_name} is confined to one box.", eliminations=moves, involved=set(positions))

    # Fish patterns, with rows or columns as the base units.
    fish_ids = {2: "x-wing", 3: "swordfish", 4: "jellyfish", 5: "squirmbag"}
    for number in DIGITS:
        for transpose in (False, True):
            base_units = rows if not transpose else columns
            cover_cells = (
                (lambda index: index % 9)
                if not transpose
                else (lambda index: index // 9)
            )
            options = {
                unit_index: {
                    cover_cells(index)
                    for index in unit
                    if number in candidates.get(index, ())
                }
                for unit_index, unit in enumerate(base_units)
            }
            for size, technique_id in fish_ids.items():
                if find(technique_id):
                    continue
                possible_bases = [
                    index for index, covers in options.items()
                    if 2 <= len(covers) <= size
                ]
                for selected in combinations(possible_bases, size):
                    covers = set().union(*(options[index] for index in selected))
                    if len(covers) != size:
                        continue
                    moves = [
                        (index, number)
                        for base_index, unit in enumerate(base_units)
                        if base_index not in selected
                        for index in unit
                        if cover_cells(index) in covers and number in candidates.get(index, ())
                    ]
                    base_cells = {
                        index
                        for base_index in selected
                        for index in base_units[base_index]
                        if number in candidates.get(index, ())
                    }
                    record(
                        technique_id,
                        f"{size} base units and {size} cover units form a fish for {number}.",
                        eliminations=moves,
                        involved=base_cells,
                    )
                    if (
                        size == 3
                        and len({index // 3 for index in selected}) == 3
                        and len({cover // 3 for cover in covers}) == 3
                    ):
                        record(
                            "triple-chute",
                            f"Three chutes constrain all placements of {number} to three cover lines.",
                            eliminations=moves,
                            involved=base_cells,
                        )
                    if find(technique_id):
                        break

    # Finned fish: a small fish with one or more fins in the same box.
    for number in DIGITS:
        for transpose in (False, True):
            base_units = rows if not transpose else columns
            cover_cells = (
                (lambda index: index % 9)
                if not transpose
                else (lambda index: index // 9)
            )
            options = {
                unit_index: {
                    cover_cells(index)
                    for index in unit
                    if number in candidates.get(index, ())
                }
                for unit_index, unit in enumerate(base_units)
            }
            for size in (2, 3, 4):
                if find("fin"):
                    break
                possible_bases = [
                    index for index, covers in options.items()
                    if 2 <= len(covers) <= size + 1
                ]
                for selected in combinations(possible_bases, size):
                    combined_covers = set().union(*(options[index] for index in selected))
                    if len(combined_covers) != size + 1:
                        continue
                    for fish_covers in combinations(combined_covers, size):
                        fish_cover_set = set(fish_covers)
                        fins = [
                            index
                            for base_index in selected
                            for index in base_units[base_index]
                            if number in candidates.get(index, ())
                            and cover_cells(index) not in fish_cover_set
                        ]
                        if not fins:
                            continue
                        fin_boxes = {
                            (index // 27, index % 9 // 3) for index in fins
                        }
                        if len(fin_boxes) != 1:
                            continue
                        moves = [
                            (index, number)
                            for base_index, unit in enumerate(base_units)
                            if base_index not in selected
                            for index in unit
                            if cover_cells(index) in fish_cover_set
                            and number in candidates.get(index, ())
                            and all(index in peer_indices(fin) for fin in fins)
                        ]
                        fish_cells = {
                            index
                            for base_index in selected
                            for index in base_units[base_index]
                            if number in candidates.get(index, ())
                        }
                        record(
                            "fin",
                            f"A finned {size}-fish for {number} confines eliminations to cells seeing its fin.",
                            eliminations=moves,
                            involved=fish_cells | set(fins),
                        )
                        if find("fin"):
                            break
                    if find("fin"):
                        break

    # XY-Wing and XYZ-Wing.
    bivalue = [index for index, values in candidates.items() if len(values) == 2]
    trivalue = [index for index, values in candidates.items() if len(values) == 3]
    for pivot in trivalue:
        pivot_values = candidates[pivot]
        if not find("xyz-wing"):
            pincers = [
                index for index in bivalue
                if index in peer_indices(pivot)
                and candidates[index] < pivot_values
            ]
            for first, second in combinations(pincers, 2):
                if candidates[first] | candidates[second] != pivot_values:
                    continue
                shared = candidates[first] & candidates[second]
                if len(shared) != 1:
                    continue
                number = next(iter(shared))
                targets = peer_indices(pivot) & peer_indices(first) & peer_indices(second)
                moves = [(index, number) for index in targets if number in candidates.get(index, ())]
                record("xyz-wing", f"The pivot and two pincers force candidate {number}.", eliminations=moves, involved={pivot, first, second})
    for pivot in bivalue:
        if find("xy-wing"):
            break
        x, y = sorted(candidates[pivot])
        first_pincers = [
            index for index in bivalue
            if index in peer_indices(pivot) and x in candidates[index] and y not in candidates[index]
        ]
        second_pincers = [
            index for index in bivalue
            if index in peer_indices(pivot) and y in candidates[index] and x not in candidates[index]
        ]
        for first in first_pincers:
            for second in second_pincers:
                if first == second or len(candidates[first] | candidates[second]) != 3:
                    continue
                shared = candidates[first] & candidates[second]
                if len(shared) != 1:
                    continue
                number = next(iter(shared))
                targets = peer_indices(first) & peer_indices(second)
                moves = [(index, number) for index in targets if number in candidates.get(index, ())]
                record("xy-wing", f"Two pincers linked by a bivalue pivot eliminate candidate {number}.", eliminations=moves, involved={pivot, first, second})
                if find("xy-wing"):
                    break
            if find("xy-wing"):
                break

    # W-Wing: matching bivalue cells are joined by a conjugate pair.
    for pair in combinations(bivalue, 2):
        first, second = pair
        if candidates[first] != candidates[second] or find("w-wing"):
            continue
        low_digit, high_digit = sorted(candidates[first])
        for bridge_digit in (low_digit, high_digit):
            other_digit = high_digit if bridge_digit == low_digit else low_digit
            for _, unit in units:
                bridge = [
                    index for index in unit
                    if bridge_digit in candidates.get(index, ())
                ]
                if len(bridge) != 2:
                    continue
                first_bridge, second_bridge = bridge
                if (
                    first_bridge in peer_indices(first)
                    and second_bridge in peer_indices(second)
                ) or (
                    second_bridge in peer_indices(first)
                    and first_bridge in peer_indices(second)
                ):
                    targets = peer_indices(first) & peer_indices(second)
                    moves = [
                        (index, other_digit) for index in targets
                        if other_digit in candidates.get(index, ())
                    ]
                    record(
                        "w-wing",
                        f"A conjugate link for {bridge_digit} connects the matching bivalue cells.",
                        eliminations=moves,
                        involved={first, second, first_bridge, second_bridge},
                    )

    # Alternating two-link patterns include skyscrapers, kites, and turbot fish.
    strong_links: dict[int, list[tuple[str, int, int]]] = {}
    for number in DIGITS:
        links = []
        for unit_name, unit in units:
            positions = [
                index for index in unit
                if number in candidates.get(index, ())
            ]
            if len(positions) == 2:
                links.append((unit_name.split()[0], positions[0], positions[1]))
        strong_links[number] = links
        for first_link, second_link in combinations(links, 2):
            if len({first_link[1], first_link[2], second_link[1], second_link[2]}) != 4:
                continue
            first_ends = {first_link[1], first_link[2]}
            second_ends = {second_link[1], second_link[2]}
            for bridge_first in first_ends:
                for bridge_second in second_ends:
                    if bridge_second not in peer_indices(bridge_first):
                        continue
                    endpoints = (first_ends - {bridge_first}) | (
                        second_ends - {bridge_second}
                    )
                    endpoint_first, endpoint_second = tuple(endpoints)
                    targets = peer_indices(endpoint_first) & peer_indices(endpoint_second)
                    moves = [
                        (index, number) for index in targets
                        if number in candidates.get(index, ())
                    ]
                    first_type, second_type = first_link[0], second_link[0]
                    if first_type == second_type:
                        technique_id = "skyscraper"
                    elif first_type != second_type and (
                        bridge_first // 27 == bridge_second // 27
                        and bridge_first % 9 // 3 == bridge_second % 9 // 3
                    ):
                        technique_id = "two-string-kite"
                    else:
                        technique_id = "turbot-fish"
                    record(
                        technique_id,
                        f"Two strong links for {number} are joined by a weak link.",
                        eliminations=moves,
                        involved={*first_ends, *second_ends},
                    )

    # A basic unique-rectangle type 1 pattern: three identical bivalue cells
    # and a fourth cell with an extra candidate.
    for row_first, row_second in combinations(range(9), 2):
        for column_first, column_second in combinations(range(9), 2):
            rectangle = [
                row_first * 9 + column_first,
                row_first * 9 + column_second,
                row_second * 9 + column_first,
                row_second * 9 + column_second,
            ]
            rectangle_boxes = {
                (index // 27, index % 9 // 3) for index in rectangle
            }
            if len(rectangle_boxes) != 2:
                continue
            solved = [
                index for index in rectangle
                if cells[index]["main"] is not None and not cells[index]["given"]
            ]
            empty = [index for index in rectangle if index in candidates]
            if len(solved) == 3 and len(empty) == 1 and not find("avoidable-rectangle"):
                pair_values = {cells[index]["main"] for index in solved}
                if len(pair_values) == 2:
                    first_value, second_value = sorted(pair_values)
                    for pattern in (
                        (first_value, second_value, second_value, first_value),
                        (second_value, first_value, first_value, second_value),
                    ):
                        if all(
                            cells[index]["main"] == pattern[position]
                            for position, index in enumerate(rectangle)
                            if index != empty[0]
                        ):
                            forced = pattern[rectangle.index(empty[0])]
                            record(
                                "avoidable-rectangle",
                                "Three solving numbers form a deadly rectangle pattern; the matching candidate is impossible.",
                                eliminations=[
                                    (empty[0], forced)
                                ] if forced in candidates[empty[0]] else [],
                                involved=set(rectangle),
                            )
                continue
            if any(index not in candidates for index in rectangle):
                continue
            for pair_cells in combinations(rectangle, 3):
                pair_values = candidates[pair_cells[0]]
                if len(pair_values) != 2 or any(
                    candidates[index] != pair_values for index in pair_cells[1:]
                ):
                    continue
                other = next(index for index in rectangle if index not in pair_cells)
                removals = [
                    (other, number)
                    for number in candidates[other] & pair_values
                ]
                record(
                    "unique-rectangle",
                    "Three corners form a deadly candidate pair; remove the pair from the fourth corner.",
                    eliminations=removals,
                    involved=set(rectangle),
                )
                if find("unique-rectangle"):
                    break
            if find("unique-rectangle"):
                break
        if find("unique-rectangle"):
            break

    # Build candidate implications (weak links and conjugate/bivalue strong
    # links) for cycles and alternating inference chains.
    implications: dict[tuple[int, int, bool], list[tuple[int, int, bool]]] = {}

    def add_implication(
        source: tuple[int, int, bool],
        target: tuple[int, int, bool],
    ) -> None:
        implications.setdefault(source, []).append(target)

    literals = [
        (index, number)
        for index, values in candidates.items()
        for number in values
    ]
    for (first_index, first_number), (second_index, second_number) in combinations(literals, 2):
        same_cell = first_index == second_index
        same_digit_peers = (
            first_number == second_number
            and second_index in peer_indices(first_index)
        )
        if same_cell or same_digit_peers:
            add_implication((first_index, first_number, True), (second_index, second_number, False))
            add_implication((second_index, second_number, True), (first_index, first_number, False))
    for index, values in candidates.items():
        if len(values) == 2:
            first_number, second_number = sorted(values)
            add_implication((index, first_number, False), (index, second_number, True))
            add_implication((index, second_number, False), (index, first_number, True))
    for number in DIGITS:
        for _, unit in units:
            positions = [
                index for index in unit
                if number in candidates.get(index, ())
            ]
            if len(positions) == 2:
                first_index, second_index = positions
                add_implication((first_index, number, False), (second_index, number, True))
                add_implication((second_index, number, False), (first_index, number, True))

    def implication_path(
        start: tuple[int, int, bool],
        target: tuple[int, int, bool],
    ) -> list[tuple[int, int, bool]] | None:
        parents: dict[
            tuple[int, int, bool],
            tuple[int, int, bool] | None,
        ] = {start: None}
        queue = [start]
        for node in queue:
            if node == target:
                path = []
                current: tuple[int, int, bool] | None = node
                while current is not None:
                    path.append(current)
                    current = parents[current]
                return list(reversed(path))
            for next_node in implications.get(node, ()):
                if next_node not in parents:
                    parents[next_node] = node
                    queue.append(next_node)
        return None

    def contains_empty_rectangle(
        path: list[tuple[int, int, bool]],
        number: int,
    ) -> set[int]:
        path_cells = {node[0] for node in path if node[1] == number}
        for box in boxes:
            box_candidates = {
                index for index in box
                if number in candidates.get(index, ())
            }
            if len(box_candidates) < 3:
                continue
            for row in {index // 9 for index in box}:
                for column in {index % 9 for index in box}:
                    intersection = row * 9 + column
                    row_arm = {
                        index for index in box_candidates
                        if index // 9 == row
                    }
                    column_arm = {
                        index for index in box_candidates
                        if index % 9 == column
                    }
                    if (
                        intersection not in box_candidates
                        and len(row_arm) >= 2
                        and len(column_arm) >= 2
                        and box_candidates <= row_arm | column_arm
                        and path_cells & row_arm
                        and path_cells & column_arm
                    ):
                        return box_candidates | path_cells
        return set()

    for index, number in literals:
        contradiction_path = implication_path(
            (index, number, True),
            (index, number, False),
        )
        if contradiction_path and len(contradiction_path) > 2:
            record(
                "aic",
                f"An alternating inference chain makes candidate {number} in cell {index + 1} contradictory.",
                eliminations=[(index, number)],
                involved={node[0] for node in contradiction_path},
            )
            if all(node[1] == number for node in contradiction_path):
                record(
                    "x-cycle",
                    f"An alternating single-digit cycle contradicts candidate {number}.",
                    eliminations=[(index, number)],
                    involved={node[0] for node in contradiction_path},
                )
                empty_rectangle_cells = contains_empty_rectangle(
                    contradiction_path,
                    number,
                )
                if empty_rectangle_cells:
                    record(
                        "empty-rectangle",
                        "An empty-rectangle candidate pattern links the row and column strong links.",
                        eliminations=[(index, number)],
                        involved=empty_rectangle_cells,
                    )
            if all(len(candidates[node[0]]) == 2 for node in contradiction_path):
                record(
                    "xy-cycle",
                    "An alternating cycle through bivalue cells contradicts this candidate.",
                    eliminations=[(index, number)],
                    involved={node[0] for node in contradiction_path},
                )
        forced_path = implication_path(
            (index, number, False),
            (index, number, True),
        )
        if forced_path and len(forced_path) > 2:
            record(
                "aic",
                f"An alternating inference chain forces candidate {number} in cell {index + 1}.",
                [(index, number)],
                involved={node[0] for node in forced_path},
            )
            if all(node[1] == number for node in forced_path):
                record(
                    "x-cycle",
                    f"An alternating single-digit cycle forces {number} in cell {index + 1}.",
                    [(index, number)],
                    involved={node[0] for node in forced_path},
                )
                empty_rectangle_cells = contains_empty_rectangle(forced_path, number)
                if empty_rectangle_cells:
                    record(
                        "empty-rectangle",
                        "An empty-rectangle candidate pattern links the row and column strong links.",
                        [(index, number)],
                        involved=empty_rectangle_cells,
                    )
            if all(len(candidates[node[0]]) == 2 for node in forced_path):
                record(
                    "xy-cycle",
                    "An alternating cycle through bivalue cells forces this candidate.",
                    [(index, number)],
                    involved={node[0] for node in forced_path},
                )

    def implication_closure(
        start: tuple[int, int, bool],
    ) -> set[tuple[int, int, bool]]:
        reached = {start}
        queue = [start]
        for node in queue:
            for next_node in implications.get(node, ()):
                if next_node not in reached:
                    reached.add(next_node)
                    queue.append(next_node)
        return reached

    for index in bivalue:
        first_number, second_number = sorted(candidates[index])
        first_consequences = implication_closure((index, first_number, True))
        second_consequences = implication_closure((index, second_number, True))
        for target_index, number, is_true in first_consequences & second_consequences:
            if target_index == index and number in candidates[index]:
                continue
            move = [(target_index, number)]
            record(
                "forcing-chains",
                "Both candidates in a bivalue cell force the same consequence.",
                move if is_true else [],
                [] if is_true else move,
                involved={
                    node[0]
                    for node in first_consequences | second_consequences
                },
            )

    # BUG+1: all unsolved cells are bivalue except one trivalue cell.
    if not find("bug"):
        unsolved = list(candidates)
        tri = [index for index in unsolved if len(candidates[index]) == 3]
        if len(tri) == 1 and all(len(candidates[index]) == 2 for index in unsolved if index != tri[0]):
            index = tri[0]
            for number in candidates[index]:
                count = sum(number in candidates.get(other, ()) for other in rows[index // 9])
                count += sum(number in candidates.get(other, ()) for other in columns[index % 9])
                count += sum(number in candidates.get(other, ()) for other in next(box for box in boxes if index in box))
                if count % 2 == 1:
                    record("bug", f"BUG+1 identifies {number} as the value for the trivalue cell.", [(index, number)])

    # Sue de Coq combines an almost-almost-locked intersection with two
    # disjoint ALS "hooks" from the crossing line and box.
    for box in boxes:
        box_set = set(box)
        for line_name, line in row_units + column_units:
            intersection = box_set & set(line)
            if len(intersection) != 3:
                continue
            line_cells = [
                index for index in line
                if index not in box_set and index in candidates
            ]
            box_cells = [
                index for index in box
                if index not in intersection and index in candidates
            ]
            open_intersection = [
                index for index in intersection if index in candidates
            ]
            for size in (2, 3):
                for core in combinations(open_intersection, size):
                    core_digits = set().union(*(candidates[index] for index in core))
                    if len(core_digits) < size + 2:
                        continue

                    def hooks(
                        indexes: list[int],
                    ) -> list[tuple[tuple[int, ...], set[int]]]:
                        matches = []
                        for hook_size in range(1, min(3, len(indexes)) + 1):
                            for hook in combinations(indexes, hook_size):
                                digits = set().union(
                                    *(candidates[index] for index in hook)
                                )
                                if (
                                    len(digits) == hook_size + 1
                                    and digits <= core_digits
                                ):
                                    matches.append((hook, digits))
                        return matches

                    for line_hook, line_digits in hooks(line_cells):
                        for box_hook, box_digits in hooks(box_cells):
                            if (
                                line_digits & box_digits
                                or line_digits | box_digits != core_digits
                                or len(core) + len(line_hook) + len(box_hook)
                                != len(core_digits)
                            ):
                                continue
                            line_removals = [
                                (index, number)
                                for index in line
                                if index not in set(core) | set(line_hook)
                                for number in candidates.get(index, set()) & line_digits
                            ]
                            box_removals = [
                                (index, number)
                                for index in box
                                if index not in set(core) | set(box_hook)
                                for number in candidates.get(index, set()) & box_digits
                            ]
                            record(
                                "sue-de-coq",
                                f"Sue de Coq locks {len(core_digits)} candidates across {line_name} and its box.",
                                eliminations=line_removals + box_removals,
                                involved=set(core) | set(line_hook) | set(box_hook),
                            )

    # Almost-locked sets (ALS) are small cell groups with one more candidate
    # than cells. Their restricted links support ALS-XZ and ALS-XY-Wing.
    als_sets: list[tuple[frozenset[int], frozenset[int]]] = []
    if len(candidates) <= 60:
        seen_als: set[tuple[int, ...]] = set()
        for _, unit in units:
            open_cells = [index for index in unit if index in candidates]
            for size in range(1, min(3, len(open_cells)) + 1):
                    for selected in combinations(open_cells, size):
                        combined = set().union(*(candidates[index] for index in selected))
                        if len(combined) != size + 1 or selected in seen_als:
                            continue
                        seen_als.add(selected)
                        als_sets.append((frozenset(selected), frozenset(combined)))

        def als_digit_cells(
            als: frozenset[int],
            number: int,
        ) -> set[int]:
            return {index for index in als if number in candidates[index]}

        restricted_links = []
        for first_index, (first_cells, first_digits) in enumerate(als_sets):
            for second_index in range(first_index + 1, len(als_sets)):
                    second_cells, second_digits = als_sets[second_index]
                    if first_cells & second_cells:
                        continue
                    shared_digits = first_digits & second_digits
                    for restricted_digit in shared_digits:
                        first_positions = als_digit_cells(first_cells, restricted_digit)
                        second_positions = als_digit_cells(second_cells, restricted_digit)
                        if first_positions and second_positions and all(
                            second in peer_indices(first)
                            for first in first_positions
                            for second in second_positions
                        ):
                            restricted_links.append(
                                (first_index, second_index, restricted_digit)
                            )
                            for number in shared_digits - {restricted_digit}:
                                first_number_cells = als_digit_cells(first_cells, number)
                                second_number_cells = als_digit_cells(second_cells, number)
                                moves = [
                                    (target, number)
                                    for target in candidates
                                    if target not in first_cells | second_cells
                                    and number in candidates[target]
                                    and all(
                                        source in peer_indices(target)
                                        for source in first_number_cells | second_number_cells
                                    )
                                ]
                                record(
                                    "als-xz",
                                    f"ALS-XZ uses restricted candidate {restricted_digit} to eliminate {number}.",
                                    eliminations=moves,
                                    involved=set(first_cells | second_cells),
                                )

        if not find("als-xy-wing"):
            links_by_set: dict[int, list[tuple[int, int]]] = {}
            for first_set, second_set, restricted_digit in restricted_links:
                    links_by_set.setdefault(first_set, []).append(
                        (second_set, restricted_digit)
                    )
                    links_by_set.setdefault(second_set, []).append(
                        (first_set, restricted_digit)
                    )
            for middle_set, first_neighbors in links_by_set.items():
                    for first_set, first_link in first_neighbors:
                        first_cells, first_digits = als_sets[first_set]
                        middle_cells, _ = als_sets[middle_set]
                        for final_set, second_link in links_by_set[middle_set]:
                            if (
                                final_set in {first_set, middle_set}
                                or first_link == second_link
                            ):
                                continue
                            final_cells, final_digits = als_sets[final_set]
                            if (
                                first_cells & middle_cells
                                or middle_cells & final_cells
                                or first_cells & final_cells
                            ):
                                continue
                            for number in (first_digits & final_digits) - {
                                first_link,
                                second_link,
                            }:
                                first_number_cells = als_digit_cells(first_cells, number)
                                final_number_cells = als_digit_cells(final_cells, number)
                                moves = [
                                    (target, number)
                                    for target in candidates
                                    if target not in first_cells | middle_cells | final_cells
                                    and number in candidates[target]
                                    and all(
                                        source in peer_indices(target)
                                        for source in first_number_cells | final_number_cells
                                    )
                                ]
                                record(
                                    "als-xy-wing",
                                    f"Three ALS groups linked by {first_link} and {second_link} eliminate {number}.",
                                    eliminations=moves,
                                    involved=set(first_cells | middle_cells | final_cells),
                                )

        if not find("death-blossom"):
            for stem, stem_digits in candidates.items():
                if len(stem_digits) not in {2, 3}:
                    continue
                branch_options = []
                for stem_digit in sorted(stem_digits):
                    options = []
                    for als_cells, als_digits in als_sets:
                        if stem in als_cells or stem_digit not in als_digits:
                                continue
                        digit_cells = als_digit_cells(als_cells, stem_digit)
                        if digit_cells and all(
                                index in peer_indices(stem) for index in digit_cells
                        ):
                                options.append((als_cells, als_digits))
                    if not options:
                        branch_options = []
                        break
                    branch_options.append(options[:8])
                for branches in product(*branch_options) if branch_options else ():
                    branch_cells = [branch[0] for branch in branches]
                    if any(
                        branch_cells[first] & branch_cells[second]
                        for first, second in combinations(range(len(branches)), 2)
                    ):
                        continue
                    shared_digits = set.intersection(
                        *(set(branch[1]) for branch in branches)
                    ) - stem_digits
                    for number in shared_digits:
                        source_cells = set().union(
                                *(als_digit_cells(branch[0], number) for branch in branches)
                        )
                        moves = [
                                (target, number)
                                for target in candidates
                                if target not in set().union(*branch_cells)
                                and target != stem
                                and number in candidates[target]
                                and all(source in peer_indices(target) for source in source_cells)
                        ]
                        record(
                                "death-blossom",
                                f"Each stem candidate links to an ALS branch, eliminating {number}.",
                                eliminations=moves,
                                involved={stem, *set().union(*branch_cells)},
                        )

    # Per-digit templates: enumerate placements respecting every row, column,
    # and box, then remove candidates absent from all valid templates.
    if len(candidates) <= 60 and not find("template"):
        for number in DIGITS:
            row_options = []
            for row, unit in enumerate(rows):
                    fixed = [
                        index for index in unit
                        if cells[index]["main"] == number
                    ]
                    row_options.append(
                        fixed
                        if fixed
                        else [
                            index for index in unit
                            if number in candidates.get(index, ())
                        ]
                    )
            if any(not options for options in row_options):
                    continue
            row_order = sorted(range(9), key=lambda row: len(row_options[row]))
            supported: set[int] = set()

            def visit_template(
                    offset: int,
                    used_columns: set[int],
                    used_boxes: set[int],
                    chosen: list[int],
            ) -> None:
                    if offset == len(row_order):
                        supported.update(chosen)
                        return
                    row = row_order[offset]
                    for index in row_options[row]:
                        column = index % 9
                        box = (index // 27) * 3 + column // 3
                        if column in used_columns or box in used_boxes:
                            continue
                        visit_template(
                            offset + 1,
                            used_columns | {column},
                            used_boxes | {box},
                            chosen + [index],
                        )

            visit_template(0, set(), set(), [])
            if not supported:
                continue
            removals = [
                (index, number)
                for index in candidates
                if number in candidates[index] and index not in supported
            ]
            record(
                "template",
                f"No valid placement template for {number} includes the eliminated candidate(s).",
                eliminations=removals,
            )
            if find("template"):
                break

    # Search-based solving: trial candidates that lead to a contradiction,
    # and a bounded solution search for the explicit search techniques.
    def solve(
        values: list[int | None],
        limit: int = 2,
        node_limit: int = 400,
    ) -> tuple[list[list[int]], bool]:
        solutions: list[list[int]] = []
        visited_nodes = 0
        search_exhausted = False

        def visit(board: list[int | None]) -> None:
            nonlocal visited_nodes, search_exhausted
            visited_nodes += 1
            if visited_nodes > node_limit:
                search_exhausted = True
                return
            if len(solutions) >= limit:
                return
            for index, value in enumerate(board):
                if value is not None and any(
                    board[peer] == value for peer in peer_indices(index)
                ):
                    return
            best_index = -1
            best_values: set[int] | None = None
            for index, value in enumerate(board):
                if value is not None:
                    continue
                available = DIGITS - {
                    board[peer] for peer in peer_indices(index) if board[peer] is not None
                }
                if not available:
                    return
                if best_values is None or len(available) < len(best_values):
                    best_index, best_values = index, available
                    if len(best_values) == 1:
                        break
            if best_index == -1:
                solutions.append([int(value) for value in board])
                return
            for number in sorted(best_values or ()):
                board[best_index] = number
                visit(board)
                board[best_index] = None
                if len(solutions) >= limit:
                    return

        visit(values[:])
        return solutions, not search_exhausted and len(solutions) < limit

    board = [cell["main"] for cell in cells]
    has_conflicts = any(
        board[index] is not None
        and any(board[peer] == board[index] for peer in peer_indices(index))
        for index in range(CELL_COUNT)
    )
    search_allowed = len(candidates) <= 55
    if search_allowed and not has_conflicts and not find("nishio"):
        for index, values in candidates.items():
            for number in sorted(values):
                trial = board[:]
                trial[index] = number
                trial_solutions, exhaustive = solve(trial, 1, 120)
                if exhaustive and not trial_solutions:
                    record("nishio", f"Assuming {number} in cell {index + 1} causes a contradiction.", eliminations=[(index, number)])
                    break
            if find("nishio"):
                break
    if search_allowed and not has_conflicts:
        solutions, search_complete = solve(board, 2)
        if candidates and search_complete and len(solutions) == 1:
            index = min(candidates, key=lambda item: len(candidates[item]))
            number = solutions[0][index]
            if not find("backtracking"):
                record("backtracking", f"Backtracking finds {number} in cell {index + 1}.", [(index, number)])
            if not find("brute-force"):
                record("brute-force", f"Brute force finds {number} in cell {index + 1}.", [(index, number)])

    # Return every technique in the catalogue, including those not currently
    # applicable, so the selector has a stable backend contract.
    return [
        {
            **technique,
            "available": technique["id"] in results,
            "finding": results.get(technique["id"]),
        }
        for technique in TECHNIQUES
    ]


def analyze_state(
    state: dict[str, Any], include_techniques: bool = True
) -> dict[str, Any]:
    """Derive helper candidates, blink reasons, causes, and conflicts."""
    cells = copy.deepcopy(state["cells"])
    conflicts: set[int] = set()

    # Keep unit names with indexes so hidden-single reasons can identify the unit.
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
    # Mark every cell containing a duplicate without rejecting the board.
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
    blinking_helper_causes: list[dict[int, set[int]]] = [
        {} for _ in range(CELL_COUNT)
    ]
    # Candidates are the digits not already present among a cell's peers.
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
                # Other digits in peer cells eliminate every alternative here.
                blinking_helper_causes[index].setdefault(number, set()).update(
                    peer
                    for peer in peer_indices(index)
                    if cells[peer]["main"] is not None
                    and cells[peer]["main"] != number
                )
        cell["helpers"] = helpers
        cell["conflict"] = index in conflicts

    if state["mode"] == "solving":
        # A digit with one candidate position in a unit is a hidden single.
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
                    blockers = blinking_helper_causes[index].setdefault(
                        number, set()
                    )
                    # Same-digit peers eliminate this candidate from other cells
                    # in the unit, leaving this cell as its only location.
                    for other_index in unit:
                        if (
                            other_index == index
                            or cells[other_index]["main"] is not None
                            or number in cells[other_index]["helpers"]
                        ):
                            continue
                        blockers.update(
                            peer
                            for peer in peer_indices(other_index)
                            if cells[peer]["main"] == number
                        )

    for index, cell in enumerate(cells):
        cell["blinking_helpers"] = sorted(blinking_helpers[index])
        cell["blinking_helper_reasons"] = blinking_helper_reasons[index]
        cell["blinking_helper_causes"] = {
            number: sorted(causes)
            for number, causes in blinking_helper_causes[index].items()
        }

    tactics = [
        {
            **technique,
            "available": False,
            "finding": None,
        }
        for technique in TECHNIQUES
    ]
    if include_techniques and state["mode"] == "solving":
        tactics = technique_findings(cells, units)
    return {
        "mode": state["mode"],
        "cells": cells,
        "techniques": tactics,
        "can_undo": False,
        "can_redo": False,
    }


class PuzzleStore:
    """Own puzzle state, persistence, history, and session-local edit timelines."""

    def __init__(self, path: Path):
        """Load persisted data or initialize a new puzzle store."""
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
        """Read and validate the current puzzle and its saved history."""
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self.state = validate_state(data["state"])
            history = data.get("history", [])
            if not isinstance(history, list):
                raise ValueError("Saved history must be a list.")
            loaded_history = [
                {
                    "id": str(entry["id"]),
                    "state": validate_state(entry["state"]),
                }
                for entry in history
            ]
        except (OSError, KeyError, TypeError, json.JSONDecodeError) as error:
            raise ValueError(f"Could not read saved puzzle data: {error}") from error
        self.history = self._deduplicate_history(loaded_history)
        if len(self.history) != len(loaded_history):
            self._save()

    def _save(self) -> None:
        """Atomically persist current puzzle data and history as JSON."""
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

    def get_state(self, include_techniques: bool = True) -> dict[str, Any]:
        """Return calculated board state plus undo, redo, and checkpoint metadata."""
        with self.lock:
            result = analyze_state(self.state, include_techniques)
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
        """Return saved history summaries, with the newest entry first."""
        with self.lock:
            return [
                {
                    "id": entry["id"],
                    "given_count": sum(
                        cell["given"] for cell in entry["state"]["cells"]
                    ),
                    "givens": [
                        cell["main"] if cell["given"] else None
                        for cell in entry["state"]["cells"]
                    ],
                }
                for entry in reversed(self.history)
            ]

    @staticmethod
    def _given_signature(state: dict[str, Any]) -> tuple[int | None, ...]:
        """Identify a puzzle by the value and position of each given number."""
        return tuple(
            cell["main"] if cell["given"] else None for cell in state["cells"]
        )

    @classmethod
    def _deduplicate_history(
        cls, history: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        """Keep the newest snapshot for each distinct arrangement of givens."""
        seen: set[tuple[int | None, ...]] = set()
        unique_history = []
        for entry in reversed(history):
            signature = cls._given_signature(entry["state"])
            if signature not in seen:
                seen.add(signature)
                unique_history.append(entry)
        unique_history.reverse()
        return unique_history

    def _cell_index(self, value: Any) -> int:
        """Validate and return a zero-based board cell index."""
        if type(value) is not int or not 0 <= value < CELL_COUNT:
            raise ValueError("Cell index must be between 0 and 80.")
        return value

    def set_main(self, index: Any, number: Any) -> None:
        """Set, replace, or remove a main number and record solving edits."""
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
                # Editing after undo creates a new timeline branch.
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

    def import_puzzle_string(self, value: Any) -> None:
        """Load an 81-character row-major Sudoku string into a blank board."""
        if not isinstance(value, str):
            raise ValueError("Enter a Sudoku string containing 81 cells.")
        normalized = "".join(value.split())
        if len(normalized) != CELL_COUNT:
            raise ValueError("A Sudoku string must contain exactly 81 cells.")
        if any(character not in "0123456789." for character in normalized):
            raise ValueError("Use digits 1-9 and 0 or . for empty cells.")

        with self.lock:
            if self.state["mode"] != "data_entry":
                raise ValueError(
                    "A Sudoku string can only be imported in data-entry mode."
                )
            if any(cell["main"] is not None for cell in self.state["cells"]):
                raise ValueError(
                    "A Sudoku string can only be imported into an empty board."
                )

            self.state["cells"] = [
                {
                    "main": int(character) if character in "123456789" else None,
                    "given": character in "123456789",
                    "free": [],
                }
                for character in normalized
            ]
            self._reset_session_edits()
            self._save()

    def mark_checkpoint(self, index: Any) -> None:
        """Bookmark the selected cell and current solving-edit cursor."""
        with self.lock:
            checkpoint = {
                "number": self.next_checkpoint_number,
                "index": self._cell_index(index),
                "cursor": self.edit_cursor,
            }
            self.checkpoints.append(checkpoint)
            self.next_checkpoint_number += 1

    def restore_checkpoint(self) -> int:
        """Restore the latest checkpoint and return its cell index for focus."""
        with self.lock:
            if not self.checkpoints:
                raise ValueError("There is no checkpoint to restore.")

            checkpoint = self.checkpoints[-1]
            target_cursor = checkpoint["cursor"]
            # Move the cursor in either direction to reach the saved position.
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
        """Apply one edit-log entry's before or after main-number values."""
        cell = self.state["cells"][edit["index"]]
        cell["main"] = edit[value_key]["main"]
        cell["given"] = edit[value_key]["given"]

    def toggle_free(self, index: Any, number: Any) -> None:
        """Add or remove a user-controlled candidate in a solving cell."""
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
        """Clear free numbers in one cell, or across the entire board."""
        with self.lock:
            if index is None:
                for cell in self.state["cells"]:
                    cell["free"] = []
            else:
                self.state["cells"][self._cell_index(index)]["free"] = []
            self._save()

    def start_solving(self) -> None:
        """Switch modes, save a unique given puzzle, and reset edit tracking."""
        with self.lock:
            if self.state["mode"] != "data_entry":
                raise ValueError("The puzzle is already in solving mode.")
            signature = self._given_signature(self.state)
            self.state["mode"] = "solving"
            if all(
                self._given_signature(entry["state"]) != signature
                for entry in self.history
            ):
                created_at = datetime.now(timezone.utc)
                timestamp = created_at.isoformat(timespec="microseconds")
                existing_ids = {entry["id"] for entry in self.history}
                # Advance by a microsecond if two starts share the same timestamp.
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
        """Remove solving numbers while preserving givens and free-number notes."""
        with self.lock:
            for cell in self.state["cells"]:
                if not cell["given"]:
                    cell["main"] = None
            self.state["mode"] = "data_entry"
            self._reset_session_edits()
            self._save()

    def new_puzzle(self) -> None:
        """Replace the current board with a clean data-entry puzzle."""
        with self.lock:
            self.state = empty_state()
            self._reset_session_edits()
            self._save()

    def load_history(self, entry_id: Any) -> None:
        """Load a saved puzzle snapshot and reset session-only edit history."""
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
        """Clear undo, redo, and checkpoint state for the current attempt."""
        self.edit_log.clear()
        self.edit_cursor = 0
        self.checkpoints.clear()
        self.next_checkpoint_number = 1

    def _renumber_checkpoints(self) -> None:
        """Compact active checkpoint numbers and update the next number."""
        for number, checkpoint in enumerate(self.checkpoints, start=1):
            checkpoint["number"] = number
        self.next_checkpoint_number = len(self.checkpoints) + 1

    def undo(self) -> None:
        """Apply the previous solving edit and move the timeline cursor backward."""
        with self.lock:
            if self.edit_cursor == 0:
                raise ValueError("There is no main-number edit to undo.")
            self.edit_cursor -= 1
            self._apply_edit(self.edit_log[self.edit_cursor], "before")
            self._save()

    def redo(self) -> None:
        """Reapply the next solving edit and move the timeline cursor forward."""
        with self.lock:
            if self.edit_cursor >= len(self.edit_log):
                raise ValueError("There is no main-number edit to redo.")
            self._apply_edit(self.edit_log[self.edit_cursor], "after")
            self.edit_cursor += 1
            self._save()


class CGIPuzzleStore(PuzzleStore):
    """SQLite-backed private puzzle state for one CGI workspace and session."""

    def __init__(
        self,
        path: Path,
        workspace_id: str,
        session_id: str,
        write_transaction: bool = True,
    ):
        self.path = path
        self.workspace_id = workspace_id
        self.session_id = session_id
        self._write_transaction = write_transaction
        self.lock = threading.RLock()
        self._connection = None
        self._transaction_open = False
        self.edit_log = []
        self.edit_cursor = 0
        self.checkpoints = []
        self.next_checkpoint_number = 1
        self.history = []
        self.state = empty_state()

        self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        connection.execute("PRAGMA busy_timeout = 10000")
        connection.execute(
            "CREATE TABLE IF NOT EXISTS puzzle_stores ("
            "workspace_id TEXT PRIMARY KEY, state_json TEXT NOT NULL, "
            "history_json TEXT NOT NULL, updated_at TEXT NOT NULL)"
        )
        connection.execute(
            "CREATE TABLE IF NOT EXISTS browser_sessions ("
            "session_id TEXT PRIMARY KEY, workspace_id TEXT NOT NULL, "
            "edit_log_json TEXT NOT NULL, edit_cursor INTEGER NOT NULL, "
            "checkpoints_json TEXT NOT NULL, next_checkpoint_number INTEGER NOT NULL, "
            "updated_at TEXT NOT NULL)"
        )
        connection.execute(
            "CREATE TABLE IF NOT EXISTS puzzle_attempts ("
            "id TEXT PRIMARY KEY, workspace_id TEXT NOT NULL, started_at REAL NOT NULL, "
            "solved_at REAL, givens_signature TEXT NOT NULL)"
        )
        connection.execute(
            "CREATE TABLE IF NOT EXISTS puzzle_events ("
            "id INTEGER PRIMARY KEY, workspace_id TEXT NOT NULL, event_type TEXT NOT NULL, "
            "event_key TEXT NOT NULL, created_at REAL NOT NULL, "
            "UNIQUE(workspace_id, event_type, event_key))"
        )
        connection.execute(
            "CREATE TABLE IF NOT EXISTS active_attempts ("
            "workspace_id TEXT PRIMARY KEY, attempt_id TEXT NOT NULL)"
        )
        connection.execute("BEGIN IMMEDIATE" if write_transaction else "BEGIN")
        self._connection = connection
        self._transaction_open = True
        try:
            if write_transaction:
                expired_before = (
                    datetime.now(timezone.utc) - timedelta(days=45)
                ).isoformat(timespec="seconds")
                connection.execute(
                    "DELETE FROM browser_sessions WHERE updated_at < ?",
                    (expired_before,),
                )
            self._load_sqlite()
        except Exception:
            self.close(commit=False)
            raise

    def _load_sqlite(self) -> None:
        puzzle = self._connection.execute(
            "SELECT state_json, history_json FROM puzzle_stores WHERE workspace_id = ?",
            (self.workspace_id,),
        ).fetchone()
        if puzzle:
            self.state = validate_state(json.loads(puzzle[0]))
            history = json.loads(puzzle[1])
            if not isinstance(history, list):
                raise ValueError("Saved history must be a list.")
            loaded_history = [
                {"id": str(entry["id"]), "state": validate_state(entry["state"])}
                for entry in history
            ]
            self.history = self._deduplicate_history(loaded_history)

        session = self._connection.execute(
            "SELECT workspace_id, edit_log_json, edit_cursor, checkpoints_json, "
            "next_checkpoint_number FROM browser_sessions WHERE session_id = ?",
            (self.session_id,),
        ).fetchone()
        if session and session[0] == self.workspace_id:
            self.edit_log = json.loads(session[1])
            self.edit_cursor = session[2]
            self.checkpoints = json.loads(session[3])
            self.next_checkpoint_number = session[4]
            if (
                not isinstance(self.edit_log, list)
                or type(self.edit_cursor) is not int
                or not 0 <= self.edit_cursor <= len(self.edit_log)
                or not isinstance(self.checkpoints, list)
                or type(self.next_checkpoint_number) is not int
            ):
                self._reset_session_edits()
        else:
            self._reset_session_edits()

    def _save(self) -> None:
        """Save this workspace and its current browser-session timeline."""
        if not self._transaction_open:
            raise RuntimeError("The CGI puzzle store transaction is closed.")
        updated_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        self._connection.execute(
            "INSERT INTO puzzle_stores (workspace_id, state_json, history_json, updated_at) "
            "VALUES (?, ?, ?, ?) ON CONFLICT(workspace_id) DO UPDATE SET "
            "state_json=excluded.state_json, history_json=excluded.history_json, "
            "updated_at=excluded.updated_at",
            (
                self.workspace_id,
                json.dumps(self.state, separators=(",", ":")),
                json.dumps(self.history, separators=(",", ":")),
                updated_at,
            ),
        )
        self._connection.execute(
            "INSERT INTO browser_sessions (session_id, workspace_id, edit_log_json, "
            "edit_cursor, checkpoints_json, next_checkpoint_number, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT(session_id) DO UPDATE SET "
            "workspace_id=excluded.workspace_id, edit_log_json=excluded.edit_log_json, "
            "edit_cursor=excluded.edit_cursor, checkpoints_json=excluded.checkpoints_json, "
            "next_checkpoint_number=excluded.next_checkpoint_number, updated_at=excluded.updated_at",
            (
                self.session_id,
                self.workspace_id,
                json.dumps(self.edit_log, separators=(",", ":")),
                self.edit_cursor,
                json.dumps(self.checkpoints, separators=(",", ":")),
                self.next_checkpoint_number,
                updated_at,
            ),
        )

    def mark_checkpoint(self, index: Any) -> None:
        """Persist checkpoint metadata across separate CGI requests."""
        super().mark_checkpoint(index)
        with self.lock:
            self._save()

    def start_solving(self) -> None:
        """Record a distinct entered puzzle and a new solving attempt."""
        with self.lock:
            signature = self._given_signature(self.state)
            signature_key = json.dumps(signature, separators=(",", ":"))
            signature_hash = hashlib.sha256(
                signature_key.encode("utf-8")
            ).hexdigest()
            is_new_puzzle = all(
                self._given_signature(entry["state"]) != signature
                for entry in self.history
            )
            super().start_solving()
            stamp = datetime.now(timezone.utc).timestamp()
            if is_new_puzzle:
                self._connection.execute(
                    "INSERT OR IGNORE INTO puzzle_events(workspace_id,event_type,event_key,created_at) "
                    "VALUES(?,'puzzle_entered',?,?)",
                    (self.workspace_id, signature_hash, stamp),
                )
            attempt_id = secrets.token_urlsafe(18)
            self._connection.execute(
                "INSERT INTO puzzle_attempts(id,workspace_id,started_at,givens_signature) VALUES(?,?,?,?)",
                (attempt_id, self.workspace_id, stamp, signature_hash),
            )
            self._connection.execute(
                "INSERT INTO puzzle_events(workspace_id,event_type,event_key,created_at) "
                "VALUES(?,'attempt_started',?,?)",
                (self.workspace_id, attempt_id, stamp),
            )
            self._connection.execute(
                "INSERT INTO active_attempts(workspace_id,attempt_id) VALUES(?,?) "
                "ON CONFLICT(workspace_id) DO UPDATE SET attempt_id=excluded.attempt_id",
                (self.workspace_id, attempt_id),
            )

    def set_main(self, index: Any, number: Any) -> None:
        """Record the first valid completion of the active CGI attempt."""
        with self.lock:
            super().set_main(index, number)
            if self.state["mode"] != "solving" or any(
                cell["main"] is None for cell in self.state["cells"]
            ):
                return
            analysis = analyze_state(self.state, include_techniques=False)
            if any(cell["conflict"] for cell in analysis["cells"]):
                return
            active = self._connection.execute(
                "SELECT attempt_id FROM active_attempts WHERE workspace_id=?",
                (self.workspace_id,),
            ).fetchone()
            if not active:
                return
            stamp = datetime.now(timezone.utc).timestamp()
            changed = self._connection.execute(
                "UPDATE puzzle_attempts SET solved_at=? WHERE id=? AND solved_at IS NULL",
                (stamp, active[0]),
            ).rowcount
            if changed:
                self._connection.execute(
                    "INSERT OR IGNORE INTO puzzle_events(workspace_id,event_type,event_key,created_at) "
                    "VALUES(?,'puzzle_solved',?,?)",
                    (self.workspace_id, active[0], stamp),
                )

    def close(self, commit: bool = True) -> None:
        """Finish the request transaction and close its SQLite connection."""
        if self._connection is None:
            return
        try:
            if self._transaction_open:
                if commit:
                    if self._write_transaction:
                        self._save()
                    self._connection.commit()
                else:
                    self._connection.rollback()
        finally:
            self._transaction_open = False
            self._connection.close()
            self._connection = None


class SudokuRequestHandler(BaseHTTPRequestHandler):
    """Serve the web assets and JSON API for one shared puzzle store."""

    store: PuzzleStore

    def do_GET(self) -> None:
        """Route asset, current-state, and saved-history requests."""
        request = urlparse(self.path)
        path = request.path
        if path == "/api/state":
            include_techniques = (
                parse_qs(request.query).get("include_techniques") == ["1"]
            )
            self._send_json(
                200, self.store.get_state(include_techniques=include_techniques)
            )
        elif path == "/api/history":
            self._send_json(200, {"history": self.store.get_history()})
        elif path in {"/", "/index.html"}:
            self._send_file("index.html", "text/html; charset=utf-8")
        elif path == "/app.js":
            self._send_file("app.js", "text/javascript; charset=utf-8")
        elif path == "/styles.css":
            self._send_file("styles.css", "text/css; charset=utf-8")
        elif path == "/gear.svg":
            self._send_file("gear.svg", "image/svg+xml")
        else:
            self._send_json(404, {"error": "Not found."})

    def do_POST(self) -> None:
        """Validate an action request, apply it, and return the updated state."""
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
            include_techniques = payload.get("include_techniques", False)
            if type(include_techniques) is not bool:
                raise ValueError("include_techniques must be a boolean.")
            restored_checkpoint_index = self._perform_action(payload)
            result = {
                "state": self.store.get_state(
                    include_techniques=include_techniques
                )
            }
            if restored_checkpoint_index is not None:
                result["restored_checkpoint_index"] = restored_checkpoint_index
            self._send_json(200, result)
        except UnicodeDecodeError:
            self._send_json(400, {"error": "Request body must be valid UTF-8 JSON."})
        except ValueError as error:
            self._send_json(400, {"error": str(error)})
        except OSError:
            logging.exception("Could not save Sudoku state")
            self._send_json(500, {"error": "Could not save puzzle data to disk."})

    def _perform_action(self, payload: dict[str, Any]) -> int | None:
        """Dispatch a validated action name to the corresponding store method."""
        return perform_action(self.store, payload)

    def _send_file(self, name: str, content_type: str) -> None:
        """Serve a named web asset with its content type and safe response headers."""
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
        """Serialize a JSON response and disable client-side caching."""
        body = json.dumps(data, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: Any) -> None:
        """Send standard HTTP request logs through the application logger."""
        logging.info("%s - %s", self.address_string(), format % args)


def perform_action(store: PuzzleStore, payload: dict[str, Any]) -> int | None:
    """Apply one validated action to either the standalone or CGI store."""
    action = payload["action"]
    if action == "set_main":
        store.set_main(payload.get("index"), payload.get("number"))
    elif action == "import_puzzle_string":
        store.import_puzzle_string(payload.get("value"))
    elif action == "toggle_free":
        store.toggle_free(payload.get("index"), payload.get("number"))
    elif action == "clear_free":
        if "index" not in payload:
            raise ValueError("A cell index is required to clear cell notes.")
        store.clear_free(payload.get("index"))
    elif action == "clear_all_free":
        store.clear_free()
    elif action == "start_solving":
        store.start_solving()
    elif action == "clear_attempt":
        store.clear_attempt()
    elif action == "new_puzzle":
        store.new_puzzle()
    elif action == "load_history":
        store.load_history(payload.get("id"))
    elif action == "undo":
        store.undo()
    elif action == "redo":
        store.redo()
    elif action == "mark_checkpoint":
        store.mark_checkpoint(payload.get("index"))
    elif action == "restore_checkpoint":
        return store.restore_checkpoint()
    else:
        raise ValueError("Unknown action.")
    return None


def main() -> None:
    """Parse server options, construct the store, and run the HTTP server."""
    parser = argparse.ArgumentParser(description="Run the Sudoku Helper.")
    parser.add_argument("--host", default="127.0.0.1", help="Interface to bind to.")
    parser.add_argument("--port", type=int, default=8000, help="Port to listen on.")
    parser.add_argument(
        "--data",
        type=Path,
        default=RUNTIME_ROOT / ".sudoku_data.json",
        help="Path for persisted puzzle and history data.",
    )
    args = parser.parse_args()
    store = PuzzleStore(args.data)

    # Bind the store to this server's handler class.
    class Handler(SudokuRequestHandler):
        """Associate this process's puzzle store with incoming requests."""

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
