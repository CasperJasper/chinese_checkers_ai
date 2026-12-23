import argparse
import csv
from collections import Counter
from random import Random, seed
from statistics import mean
from time import perf_counter
from unittest.mock import patch

# from jsonschema.exceptions import best_match

from agents.evaluation import distance_score, goal_distances
from agents.hop_agent import HopAgent
from agents import weighted_mobility_agent as mobility
from gui.board import Board, PLAYER_RED, PLAYER_BLUE
from search.search import alpha_beta, choose_move

def evaluate_distance(board, player):
    opponent = PLAYER_BLUE if player == PLAYER_RED else PLAYER_RED

    def distances(side):
        #Match the current mobility agent's distance term
        if hasattr(mobility, "remaining_goal_distances"):
            return mobility.remaining_goal_distances(board, side)
        return goal_distances(board.get_player_pieces(side), board.goal_nodes[side])
    return distance_score(distances(player)) - distance_score(distances(opponent))

EVALUATORS = {"distance": evaluate_distance, "mobility": mobility.evaluate_mobility}

class SearchDeadline(Exception):
    pass

def timed_move(board, player, evaluate, budget_ms, max_depth, legal_moves):
    deadline = perf_counter() + budget_ms/1000
    best_move = legal_moves[0]
    stats = {"nodes_expanded": 0}
    completed_depth = 0

    def check_deadline():
        if perf_counter() >= deadline:
            raise SearchDeadline

    def evaluate_before_deadline(position, side):
        check_deadline()
        return evaluate(position, side)

    original_moves = Board.get_all_valid_moves

    def moves_before_deadline(position, side=None):
        check_deadline()
        return original_moves(position, side)

    # Check during both internal move generation and leaf scoring
    with patch.object(Board, "get_all_valid_moves", moves_before_deadline):
        for depth in range(1, max_depth+1):
            try:
                _, move = alpha_beta(
                    board, depth, float("-inf"), float("inf"), True,
                    player, evaluate_before_deadline, stats,
                )
                check_deadline()
            except SearchDeadline:
                break
            if move is not None:
                best_move = move
                completed_depth = depth
    return best_move, stats["nodes_expanded"], completed_depth

def make_start(pair, base_seed, opening_plies):
    board = Board()
    if pair == 0:
        return board
    rng = Random(base_seed + pair)
    for _ in range(opening_plies):
        moves = sorted(board.get_all_valid_moves(board.current_turn))
        if not moves:
            break
        moved, message = board.make_move(*rng.choice(moves))
        if not moved:
            raise RuntimeError(message)
        if board.winner:
            raise RuntimeError("Opening reached a winning position. Shorten opening length.")
    return board

def play(board, sides, args, game_id, pair, game_seed, games, moves):
    rng = Random(game_seed)
    seed(game_seed) # HopAgent curently uses the module-level rng
    hop = HopAgent()
    matchup = f"{args.agents[0]} vs {args.agents[1]}"
    game_tags = [game_id, pair, game_seed, matchup, args.depth, args.time_ms, args.turn_cap, args.opening_plies]
    mode = "cap"
    plies = 0
    for ply in range(1, args.turn_cap+1):
        player = board.current_turn
        agent = sides[player]
        start = perf_counter()
        nodes = depth = None
        legal = board.get_all_valid_moves(player)
        if not legal:
            mode = "no_legal_moves"
            break
        if agent == "random":
            move = rng.choice(sorted({tuple(move) for move in legal}))
        elif agent == "hop":
            move = hop.choose_move(legal, board)
        elif agent == "mobility" and not args.time_ms:
            move = mobility.choose_mobility_move(board, depth=args.depth)
        elif args.time_ms:
            move, nodes, depth = timed_move(
                board, player, EVALUATORS[agent], args.time_ms, args.depth, legal
            )
        else:
            move, _, nodes = choose_move(board, player, args.depth, EVALUATORS[agent])
            depth = args.depth
        elapsed = (perf_counter() - start) *1000

        if move is None:
            raise RuntimeError(f"{agent} returned no move with legal moves available")
        moved, message = board.make_move(*move)
        if not moved:
            raise RuntimeError(f"{agent} returned {move}: {message}")
        plies = ply
        moves.writerow([*game_tags, ply, player, agent, *move, f"{elapsed:.4f}", nodes, depth,])
        if board.winner is not None:
            mode = "win"
            break
    winner = sides.get(board.winner)
    games.writerow([*game_tags, sides[PLAYER_RED], sides[PLAYER_BLUE], winner, mode, plies])
    return winner, mode, plies

