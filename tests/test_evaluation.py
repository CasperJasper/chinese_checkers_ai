import unittest
from agents.evaluation import distance_score, goal_distances, positional_score

class EvaluationTests(unittest.TestCase):
    def test_marbles_where_goal_distance_zero(self):
        self.assertEqual(goal_distances([(0,0)], {(0,0), (1,0)}), [0])

    def test_positional_score_punish_straggler(self):
        spread_out = [0, 2, 10]
        grouped = [4, 4, 4]

        self.assertEqual(distance_score(spread_out), distance_score(grouped))
        self.assertLess(positional_score(spread_out), positional_score(grouped))