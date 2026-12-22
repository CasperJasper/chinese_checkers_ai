from gui.board import Board, PLAYER_BLUE, PLAYER_RED

#returns opponent (in this case there are two players)
def _opponent(player: str) -> str:
    return PLAYER_BLUE if player == PLAYER_RED else PLAYER_RED


def _terminal_score(board: Board, player: str, depth: int) -> float:
    if board.winner == player:
        return 1e9 + depth #returns some impossibly large number for game conclusion (more than any possible score)
    return -1e9 - depth


def _apply_move(board: Board, player: str, src, dst) -> Board:
    nxt = board.copy()
    nxt.current_turn = player
    nxt.make_move(src, dst, validate=False)
    return nxt

#plain minimax (minimax and minimax with alpha-beta pruning (alpha_beta) were separated to test if they prune similar results at lower depths
def minimax(board: Board, depth: int, maximizing: bool, player: str, evaluate, stats: dict):
    stats["nodes_expanded"] += 1

    if board.winner is not None:
        return _terminal_score(board, player, depth), None
    if depth == 0:
        return float(evaluate(board, player)), None

    turn = player if maximizing else _opponent(player)
    moves = board.get_all_valid_moves(turn)
    if not moves:
        return float(evaluate(board, player)), None

    best_move = None
    if maximizing:
        best_val = float("-inf")
        for src, dst in moves:
            child = _apply_move(board, turn, src, dst)
            val, _ = minimax(child, depth - 1, False, player, evaluate, stats)
            if val > best_val:
                best_val = val
                best_move = (src, dst)
        return best_val, best_move

    best_val = float("inf")
    for src, dst in moves:
        child = _apply_move(board, turn, src, dst)
        val, _ = minimax(child, depth - 1, True, player, evaluate, stats)
        if val < best_val:
            best_val = val
            best_move = (src, dst)
    return best_val, best_move


#minimax with alpha-beta pruning
def alpha_beta(board: Board, depth: int, alpha: float, beta: float, maximizing: bool, player: str, evaluate, stats: dict,):
    stats["nodes_expanded"] += 1

    if board.winner is not None:
        return _terminal_score(board, player, depth), None
    if depth == 0:
        return float(evaluate(board, player)), None

    turn = player if maximizing else _opponent(player)
    moves = board.get_all_valid_moves(turn)
    if not moves:
        return float(evaluate(board, player)), None

    best_move = None
    if maximizing:
        value = float("-inf")
        for src, dst in moves:
            child = _apply_move(board, turn, src, dst)
            score, _ = alpha_beta(child, depth - 1, alpha, beta, False, player, evaluate, stats)
            if score > value:
                value = score
                best_move = (src, dst)
            alpha = max(alpha, value)
            if alpha >= beta:
                break
        return value, best_move

    value = float("inf")
    for src, dst in moves:
        child = _apply_move(board, turn, src, dst)
        score, _ = alpha_beta(child, depth - 1, alpha, beta, True, player, evaluate, stats)
        if score < value:
            value = score
            best_move = (src, dst)
        beta = min(beta, value)
        if beta <= alpha:
            break
    return value, best_move


#chooses move using minimax algorithm (by default it uses the alpha_beta pruning version)
def choose_move(board: Board, player: str, depth: int, evaluate, use_alpha_beta: bool = True):
    stats = {"nodes_expanded": 0}
    if use_alpha_beta:
        score, move = alpha_beta(
            board, depth, float("-inf"), float("inf"), True, player, evaluate, stats
        )
    else:
        score, move = minimax(board, depth, True, player, evaluate, stats)
    return move, score, stats["nodes_expanded"]