
from gui.board import PLAYER_BLUE, PLAYER_RED
from agents.evaluation import distance_score, goal_distances
from search.search import choose_move, alpha_beta


def distance_mobility_score(own_distances, opponent_distances, own_move_origins, opponent_move_origins, *, mobility_weight=0.5,):
    # Score a non-terminal position from the requested player's perspective.
    distance_advantage = (
        distance_score(own_distances) - distance_score(opponent_distances)
    )
    mobility_advantage = (
        len(set(own_move_origins)) - len(set(opponent_move_origins))
    )
    return distance_advantage + mobility_weight * mobility_advantage

def remaining_goal_distances(board, player):
    pieces = board.get_player_pieces(player)
    goal = board.goal_nodes[player]
    outside = [piece for piece in pieces if piece not in goal]
    return goal_distances(outside, goal.difference(pieces)) if outside else []

def evaluate_mobility(board, player):
    # Score a position using goal distance and movable marbles
    opponent = PLAYER_BLUE if player == PLAYER_RED else PLAYER_RED

    own_distances = remaining_goal_distances(board, player)
    opponent_distances = remaining_goal_distances(board, opponent)

    return distance_mobility_score(
        own_distances,
        opponent_distances,
        (src for src, _ in board.get_all_valid_moves(player)),
        (src for src, _ in board.get_all_valid_moves(opponent)),
    )
def choose_mobility_move(board, depth=2):
    # Search legal moves with endgame entry and cycle handling.
    player = board.current_turn
    if board.winner is not None or depth < 1:
        return None

    goal = board.goal_nodes[player]
    moves = board.get_all_valid_moves(player)
    recent = [(src, dst) for src, dst, side in board.move_history[-6:] if side == player]
    cycling = len(recent) >= 3 and recent[-1] == recent[-3] and recent[-2] == recent[-1][::-1]
    reversing_move = recent[-1][::-1] if cycling else None

    # Near the finished point, fill an available goal slot before shuffling inside
    goal_count = sum(board.board_state[cell] == player for cell in goal)
    entering = [(src, dst) for src, dst in moves if src not in goal and dst in goal]
    if goal_count >= len(goal) -2 and entering:
        candidates = entering
    elif cycling:
        candidates = [(src, dst) for src, dst in moves if (src, dst) != reversing_move]
        if not candidates:
            candidates = moves
    else:
        move, _, _ = choose_move(board, player, depth, evaluate_mobility)
        return move
    best_move = None
    best_score = float("-inf")
    stats = {"nodes_expanded": 0}

    for src, dst in candidates:
        child = board.copy()
        child.make_move(src, dst, validate=False)
        if child.winner == player:
            return src, dst
        score, _ = alpha_beta(
            child, depth-1, best_score, float("inf"), False,
            player, evaluate_mobility, stats,
        )
        if score > best_score:
            best_move = (src, dst)
            best_score = score
    if best_move is None:
        move, _, _ = choose_move(board, player, depth, evaluate_mobility)
        return move

    return best_move
