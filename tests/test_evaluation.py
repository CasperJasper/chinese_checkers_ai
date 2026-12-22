import unittest
from agents.evaluation import distance_score, goal_distances, positional_score
from agents.weighted_mobility_agent import distance_mobility_score, evaluate_mobility
from gui.board import Board, PLAYER_RED
from search.search import choose_move

class EvaluationTests(unittest.TestCase):
    def test_marbles_where_goal_distance_zero(self):
        self.assertEqual(goal_distances([(0,0)], {(0,0), (1,0)}), [0])

    def test_positional_score_punish_straggler(self):
        spread_out = [0, 2, 10]
        grouped = [4, 4, 4]

        self.assertEqual(distance_score(spread_out), distance_score(grouped))
        self.assertLess(positional_score(spread_out), positional_score(grouped))

    def test_mobility_count_each_marble_once(self):
        red_origins = [(0,0), (0,0), (1,0)]
        blue_origins = [(2,0)]

        score = distance_mobility_score(
            [4,4], [4,4], red_origins, blue_origins
        )
        self.assertEqual(score, 0.5)

    def test_mobility_agent_returns_legal_move_without_changing_board(self):
        board = Board()
        original_position = board.board_state.copy()
        original_turn = board.current_turn

        move, _, _ = choose_move(
            board, PLAYER_RED, depth=2, evaluate=evaluate_mobility
        )

        self.assertIsNotNone(move)
        self.assertIn(list(move), board.get_all_valid_moves(PLAYER_RED))
        self.assertEqual(board.board_state, original_position)
        self.assertEqual(board.current_turn, original_turn)
