from collections import deque
import math
import random

HEX_DIRECTIONS = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, -1), (-1, 1)]


class HopAgent:
    def __init__(
        self,
        start_temp: float = 2.5,
        min_temp: float = 0.6,
        cooling_rate: float = 0.96,
        hop_weight: float = 1.0,
        goal_weight: float = 1.5,
    ):
        self.start_temp = start_temp
        self.min_temp = min_temp
        self.cooling_rate = cooling_rate
        self.temperature = start_temp

        # Balance between prioritizing long hops and making progress toward the goal
        self.hop_weight = hop_weight
        self.goal_weight = goal_weight

        # Tracks how many times this player has visited each configuration
        self.state_visits: dict[frozenset[tuple[int, int]], int] = {}

    def reset(self):
        """Resets temperature and visit history between matches."""
        self.temperature = self.start_temp
        self.state_visits.clear()

    def _hex_distance(self, a: tuple[int, int], b: tuple[int, int]) -> int:
        """Exact step distance between two axial (q, r) coordinates."""
        dq = a[0] - b[0]
        dr = a[1] - b[1]
        return (abs(dq) + abs(dq + dr) + abs(dr)) // 2

    def _goal_tip(self, goal: set[tuple[int, int]]) -> tuple[int, int]:
        """Deepest corner of the goal triangle (works for all 6 zones)."""
        return max(goal, key=lambda c: self._hex_distance(c, (0, 0)))

    def count_hops(self, from_node, to_node, board) -> int:
        """
        Counts the minimum number of jumps from from_node to to_node.
        Returns 0 if the move is a normal 1-space adjacent step.
        """
        visited = {from_node}
        queue = deque([(from_node, 0)])

        while queue:
            (cur_q, cur_r), hops = queue.popleft()

            for dq, dr in HEX_DIRECTIONS:
                mid = (cur_q + dq, cur_r + dr)           # Piece jumped over
                land = (cur_q + 2 * dq, cur_r + 2 * dr)  # Landing slot beyond it

                if mid in board.occupied_positions and mid != from_node:
                    if (
                        land in board.nodes
                        and land not in board.occupied_positions
                        and land not in visited
                    ):
                        if land == to_node:
                            return hops + 1
                        visited.add(land)
                        queue.append((land, hops + 1))

        return 0

    def _goal_gain(self, from_node, to_node, targets) -> int:
        """Positive when moving closer to the nearest target slot, negative if farther."""
        cur_dist = min(self._hex_distance(from_node, g) for g in targets)
        new_dist = min(self._hex_distance(to_node, g) for g in targets)
        return cur_dist - new_dist

    def choose_move(self, legal_moves, board):
        """
        Combines hop count + goal progress with simulated annealing:
          1. Never leave the goal unless forced.
          2. Immediately enter the goal if any outside move can reach it.
          3. Move outside pieces using (hop_weight * hops + goal_weight * goal_gain).
          4. Only move inside pieces deeper toward the tip when no outside piece
             can enter or get strictly closer (bubbles buried holes to the front).
        """
        if not legal_moves:
            return None

        player = board.board_state.get(legal_moves[0][0])
        goal = board.goal_nodes.get(player, set())

        # Track only this player's positions so opponent moves don't hide loops
        own_pieces = frozenset(
            coord for coord, occ in board.board_state.items() if occ == player
        )
        self.state_visits[own_pieces] = self.state_visits.get(own_pieces, 0) + 1
        if self.state_visits[own_pieces] > 1:
            self.temperature = self.start_temp  # Reheat on repeat state

        # Target physically open goal slots first; fall back to unfilled slots
        unfilled_goals = [c for c in goal if c not in own_pieces]
        open_goals = [c for c in unfilled_goals if board.board_state[c] is None]
        targets = open_goals if open_goals else (unfilled_goals if unfilled_goals else list(goal))
        tip = self._goal_tip(goal) if goal else None

        # 1. Keep pieces inside the goal once they arrive
        non_leaving = [
            m for m in legal_moves if not (m[0] in goal and m[1] not in goal)
        ]
        pool = non_leaving if non_leaving else legal_moves

        # 2. Immediately take any move that brings an outside piece INTO the goal
        #    (prefers highest hops, then deepest landing spot; catches wins too)
        entering = [m for m in pool if m[0] not in goal and m[1] in goal]
        if entering:
            return max(
                entering,
                key=lambda m: (
                    self.count_hops(m[0], m[1], board),
                    -self._hex_distance(m[1], tip) if tip else 0,
                ),
            )

        outside_moves = [m for m in pool if m[0] not in goal]
        inside_moves = [m for m in pool if m[0] in goal]

        # Precompute goal progress for outside and inside moves
        advancing_outside = [
            m for m in outside_moves
            if targets and self._goal_gain(m[0], m[1], targets) > 0
        ]
        deeper_inside = [
            m for m in inside_moves
            if tip is not None
            and self._hex_distance(m[1], tip) < self._hex_distance(m[0], tip)
        ]

        # 3. Choose candidate pool so inside pieces don't steal turns from stragglers
        scoring_for_tip = False
        if outside_moves:
            if len(unfilled_goals) <= 3 and advancing_outside:
                # Endgame: drive the last outside piece(s) straight toward open slots
                pool = advancing_outside
            elif not advancing_outside and deeper_inside:
                # Front row is blocking the open middle/tip slot: shift strictly deeper
                # to bubble the empty space out to the front row
                pool = deeper_inside
                scoring_for_tip = True
            else:
                # Opening/midgame (or routing around a blocker): keep all outside moves
                # so multi-hops can still compete with single-step progress
                pool = outside_moves
        elif deeper_inside:
            pool = deeper_inside
            scoring_for_tip = True

        # 4. Prefer moves leading to least-visited states to break any lingering loops
        visit_scored = []
        for m in pool:
            next_state = (own_pieces - {m[0]}) | {m[1]}
            visit_scored.append((self.state_visits.get(next_state, 0), m))
        min_visits = min(v for v, _ in visit_scored)
        pool = [m for v, m in visit_scored if v == min_visits]

        # 5. Score remaining candidates with BOTH hops and goal progress
        scored_moves = []
        for move in pool:
            from_node, to_node = move
            hops = self.count_hops(from_node, to_node, board)
            if scoring_for_tip and tip is not None:
                gain = self._hex_distance(from_node, tip) - self._hex_distance(to_node, tip)
            elif targets:
                gain = self._goal_gain(from_node, to_node, targets)
            else:
                gain = 0
            score = self.hop_weight * hops + self.goal_weight * gain
            scored_moves.append((move, score))

        best_score = max(score for _, score in scored_moves)
        best_moves = [move for move, score in scored_moves if score == best_score]
        other_moves = [(move, score) for move, score in scored_moves if score < best_score]

        # Default to best combined score; anneal occasionally to escape local traps
        chosen = random.choice(best_moves)
        if other_moves:
            alt_move, alt_score = random.choice(other_moves)
            delta = alt_score - best_score  # Negative
            if random.random() < math.exp(delta / self.temperature):
                chosen = alt_move

        self.temperature = max(self.min_temp, self.temperature * self.cooling_rate)
        return chosen