def ordering_probe(args):
    original_moves = Board.get_all_valid_moves

    def ordered_moves(board, player=None):
        side = board.current_turn if player is None else player
        goal = board.goal_nodes[side]

        def gain(move):
            src, dst = move
            before, after = goal_distances([src, dst], goal)
            return before - after
        return sorted(original_moves(board, side), key=gain, reverse=True)
    with open(args.output + "_ordering.csv", "w", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(["position", "agent", "mode", "score", "search_calls", "ms"])
        for pair in range(args.pairs):
            board = make_start(pair, args.seed, args.opening_plies)
            for agent in args.agents:
                if agent not in EVALUATORS:
                    continue
                scores = []
                for mode, generator, prune in (
                    ("plain_minimax", original_moves, False),
                    ("alpha_beta", original_moves, True),
                    ("alpha_beta_goal_order", ordered_moves, True),
                ):
                    with patch.object(Board, "get_all_valid_moves", generator):
                        start = perf_counter()
                        move, score, calls = choose_move(
                            board, board.current_turn, args.depth, EVALUATORS[agent],
                            use_alpha_beta=prune,
                        )
                        ms = (perf_counter() - start) *1000
                    writer.writerow([pair, agent, args.depth, mode, score, calls, f"{ms:.4f}"])
                    scores.append(score)
                if len(set(scores)) != 1:
                    raise RuntimeError(f"Search modes disagree on score for {agent}, position {pair}")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("agents", nargs=2, choices=("distance", "mobility", "random", "hop"))
    parser.add_argument("--pairs", type=int, default=2, help="Each pair plays twice, swapping sides")
    parser.add_argument("--depth", type=int, default=2, help="Fixed depth or maximum depth in timed mode")
    parser.add_argument("--turn-cap", type=int, default=200, help="Individual moves after the opening")
    parser.add_argument("--opening-plies", type=int, default=8)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--time-ms", type=float, default=0, help="Approximate per-search budget in milliseconds")
    parser.add_argument("--ordering-probe", action="store_true", help="Compare node counts on saved positions")
    parser.add_argument("--output", default="benchmark", help="Prefix for CSV files")
    args = parser.parse_args()
    if args.agents[0] == args.agents[1]:
        parser.error("Choose two distinct agents")
    if min(args.pairs, args.depth, args.turn_cap) < 1 or args.opening_plies < 0 or args.time_ms < 0:
        parser.error("Pairs, depth and turn cap must be positive. Opening length and times must be non-negative")
    if args.ordering_probe:
        ordering_probe(args)
        return

    fields = ["game", "pair", "seed", "matchup", "depth_limit", "budget_ms", "turn_cap", "opening_plies"]
    totals = Counter()
    with open(args.output + "_games.csv", "w", newline="") as game_out, open(
            args.output + "_moves.csv", "w", newline=""
    ) as move_out:
        games, moves = csv.writer(game_out), csv.writer(move_out)
        games.writerow(fields + ["red", "blue", "winner", "end_reason", "plies"])
        moves.writerow(
            fields + ["ply", "player", "agent", "source", "destination", "ms", "search_calls", "completed_depth"])
        for pair in range(args.pairs):
            start = make_start(pair, args.seed, args.opening_plies)
            for swap in (0, 1):
                a, b = reversed(args.agents) if swap else args.agents
                game_id = pair * 2 + swap + 1
                winner, reason, plies = play(
                    start.copy(), {PLAYER_RED: a, PLAYER_BLUE: b},
                    args, game_id, pair, args.seed + pair, games, moves,
                )
                totals[winner or "unfinished"] += 1
                game_out.flush()
                move_out.flush()
                print(f"Game {game_id}/{2 * args.pairs}: {winner or reason}, {plies} moves", flush=True)
    with open(args.output + "_games.csv", newline="") as game_in:
        game_rows = list(csv.DictReader(game_in))
    with open(args.output + "_moves.csv", newline="") as move_in:
        move_rows = list(csv.DictReader(move_in))
    for agent in args.agents:
        wins = totals[agent]
        losses = len(game_rows) - wins - totals["unfinished"]
        winning_lengths = [int(row["plies"]) for row in game_rows if row["winner"] == agent]
        decisions = [row for row in move_rows if row["agent"] == agent]
        times = [float(row["ms"]) for row in decisions]
        calls = [int(row["search_calls"]) for row in decisions if row["search_calls"]]
        mean_length = f"{mean(winning_lengths):.1f}" if winning_lengths else "N/A"
        mean_ms = f"{mean(times):.3f}" if times else "N/A"
        mean_calls = f"{mean(calls):.1f}" if calls else "N/A"
        print(
            f"{agent}: {wins} W / {losses} L / {totals['unfinished']} unfinished"
            f" | win rate {wins / len(game_rows):.1%}"
            f" | mean moves to win {mean_length} | mean ms/move {mean_ms}"
            f" | mean search calls/move {mean_calls}"
        )
if __name__ == "__main__":
    main()