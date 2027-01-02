import copy
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "python"))

from app import (
    TECHNIQUES,
    PuzzleStore,
    analyze_state,
    empty_state,
    peer_indices,
    technique_findings,
)


class PuzzleStoreTests(unittest.TestCase):
    """Verify edits, persistence, history, undo/redo, and checkpoint behavior."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.data_path = Path(self.temp_dir.name) / "puzzle.json"
        self.store = PuzzleStore(self.data_path)

    def test_helpers_and_conflicts_are_calculated_without_rejecting_board(self):
        self.store.set_main(0, 5)
        self.store.set_main(1, 5)
        self.store.start_solving()

        state = self.store.get_state()

        self.assertTrue(state["cells"][0]["conflict"])
        self.assertTrue(state["cells"][1]["conflict"])
        self.assertNotIn(5, state["cells"][2]["helpers"])
        self.assertEqual(state["cells"][2]["helpers"], list(range(1, 5)) + list(range(6, 10)))

    def test_undo_redo_restores_add_change_and_remove_and_new_edit_discards_redo(self):
        self.store.start_solving()
        self.store.set_main(0, 3)
        self.store.set_main(0, 8)
        self.store.set_main(0, None)

        self.store.undo()
        self.assertEqual(self.store.get_state()["cells"][0]["main"], 8)
        self.store.undo()
        self.assertEqual(self.store.get_state()["cells"][0]["main"], 3)
        self.store.redo()
        self.assertEqual(self.store.get_state()["cells"][0]["main"], 8)
        self.store.undo()
        self.store.set_main(1, 4)

        with self.assertRaisesRegex(ValueError, "no main-number edit to redo"):
            self.store.redo()
        self.assertEqual(self.store.get_state()["cells"][0]["main"], 3)
        self.assertEqual(self.store.get_state()["cells"][1]["main"], 4)

    def test_free_numbers_are_not_part_of_undo_and_survive_main_number_changes(self):
        self.store.start_solving()
        self.store.toggle_free(0, 7)
        self.store.set_main(0, 2)
        self.store.undo()
        cell = self.store.get_state()["cells"][0]

        self.assertIsNone(cell["main"])
        self.assertEqual(cell["free"], [7])

    def test_history_and_current_state_persist_but_undo_stack_does_not(self):
        self.store.set_main(0, 6)
        self.store.start_solving()
        self.store.set_main(1, 4)
        self.store.mark_checkpoint(1)

        restored = PuzzleStore(self.data_path)

        self.assertEqual(restored.get_state()["cells"][1]["main"], 4)
        self.assertEqual(len(restored.get_history()), 1)
        self.assertFalse(restored.get_state()["can_undo"])
        self.assertFalse(restored.get_state()["checkpoints"])
        self.assertEqual(restored.get_state()["cells"][0]["helpers"], [])

    def test_history_reload_and_clear_solve_attempt_keep_givens_and_free_notes(self):
        self.store.set_main(0, 9)
        self.store.start_solving()
        history_id = self.store.get_history()[0]["id"]
        self.store.toggle_free(1, 2)
        self.store.set_main(1, 7)
        self.store.clear_attempt()

        state = self.store.get_state()
        self.assertEqual(state["mode"], "data_entry")
        self.assertEqual(state["cells"][0]["main"], 9)
        self.assertIsNone(state["cells"][1]["main"])
        self.assertEqual(state["cells"][1]["free"], [2])

        self.store.start_solving()
        self.assertEqual(len(self.store.get_history()), 1)
        self.store.load_history(history_id)
        state = self.store.get_state()
        self.assertEqual(state["mode"], "solving")
        self.assertEqual(state["cells"][0]["main"], 9)
        self.assertIsNone(state["cells"][1]["main"])

    def test_history_deduplicates_same_givens_but_keeps_distinct_puzzles(self):
        self.store.set_main(0, 9)
        self.store.start_solving()
        self.store.clear_attempt()
        self.store.start_solving()
        self.assertEqual(len(self.store.get_history()), 1)

        self.store.clear_attempt()
        self.store.set_main(1, 2)
        self.store.start_solving()

        history = self.store.get_history()
        self.assertEqual(len(history), 2)
        self.assertEqual(len(history[0]["givens"]), 81)
        self.assertEqual(history[0]["givens"][:2], [9, 2])
        self.assertEqual(history[1]["givens"][:2], [9, None])

    def test_loading_history_removes_existing_duplicate_given_snapshots(self):
        self.store.set_main(0, 6)
        self.store.start_solving()
        duplicate = copy.deepcopy(self.store.history[0])
        duplicate["id"] += "-duplicate"
        self.store.history.append(duplicate)
        self.store._save()

        restored = PuzzleStore(self.data_path)
        reloaded = PuzzleStore(self.data_path)

        self.assertEqual(len(restored.get_history()), 1)
        self.assertEqual(len(reloaded.get_history()), 1)

    def test_given_cells_cannot_be_changed_during_solving(self):
        self.store.set_main(0, 1)
        self.store.start_solving()
        with self.assertRaisesRegex(ValueError, "Given numbers cannot"):
            self.store.set_main(0, 2)
        self.assertEqual(self.store.get_state()["cells"][0]["main"], 1)

    def test_import_puzzle_string_loads_givens_and_accepts_whitespace(self):
        puzzle = (
            "530070000600195000098000060800060003400803001700020006"
            "060000280000419005000080079"
        )
        self.assertEqual(len(puzzle), 81)
        formatted = f"{puzzle[:27]}\n{puzzle[27:]}".replace("0", ".")

        self.store.import_puzzle_string(formatted)

        cells = self.store.get_state()["cells"]
        self.assertEqual(
            [cell["main"] for cell in cells[:9]],
            [5, 3, None, None, 7, None, None, None, None],
        )
        self.assertTrue(cells[0]["given"])
        self.assertFalse(cells[2]["given"])
        self.assertTrue(all(not cell["free"] for cell in cells))

    def test_import_puzzle_string_rejects_invalid_or_ineligible_import(self):
        with self.assertRaisesRegex(ValueError, "exactly 81"):
            self.store.import_puzzle_string("0" * 80)
        with self.assertRaisesRegex(ValueError, "Use digits"):
            self.store.import_puzzle_string("x" * 81)
        self.assertTrue(
            all(cell["main"] is None for cell in self.store.get_state()["cells"])
        )

        self.store.set_main(0, 5)
        with self.assertRaisesRegex(ValueError, "empty board"):
            self.store.import_puzzle_string("0" * 81)
        self.assertEqual(self.store.get_state()["cells"][0]["main"], 5)

        self.store.start_solving()
        with self.assertRaisesRegex(ValueError, "data-entry mode"):
            self.store.import_puzzle_string("0" * 81)

    def test_checkpoint_restores_solving_numbers_but_keeps_givens_and_free_notes(self):
        self.store.set_main(0, 9)
        self.store.mark_checkpoint(1)
        self.store.start_solving()
        self.store.set_main(1, 2)
        self.store.toggle_free(1, 7)
        self.store.set_main(2, 3)

        restored_index = self.store.restore_checkpoint()
        state = self.store.get_state()

        self.assertEqual(restored_index, 1)
        self.assertEqual(state["cells"][0]["main"], 9)
        self.assertTrue(state["cells"][0]["given"])
        self.assertIsNone(state["cells"][1]["main"])
        self.assertEqual(state["cells"][1]["free"], [7])
        self.assertIsNone(state["cells"][2]["main"])
        self.assertFalse(state["checkpoints"])
        self.assertTrue(state["can_redo"])

    def test_checkpoints_restore_latest_then_previous_and_keep_their_colors(self):
        self.store.start_solving()
        self.store.set_main(0, 1)
        self.store.mark_checkpoint(1)
        self.store.set_main(1, 2)
        self.store.mark_checkpoint(2)
        self.store.set_main(2, 3)

        state = self.store.get_state()
        self.assertEqual(
            state["checkpoints"],
            [
                {"number": 1, "index": 1, "color": 0},
                {"number": 2, "index": 2, "color": 1},
            ],
        )
        self.assertEqual(self.store.restore_checkpoint(), 2)
        state = self.store.get_state()
        self.assertEqual(state["cells"][0]["main"], 1)
        self.assertEqual(state["cells"][1]["main"], 2)
        self.assertIsNone(state["cells"][2]["main"])
        self.assertEqual([item["number"] for item in state["checkpoints"]], [1])

        self.assertEqual(self.store.restore_checkpoint(), 1)
        state = self.store.get_state()
        self.assertEqual(state["cells"][0]["main"], 1)
        self.assertIsNone(state["cells"][1]["main"])
        self.assertFalse(self.store.get_state()["checkpoints"])

    def test_new_edit_discards_checkpoints_on_the_abandoned_redo_branch(self):
        self.store.start_solving()
        self.store.set_main(0, 1)
        self.store.mark_checkpoint(1)
        self.store.set_main(1, 2)
        self.store.mark_checkpoint(2)
        self.store.undo()
        self.store.set_main(2, 3)

        checkpoints = self.store.get_state()["checkpoints"]
        self.assertEqual(
            checkpoints,
            [{"number": 1, "index": 1, "color": 0}],
        )

    def test_checkpoint_colors_are_unique_for_seven_then_reused(self):
        self.store.start_solving()
        for index in range(8):
            self.store.mark_checkpoint(index)

        checkpoints = self.store.get_state()["checkpoints"]
        self.assertEqual(
            [checkpoint["color"] for checkpoint in checkpoints],
            [0, 1, 2, 3, 4, 5, 6, 0],
        )
        self.assertEqual(
            [checkpoint["number"] for checkpoint in checkpoints],
            list(range(1, 9)),
        )

    def test_restoring_checkpoint_reuses_its_number_for_the_next_checkpoint(self):
        self.store.start_solving()
        self.store.mark_checkpoint(0)
        self.store.mark_checkpoint(1)

        self.assertEqual(self.store.restore_checkpoint(), 1)
        self.store.mark_checkpoint(2)

        self.assertEqual(
            self.store.get_state()["checkpoints"],
            [
                {"number": 1, "index": 0, "color": 0},
                {"number": 2, "index": 2, "color": 1},
            ],
        )

    def test_discarding_redo_branch_renumbers_remaining_checkpoints(self):
        self.store.start_solving()
        self.store.mark_checkpoint(0)
        self.store.set_main(0, 1)
        self.store.mark_checkpoint(1)
        self.store.undo()
        self.store.mark_checkpoint(2)
        self.store.set_main(3, 4)

        self.assertEqual(
            self.store.get_state()["checkpoints"],
            [
                {"number": 1, "index": 0, "color": 0},
                {"number": 2, "index": 2, "color": 1},
            ],
        )
        self.store.mark_checkpoint(4)
        self.assertEqual(
            [checkpoint["number"] for checkpoint in self.store.get_state()["checkpoints"]],
            [1, 2, 3],
        )


class StateAnalysisTests(unittest.TestCase):
    """Verify helper candidates, blink reasons, conflicts, and mode behavior."""

    def test_single_candidate_is_calculated(self):
        state = empty_state()
        state["mode"] = "solving"
        for index, number in enumerate([1, 2, 3, 4, 5, 6, 7, 8]):
            state["cells"][index]["main"] = number

        result = analyze_state(state)

        self.assertEqual(result["cells"][8]["helpers"], [9])
        self.assertEqual(result["cells"][8]["blinking_helpers"], [9])
        self.assertEqual(
            result["cells"][8]["blinking_helper_reasons"][9],
            [
                "Only candidate in this cell.",
                "Only possible location for 9 in row 1.",
            ],
        )
        self.assertEqual(
            result["cells"][8]["blinking_helper_causes"][9],
            list(range(8)),
        )
        naked_single = next(
            tactic for tactic in result["techniques"]
            if tactic["id"] == "naked-single"
        )
        self.assertTrue(naked_single["available"])
        self.assertEqual(
            naked_single["finding"]["placements"],
            [{"index": 8, "number": 9}],
        )
        self.assertEqual(naked_single["finding"]["targets"], [8])
        self.assertEqual(
            naked_single["finding"]["candidates"][0]["linked_cells"],
            list(range(8)),
        )

    def test_all_38_techniques_are_grouped_for_the_selector(self):
        self.assertEqual(len(TECHNIQUES), 38)
        self.assertEqual(
            {technique["group"] for technique in TECHNIQUES},
            {"very-simple", "simple", "advanced", "very-advanced"},
        )

    def test_naked_pair_reports_only_candidates_it_eliminates(self):
        cells = [
            {"main": None, "helpers": []}
            for _ in range(81)
        ]
        cells[0]["helpers"] = [1, 2]
        cells[1]["helpers"] = [1, 2]
        cells[2]["helpers"] = [1, 2, 3]
        units = [
            (f"row {row + 1}", [row * 9 + column for column in range(9)])
            for row in range(9)
        ]
        units.extend(
            (
                f"column {column + 1}",
                [row * 9 + column for row in range(9)],
            )
            for column in range(9)
        )
        units.extend(
            (
                f"3-by-3 box {box_row},{box_column}",
                [
                    (box_row * 3 + row) * 9 + box_column * 3 + column
                    for row in range(3)
                    for column in range(3)
                ],
            )
            for box_row in range(3)
            for box_column in range(3)
        )

        techniques = technique_findings(cells, units)
        naked_pair = next(
            tactic for tactic in techniques
            if tactic["id"] == "naked-pair"
        )

        self.assertTrue(naked_pair["available"])
        self.assertEqual(
            naked_pair["finding"]["eliminations"],
            [
                {"index": 2, "number": 1},
                {"index": 2, "number": 2},
            ],
        )

    def test_x_wing_reports_cover_line_candidate_eliminations(self):
        cells = [
            {"main": None, "helpers": []}
            for _ in range(81)
        ]
        for row in (0, 1):
            for column in (1, 7):
                cells[row * 9 + column]["helpers"] = [1, 2]
        cells[2 * 9 + 1]["helpers"] = [1, 3]
        units = [
            (f"row {row + 1}", [row * 9 + column for column in range(9)])
            for row in range(9)
        ]
        units.extend(
            (
                f"column {column + 1}",
                [row * 9 + column for row in range(9)],
            )
            for column in range(9)
        )
        units.extend(
            (
                f"3-by-3 box {box_row},{box_column}",
                [
                    (box_row * 3 + row) * 9 + box_column * 3 + column
                    for row in range(3)
                    for column in range(3)
                ],
            )
            for box_row in range(3)
            for box_column in range(3)
        )

        x_wing = next(
            tactic for tactic in technique_findings(cells, units)
            if tactic["id"] == "x-wing"
        )

        self.assertTrue(x_wing["available"])
        self.assertEqual(
            x_wing["finding"]["eliminations"],
            [{"index": 19, "number": 1}],
        )

    def test_candidate_unique_in_a_row_is_marked_for_digit_blinking(self):
        state = empty_state()
        state["mode"] = "solving"
        for column in range(8):
            state["cells"][27 + column]["main"] = 1

        result = analyze_state(state)

        self.assertIn(1, result["cells"][8]["helpers"])
        self.assertEqual(result["cells"][8]["blinking_helpers"], [1])
        self.assertNotIn(1, result["cells"][0]["blinking_helpers"])
        self.assertTrue(
            any(
                "row 1" in reason
                for reason in result["cells"][8]["blinking_helper_reasons"][1]
            )
        )
        self.assertEqual(
            result["cells"][8]["blinking_helper_causes"][1],
            list(range(27, 35)),
        )

    def test_blinking_helper_reports_column_blocker_cells(self):
        state = empty_state()
        state["mode"] = "solving"
        for row in range(2, 9):
            state["cells"][row * 9]["main"] = 2
        state["cells"][12]["main"] = 5

        result = analyze_state(state)

        self.assertEqual(result["cells"][0]["blinking_helpers"], [5])
        self.assertIn(
            "Only possible location for 5 in column 1.",
            result["cells"][0]["blinking_helper_reasons"][5],
        )
        self.assertEqual(
            result["cells"][0]["blinking_helper_causes"][5],
            [12],
        )

    def test_blinking_helper_reports_box_blocker_cells(self):
        state = empty_state()
        state["mode"] = "solving"
        for index in peer_indices(0) - {1}:
            state["cells"][index]["main"] = 2
        state["cells"][28]["main"] = 5

        result = analyze_state(state)

        self.assertIn(
            "Only possible location for 5 in 3-by-3 box (rows 1-3, columns 1-3).",
            result["cells"][0]["blinking_helper_reasons"][5],
        )
        self.assertIn(28, result["cells"][0]["blinking_helper_causes"][5])

    def test_blinking_helper_reports_row_column_and_box_reasons(self):
        state = empty_state()
        state["mode"] = "solving"
        for index in peer_indices(0):
            state["cells"][index]["main"] = 2

        result = analyze_state(state)
        reasons = result["cells"][0]["blinking_helper_reasons"][1]

        self.assertIn("Only possible location for 1 in row 1.", reasons)
        self.assertIn("Only possible location for 1 in column 1.", reasons)
        self.assertIn(
            "Only possible location for 1 in 3-by-3 box (rows 1-3, columns 1-3).",
            reasons,
        )

    def test_data_entry_has_no_helper_numbers(self):
        result = analyze_state(empty_state())
        self.assertEqual(result["cells"][0]["helpers"], [])

    def test_state_analysis_can_skip_techniques_but_keeps_helper_calculations(self):
        state = empty_state()
        state["mode"] = "solving"
        for index, number in enumerate(range(1, 9)):
            state["cells"][index]["main"] = number

        with patch("app.technique_findings", side_effect=AssertionError):
            result = analyze_state(state, include_techniques=False)

        self.assertEqual(result["cells"][8]["helpers"], [9])
        self.assertEqual(result["cells"][8]["blinking_helpers"], [9])
        self.assertEqual(len(result["techniques"]), len(TECHNIQUES))
        self.assertTrue(
            all(
                not technique["available"] and technique["finding"] is None
                for technique in result["techniques"]
            )
        )

    def test_solved_board_has_no_backtracking_candidate_to_select(self):
        solved = (
            "534678912672195348198342567859761423426853791713924856"
            "961537284287419635345286179"
        )
        state = empty_state()
        state["mode"] = "solving"
        for cell, number in zip(state["cells"], solved):
            cell["main"] = int(number)
            cell["given"] = True

        result = analyze_state(state)

        self.assertTrue(all(not cell["helpers"] for cell in result["cells"]))
        techniques = {technique["id"]: technique for technique in result["techniques"]}
        self.assertFalse(techniques["backtracking"]["available"])
        self.assertFalse(techniques["brute-force"]["available"])


if __name__ == "__main__":
    unittest.main()
