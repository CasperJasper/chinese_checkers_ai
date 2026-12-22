from collections import deque

# ==============================================================================
# 1. PLAYERS, ZONES & DIRECTIONS (No Pygame / UI imports here)
# ==============================================================================
PLAYER_RED = "Player Red"
PLAYER_BLUE = "Player Blue"

# Each zone represents one of the 6 triangular points of the star board.
# Every triangle holds exactly 10 spaces (rows of 4, 3, 2, and 1).
# Flip "active": True on additional zones later to scale up to 3-6 players.
BOARD_ZONES = {
    "Top":          {"active": True,  "owner": PLAYER_RED},
    "Bottom":       {"active": True,  "owner": PLAYER_BLUE},
    "Top-Right":    {"active": False, "owner": "Player Orange"},
    "Bottom-Left":  {"active": False, "owner": "Player Green"},
    "Top-Left":     {"active": False, "owner": "Player Yellow"},
    "Bottom-Right": {"active": False, "owner": "Player Pink"},
}

# Maps each starting triangle to the opposite triangle a player must fill to win
OPPOSITE_ZONES = {
    "Top": "Bottom",
    "Bottom": "Top",
    "Top-Right": "Bottom-Left",
    "Bottom-Left": "Top-Right",
    "Top-Left": "Bottom-Right",
    "Bottom-Right": "Top-Left",
}

# All 6 adjacent step directions in axial (q, r) coordinates:
# East, West, South-East, North-West, North-East, South-West
HEX_DIRECTIONS = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, -1), (-1, 1)]


# ==============================================================================
# 2. PURE COORDINATE HELPERS
# ==============================================================================
def classify_node_zone(q: int, r: int) -> str:
    """
    Determines which region of the Chinese Checkers board a valid (q, r) space
    belongs to: one of the 6 outer home triangles or "Center" (main hexagon).
    In cube coordinates, s = -q - r.
    """
    s = -q - r
    if r < -4:
        return "Top"
    if r > 4:
        return "Bottom"
    if q > 4:
        return "Top-Right"
    if q < -4:
        return "Bottom-Left"
    if s > 4:
        return "Top-Left"
    if s < -4:
        return "Bottom-Right"
    return "Center"


def generate_board_nodes() -> set[tuple[int, int]]:
    """
    Generates all 121 valid (q, r) coordinates on a standard Chinese Checkers
    star board (no pixel conversion—pure logical coordinates).

    Geometry breakdown (using q + r + s = 0):
    - Triangle 1 (pointing UP, tip at r = -8):   q <= 4 and s <= 4 and r <= 4  (91 nodes)
    - Triangle 2 (pointing DOWN, tip at r = +8): q >= -4 and s >= -4 and r >= -4 (91 nodes)
    - Overlap: 61-space center hexagon (|q|<=4, |r|<=4, |s|<=4)
    - Union: 91 + 91 - 61 = 121 spaces (10 spaces per outer triangle)
    """
    nodes: set[tuple[int, int]] = set()
    for q in range(-8, 9):
        for r in range(-8, 9):
            s = -q - r
            in_triangle_1 = (q <= 4 and s <= 4 and r <= 4)
            in_triangle_2 = (q >= -4 and s >= -4 and r >= -4)
            if in_triangle_1 or in_triangle_2:
                nodes.add((q, r))
    return nodes


