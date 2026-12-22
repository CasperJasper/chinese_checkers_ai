from gui.board import PLAYER_BLUE, PLAYER_RED
from agents.evaluation import *


def distance_mobility_score(own_distances, opponent_distances, own_move_origins, opponent_move_origins, *, mobility_weight=0.5,):
    # Score a non-terminal position from the requested player's perspective.
    distance_advantage = (
        distance_score(own_distances) - distance_score(opponent_distances)
    )
    mobility_advantage = (
        len(set(own_move_origins)) - len(set(opponent_move_origins))
    )
    return distance_advantage + mobility_weight * mobility_advantage

def evaluate_mobility(board, player):
    # Score a position using goal distance and movable marbles
    opponent = PLAYER_BLUE if player == PLAYER_RED else PLAYER_RED

    own_distances = goal_distances(
        board.get_player_pieces(player), board.goal_nodes[player]
    )
    opponent_distances = goal_distances(
        board.get_player_pieces(opponent), board.goal_nodes[opponent]
    )
    return distance_mobility_score(
        own_distances,
        opponent_distances,
        (src for src, _ in board.get_all_valid_moves(player)),
        (src for src, _ in board.get_all_valid_moves(opponent)),
    )