# ==============================================================================
# 3. BOARD STATE CLASS
# ==============================================================================
class Board:
    """
    Maintains the complete logical state of a Chinese Checkers match.
    Can be instantiated and called independently of Pygame (for tests, CLI, AI).
    """

    def __init__(self):
        # Static geometry shared across resets and copies (treat as read-only)
        self.nodes: set[tuple[int, int]] = generate_board_nodes()

        # Ordered list of active players (currently [PLAYER_RED, PLAYER_BLUE])
        self.active_players: list[str] = [
            cfg["owner"] for cfg in BOARD_ZONES.values() if cfg["active"]
        ]

        # Precompute the 10 goal (q, r) coordinates each active player must fill
        self.goal_nodes: dict[str, set[tuple[int, int]]] = {}
        for zone_name, cfg in BOARD_ZONES.items():
            if cfg["active"]:
                target_zone = OPPOSITE_ZONES[zone_name]
                self.goal_nodes[cfg["owner"]] = {
                    coord
                    for coord in self.nodes
                    if classify_node_zone(*coord) == target_zone
                }

        # Turn/match state
        self.starter_index: int = 0
        self.starting_player: str = self.active_players[self.starter_index]
        self.current_turn: str = self.starting_player
        self.winner: str | None = None

        # Dynamic board tracking structures
        # board_state[(q, r)] -> player name (e.g. "Player Red") or None
        self.board_state: dict[tuple[int, int], str | None] = {}
        # Fast O(1) lookup set of every occupied (q, r) coordinate
        self.occupied_positions: set[tuple[int, int]] = set()
        # Stack of (from_node, to_node, player) moves for Undo
        self.move_history: list[tuple[tuple[int, int], tuple[int, int], str]] = []

        self.reset()

    # --------------------------------------------------------------------------
    # Lifecycle & Copying
    # --------------------------------------------------------------------------
    def reset(self):
        """
        Resets all pieces to their starting triangles, clears history/winner,
        and sets the current turn to self.starting_player.
        """
        self.board_state = {coord: None for coord in self.nodes}

        for coord in self.nodes:
            zone = classify_node_zone(*coord)
            if zone in BOARD_ZONES and BOARD_ZONES[zone]["active"]:
                self.board_state[coord] = BOARD_ZONES[zone]["owner"]

        self.occupied_positions = {
            coord for coord, occupant in self.board_state.items() if occupant is not None
        }
        self.move_history.clear()
        self.winner = None
        self.current_turn = self.starting_player

    def forfeit_and_restart(self):
        """
        Rotates who moves first among active players and resets the board.
        """
        self.starter_index = (self.starter_index + 1) % len(self.active_players)
        self.starting_player = self.active_players[self.starter_index]
        self.reset()

    def copy(self) -> "Board":
        """
        Returns an independent copy of the current board state (useful for
        simulating hypothetical moves without altering the live match).
        """
        clone = Board.__new__(Board)
        # Immutable / read-only geometry can be safely shared
        clone.nodes = self.nodes
        clone.active_players = self.active_players
        clone.goal_nodes = self.goal_nodes
        # Mutable match state is copied cleanly
        clone.starter_index = self.starter_index
        clone.starting_player = self.starting_player
        clone.current_turn = self.current_turn
        clone.winner = self.winner
        clone.board_state = self.board_state.copy()
        clone.occupied_positions = self.occupied_positions.copy()
        clone.move_history = self.move_history.copy()
        return clone

    # --------------------------------------------------------------------------
    # Query / Inspection Helpers
    # --------------------------------------------------------------------------
    def get_piece_at(self, coord: tuple[int, int]) -> str | None:
        """Returns the player owning the piece at coord, or None if empty/invalid."""
        return self.board_state.get(coord)

    def get_player_pieces(self, player: str) -> list[tuple[int, int]]:
        """Returns a list of all (q, r) coordinates currently held by player."""
        return [
            coord for coord, occupant in self.board_state.items() if occupant == player
        ]

    def get_valid_moves(self, start_node: tuple[int, int]) -> list[tuple[int, int]]:
        """
        Computes every legal destination (q, r) reachable from start_node:
          1. Single-step moves to any empty directly adjacent space.
          2. Single or chained jumps over any occupied neighbor into the empty
             slot directly beyond it (computed via BFS).
        Returns a list of destination (q, r) tuples.
        """
        start_q, start_r = start_node
        valid_moves: list[tuple[int, int]] = []

        # 1. Single-step adjacent moves (cannot be chained with jumps)
        for dq, dr in HEX_DIRECTIONS:
            adj = (start_q + dq, start_r + dr)
            if adj in self.nodes and adj not in self.occupied_positions:
                valid_moves.append(adj)

        # 2. Single & chained jumps (BFS)
        # Keeping visited as a set prevents infinite loops & duplicate landings
        visited: set[tuple[int, int]] = {start_node}
        queue = deque([start_node])

        while queue:
            cur_q, cur_r = queue.popleft()
            for dq, dr in HEX_DIRECTIONS:
                mid = (cur_q + dq, cur_r + dr)           # Piece being jumped over
                land = (cur_q + 2 * dq, cur_r + 2 * dr)  # Landing slot beyond it

                # mid != start_node stops jumping over the slot just vacated
                if mid in self.occupied_positions and mid != start_node:
                    if (
                        land in self.nodes
                        and land not in self.occupied_positions
                        and land not in visited
                    ):
                        visited.add(land)
                        valid_moves.append(land)
                        queue.append(land)

        return valid_moves

    def get_all_valid_moves(
        self, player: str | None = None
    ) -> list[list[tuple[int, int]]]:
        """
        Returns a nested list of every legal move for player as
        [from_node, to_node] pairs, where each node is a (q, r) tuple.
        Can be called for ANY player even when it is not their turn.
        Defaults to self.current_turn if no player is passed.
        """
        if player is None:
            player = self.current_turn

        all_moves: list[list[tuple[int, int]]] = []
        for coord, occupant in self.board_state.items():
            if occupant != player:
                continue
            for dest in self.get_valid_moves(coord):
                all_moves.append([coord, dest])

        return all_moves

    def check_winner(self, player: str) -> bool:
        """
        Returns True when every space in player's opposite target triangle
        is occupied by that player's own pieces.
        """
        target_coords = self.goal_nodes.get(player)
        if not target_coords:
            return False
        return all(self.board_state[coord] == player for coord in target_coords)

    # --------------------------------------------------------------------------
    # State Mutation Methods
    # --------------------------------------------------------------------------
    def switch_turn(self):
        """Advances self.current_turn to the next active player."""
        idx = self.active_players.index(self.current_turn)
        self.current_turn = self.active_players[(idx + 1) % len(self.active_players)]

    def make_move(
        self,
        from_node: tuple[int, int],
        to_node: tuple[int, int],
        validate: bool = True,
    ) -> tuple[bool, str]:
        """
        Executes a move for self.current_turn if legal, updates board_state and
        occupied_positions, records move_history, checks win state, and switches
        the turn.

        Returns (success, status_message).
        """
        if self.winner is not None:
            return False, f"Game over: {self.winner} already won."

        if from_node not in self.nodes or to_node not in self.nodes:
            return False, "Move coordinate is outside the board."

        if self.board_state[from_node] != self.current_turn:
            return False, f"It is {self.current_turn}'s turn."

        if to_node in self.occupied_positions:
            return False, f"Destination {to_node} is already occupied."

        if validate and to_node not in self.get_valid_moves(from_node):
            return False, f"Invalid move: cannot reach {to_node}."

        # Apply move to BOTH tracking structures
        moved_player = self.current_turn
        self.board_state[from_node] = None
        self.board_state[to_node] = moved_player
        self.occupied_positions.discard(from_node)
        self.occupied_positions.add(to_node)

        # Save to history stack so Undo can revert it
        self.move_history.append((from_node, to_node, moved_player))

        # Check win condition BEFORE switching turns
        if self.check_winner(moved_player):
            self.winner = moved_player
            return True, f"{moved_player} wins! Click anywhere to restart."

        self.switch_turn()
        return True, f"{moved_player} moved {from_node} -> {to_node}"

    def undo_last_move(self) -> tuple[tuple[int, int], tuple[int, int], str] | None:
        """
        Reverts the most recent move, clears any winner flag, and returns the
        turn back to the player who made that move.
        Returns (from_node, to_node, player) or None if there is nothing to undo.
        """
        if not self.move_history:
            return None

        from_node, to_node, player = self.move_history.pop()
        self.board_state[from_node] = player
        self.board_state[to_node] = None
        self.occupied_positions.discard(to_node)
        self.occupied_positions.add(from_node)

        self.current_turn = player
        self.winner = None
        return (from_node, to_node, player)