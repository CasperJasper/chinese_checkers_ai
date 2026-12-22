import math
import sys
import pygame
from collections import deque

# ==============================================================================
# 1. WINDOW & LAYOUT CONSTANTS (Compact 1040x700 fit)
# ==============================================================================
WINDOW_WIDTH = 1040
WINDOW_HEIGHT = 700
BOARD_AREA_WIDTH = 720          # Left side of the window dedicated to the board
SIDEBAR_WIDTH = WINDOW_WIDTH - BOARD_AREA_WIDTH  # Right side (320px) for controls
FPS = 60

# Center coordinates for the star board inside the left 720x700 area
BOARD_CENTER_X = BOARD_AREA_WIDTH // 2
BOARD_CENTER_Y = 375            # Centered vertically below the top status banner

# Spacing and sizing (balanced so the whole star fits cleanly with large hitboxes)
NODE_SPACING = 36               # Distance in pixels between adjacent board spaces
SQUARE_SIZE = 9                 # Size of the black squares representing board spaces
PIECE_RADIUS = 14               # Radius of the 2D circular game pieces (28px wide)
CLICK_RADIUS = 17               # Forgiving hitbox radius when clicking a space/piece

# Line thicknesses
GRID_LINE_WIDTH = 2             # Thin black lines connecting adjacent board spaces
BORDER_LINE_WIDTH = 5           # Thick black lines for outer star & home borders


# ==============================================================================
# 2. COLOR PALETTE (Slate Grey Window + Modified Rubik's Cube Home Colors)
# ==============================================================================
# Neutral cool-slate greys pair cleanly with all 6 saturated home colors
COLOR_WINDOW_BG = (58, 63, 71)          # Main window background grey
COLOR_SIDEBAR_BG = (44, 48, 55)         # Slightly darker grey for right button panel
COLOR_SIDEBAR_DIVIDER = (30, 33, 38)    # Line separating board area and sidebar

# Main center hexagon and line colors
COLOR_BOARD_WHITE = (255, 255, 255)     # Center hexagon background
COLOR_BLACK = (0, 0, 0)                 # Grid lines, squares, and thick borders

# Home triangle background colors (Modified Rubik's Cube Opposite Pairs):
#   Pair 1 (Top vs. Bottom):         Red <-> Blue  (adjusted from Red <-> Orange)
#   Pair 2 (Top-Right vs. Bot-Left): Orange <-> Green
#   Pair 3 (Top-Left vs. Bot-Right): Yellow <-> Pink (adjusted from Yellow <-> White)
COLOR_HOME_RED = (225, 65, 65)
COLOR_HOME_BLUE = (65, 125, 225)
COLOR_HOME_ORANGE = (240, 145, 50)
COLOR_HOME_GREEN = (75, 185, 95)
COLOR_HOME_YELLOW = (242, 212, 65)
COLOR_HOME_PINK = (242, 145, 185)

# 2D Piece colors (Darker shades so pieces stand out clearly on their home triangles)
COLOR_PIECE_RED = (135, 15, 15)         # Darker red for Player Red
COLOR_PIECE_BLUE = (15, 45, 145)        # Darker blue for Player Blue
COLOR_PIECE_ORANGE = (165, 75, 10)      # Ready for 6-player scaling
COLOR_PIECE_GREEN = (20, 105, 40)       # Ready for 6-player scaling
COLOR_PIECE_YELLOW = (165, 130, 10)     # Ready for 6-player scaling
COLOR_PIECE_PINK = (170, 55, 105)       # Ready for 6-player scaling

# Selection & UI colors
COLOR_SELECT_RING = (255, 215, 0)       # Gold highlight ring around selected piece
COLOR_TEXT_LIGHT = (240, 242, 245)      # Off-white UI text
COLOR_TEXT_MUTED = (175, 182, 192)      # Secondary UI text
COLOR_BTN_UNDO = (78, 86, 98)
COLOR_BTN_UNDO_HOVER = (98, 108, 122)
COLOR_BTN_FORFEIT = (175, 55, 55)
COLOR_BTN_FORFEIT_HOVER = (200, 70, 70)
COLOR_VALID_MOVE = (46, 204, 113)       # Green highlight for valid move targets




# ==============================================================================
# 3. PLAYER & ZONE CONFIGURATION (10 Pieces per Active Player, Scalable to 6)
# ==============================================================================
PLAYER_RED = "Player Red"
PLAYER_BLUE = "Player Blue"

# Each zone represents one of the 6 triangular points of the star board.
# Each triangle holds exactly 10 spaces (rows of 4, 3, 2, and 1).
BOARD_ZONES = {
    "Top": {
        "active": True,
        "owner": PLAYER_RED,
        "bg_color": COLOR_HOME_RED,
        "piece_color": COLOR_PIECE_RED,
    },
    "Bottom": {
        "active": True,
        "owner": PLAYER_BLUE,
        "bg_color": COLOR_HOME_BLUE,
        "piece_color": COLOR_PIECE_BLUE,
    },
    "Top-Right": {
        "active": False,
        "owner": "Player Orange",
        "bg_color": COLOR_HOME_ORANGE,
        "piece_color": COLOR_PIECE_ORANGE,
    },
    "Bottom-Left": {
        "active": False,
        "owner": "Player Green",
        "bg_color": COLOR_HOME_GREEN,
        "piece_color": COLOR_PIECE_GREEN,
    },
    "Top-Left": {
        "active": False,
        "owner": "Player Yellow",
        "bg_color": COLOR_HOME_YELLOW,
        "piece_color": COLOR_PIECE_YELLOW,
    },
    "Bottom-Right": {
        "active": False,
        "owner": "Player Pink",
        "bg_color": COLOR_HOME_PINK,
        "piece_color": COLOR_PIECE_PINK,
    },
}

# Maps each starting triangle to the opposite triangle that player must fill
OPPOSITE_ZONES = {
    "Top": "Bottom",
    "Bottom": "Top",
    "Top-Right": "Bottom-Left",
    "Bottom-Left": "Top-Right",
    "Top-Left": "Bottom-Right",
    "Bottom-Right": "Top-Left",
}

# Quick lookup mapping player names to their piece color
PLAYER_PIECE_COLORS = {
    cfg["owner"]: cfg["piece_color"] for cfg in BOARD_ZONES.values()
}


# ==============================================================================
# 4. COORDINATE & GEOMETRY HELPER FUNCTIONS
# ==============================================================================
def hex_to_pixel(q: float, r: float) -> tuple[float, float]:
    """
    Converts axial hex coordinates (q, r) into screen pixel coordinates (x, y).
    Pointy-top hex orientation aligns the Top and Bottom triangles vertically.
    """
    x = BOARD_CENTER_X + NODE_SPACING * (q + r / 2.0)
    y = BOARD_CENTER_Y + NODE_SPACING * (math.sqrt(3) / 2.0 * r)
    return (x, y)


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


def generate_board_nodes() -> dict[tuple[int, int], tuple[float, float]]:
    """
    Generates all 121 valid (q, r) coordinates on a standard Chinese Checkers
    star board and precomputes their (x, y) pixel positions.

    Geometry breakdown (using q + r + s = 0):
    - Triangle 1 (pointing UP, tip at r = -8):   q <= 4 and s <= 4 and r <= 4  (91 nodes)
    - Triangle 2 (pointing DOWN, tip at r = +8): q >= -4 and s >= -4 and r >= -4 (91 nodes)
    - Their overlap is the 61-space center hexagon (|q|<=4, |r|<=4, |s|<=4).
    - Union: 91 + 91 - 61 = 121 total spaces (10 spaces per outer triangle).
    """
    nodes = {}
    for q in range(-8, 9):
        for r in range(-8, 9):
            s = -q - r
            in_triangle_1 = (q <= 4 and s <= 4 and r <= 4)
            in_triangle_2 = (q >= -4 and s >= -4 and r >= -4)
            if in_triangle_1 or in_triangle_2:
                nodes[(q, r)] = hex_to_pixel(q, r)
    return nodes


def get_region_polygons() -> tuple[list[tuple[float, float]], dict[str, list[tuple[float, float]]]]:
    """
    Computes exact polygon vertices (in pixel coordinates) for:
      1. The central white hexagon (main board)
      2. Each of the 6 colored outer triangular player homes
    """
    # All 6 adjacent step directions in axial (q, r) coordinates:
    # East, West, South-East, North-West, North-East, South-West


    hex_corners_qr = [
        (0.0, -4.5),    # Top-Left corner of center hex
        (4.5, -4.5),    # Top-Right corner of center hex
        (4.5, 0.0),     # Right corner of center hex
        (0.0, 4.5),     # Bottom-Right corner of center hex
        (-4.5, 4.5),    # Bottom-Left corner of center hex
        (-4.5, 0.0),    # Left corner of center hex
    ]
    center_hex_poly = [hex_to_pixel(q, r) for q, r in hex_corners_qr]

    triangles_qr = {
        "Top":          [(0.0, -4.5), (4.5, -4.5), (4.5, -9.0)],
        "Top-Right":    [(4.5, -4.5), (4.5, 0.0),  (9.0, -4.5)],
        "Bottom-Right": [(4.5, 0.0),  (0.0, 4.5),  (4.5, 4.5)],
        "Bottom":       [(0.0, 4.5),  (-4.5, 4.5), (-4.5, 9.0)],
        "Bottom-Left":  [(-4.5, 4.5), (-4.5, 0.0), (-9.0, 4.5)],
        "Top-Left":     [(-4.5, 0.0), (0.0, -4.5), (-4.5, -4.5)],
    }
    triangle_polys = {
        zone: [hex_to_pixel(q, r) for q, r in pts]
        for zone, pts in triangles_qr.items()
    }

    HEX_DIRECTIONS = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, -1), (-1, 1)]
    return center_hex_poly, triangle_polys

HEX_DIRECTIONS = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, -1), (-1, 1)]

# ==============================================================================
# 5. MAIN GAME CONTROLLER CLASS
# ==============================================================================
class ChineseCheckersFramework:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
        pygame.display.set_caption("Chinese Checkers - Board Framework (Red vs Blue)")
        self.clock = pygame.time.Clock()

        # Fonts for header, buttons, and debug readouts
        self.font_title = pygame.font.SysFont("arial", 24, bold=True)
        self.font_subtitle = pygame.font.SysFont("arial", 18, bold=True)
        self.font_body = pygame.font.SysFont("arial", 15)
        self.font_small = pygame.font.SysFont("arial", 13)

        # Precompute static board geometry
        self.nodes = generate_board_nodes()  # {(q, r): (pixel_x, pixel_y)}
        # Precompute the 10 target (q, r) coordinates each active player must fill
        self.goal_nodes: dict[str, set[tuple[int, int]]] = {}
        for zone_name, cfg in BOARD_ZONES.items():
            if cfg["active"]:
                target_zone = OPPOSITE_ZONES[zone_name]
                self.goal_nodes[cfg["owner"]] = {
                    coord
                    for coord in self.nodes
                    if classify_node_zone(*coord) == target_zone
                }
        self.center_hex_poly, self.triangle_polys = get_region_polygons()
        self.grid_edges = self._build_grid_edges()

        # Define clickable UI buttons inside the right-hand sidebar
        btn_x = BOARD_AREA_WIDTH + 30
        btn_width = SIDEBAR_WIDTH - 60
        btn_height = 44
        self.undo_button_rect = pygame.Rect(btn_x, 165, btn_width, btn_height)
        self.forfeit_button_rect = pygame.Rect(btn_x, 222, btn_width, btn_height)

        # Match state tracking
        self.starting_player = PLAYER_RED   # Alternates every time Forfeit/Restart is clicked
        self.current_turn = self.starting_player
        self.winner = None                  # Placeholder for future win-condition logic
        self.selected_node = None           # Currently clicked (q, r) piece coordinate
        self.move_history = []              # Stack of (from_node, to_node, player) for Undo
        self.debug_message = "Click a Red piece to select it."

        # Dictionary tracking what is at every board position:
        # board_state[(q, r)] -> "Player Red", "Player Blue", or None
        self.board_state: dict[tuple[int, int], str | None] = {}
        # Set of all (q, r) coordinates currently holding ANY piece
        self.occupied_positions: set[tuple[int, int]] = set()
        # Cached valid destinations for whichever piece is currently selected
        # Cached valid destinations for whichever piece is currently selected
        self.valid_moves: list[tuple[int, int]] = []
        self.reset_board_pieces()

    def _build_grid_edges(self) -> list[tuple[tuple[float, float], tuple[float, float]]]:
        """
        Finds all unique pairs of adjacent board spaces so we can draw the
        black connecting lines cleanly in a single pass.
        """
        directions = [(1, 0), (0, 1), (1, -1)]
        edges = []
        for (q, r), pos1 in self.nodes.items():
            for dq, dr in directions:
                neighbor = (q + dq, r + dr)
                if neighbor in self.nodes:
                    edges.append((pos1, self.nodes[neighbor]))
        return edges

    def reset_board_pieces(self):
        """
        Clears the board and places 10 pieces inside each active player's
        colored home triangle.
        """
        self.board_state = {coord: None for coord in self.nodes}

        # Fill the 10 spaces inside each active player's home triangle
        for coord in self.nodes:
            zone = classify_node_zone(*coord)
            if zone in BOARD_ZONES and BOARD_ZONES[zone]["active"]:
                self.board_state[coord] = BOARD_ZONES[zone]["owner"]

        # Rebuild occupied set from the starting board layout
        self.occupied_positions = {
            coord for coord, occupant in self.board_state.items() if occupant is not None
        }
        self.valid_moves.clear()

        self.selected_node = None
        self.move_history.clear()
        self.winner = None

    def switch_turn(self):
        """Switches the active turn between Player Red and Player Blue."""
        if self.current_turn == PLAYER_RED:
            self.current_turn = PLAYER_BLUE
        else:
            self.current_turn = PLAYER_RED

    def check_winner(self, player: str) -> bool:
        """
        Returns True when every space in the player's opposite target triangle
        is occupied by that player's own pieces.
        """
        target_coords = self.goal_nodes.get(player)
        if not target_coords:
            return False
        return all(self.board_state[coord] == player for coord in target_coords)

    def undo_last_move(self):
        """
        Reverts the most recent move using the move_history stack and returns
        the turn back to the player who made that move.
        """
        if not self.move_history:
            self.debug_message = "Nothing to undo."
            return

        from_node, to_node, player = self.move_history.pop()
        self.board_state[from_node] = player
        self.board_state[to_node] = None
        self.current_turn = player
        self.occupied_positions.discard(to_node)
        self.occupied_positions.add(from_node)
        self.valid_moves.clear()
        self.selected_node = None
        self.debug_message = f"Undid {player}: {to_node} -> {from_node}"

    def forfeit_and_restart(self):
        """
        Restarts the board and alternates who goes first between
        Player Red and Player Blue.
        """
        if self.starting_player == PLAYER_RED:
            self.starting_player = PLAYER_BLUE
        else:
            self.starting_player = PLAYER_RED

        self.reset_board_pieces()
        self.current_turn = self.starting_player
        self.debug_message = f"Match restarted! {self.starting_player} goes first."

    def get_clicked_node(self, mouse_pos: tuple[int, int]) -> tuple[int, int] | None:
        """
        Returns the (q, r) board coordinate under the mouse cursor if within
        CLICK_RADIUS, or None if the user clicked empty background space.
        """
        mx, my = mouse_pos
        closest_node = None
        closest_dist = float("inf")

        for coord, (nx, ny) in self.nodes.items():
            dist = math.hypot(mx - nx, my - ny)
            if dist <= CLICK_RADIUS and dist < closest_dist:
                closest_dist = dist
                closest_node = coord

        return closest_node

    def get_valid_moves(self, start_node: tuple[int, int]) -> list[tuple[int, int]]:
        """
        Computes every legal destination (q, r) from start_node and returns them
        as a list of coordinate tuples:
          1. Single-step moves to any empty directly adjacent space.
          2. Jump moves over any occupied neighbor into the empty space directly
             behind it, chained via BFS so multi-hop turns work automatically.
        """
        start_q, start_r = start_node
        valid_moves: list[tuple[int, int]] = []

        # --- 1. Single-step adjacent moves (cannot be chained with jumps) ---
        for dq, dr in HEX_DIRECTIONS:
            adj = (start_q + dq, start_r + dr)
            if adj in self.nodes and adj not in self.occupied_positions:
                valid_moves.append(adj)

        # --- 2. Single & chained jumps (BFS) ---
        # Keep visited as a set so jump chains never loop back or duplicate landings
        visited: set[tuple[int, int]] = {start_node}
        queue = deque([start_node])

        while queue:
            cur_q, cur_r = queue.popleft()
            for dq, dr in HEX_DIRECTIONS:
                mid = (cur_q + dq, cur_r + dr)           # Piece being jumped over
                land = (cur_q + 2 * dq, cur_r + 2 * dr)  # Landing slot beyond it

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
        Returns a nested list of every legal move for the specified player as
        [from_node, to_node] pairs, where each node is a (q, r) tuple.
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

    def handle_board_click(self, clicked_node: tuple[int, int]):
        """
        Handles piece selection and enforces legal moves using self.valid_moves
        and self.occupied_positions.
        """
        if self.winner is not None:
            return
        occupant = self.board_state[clicked_node]

        # Case 1: Clicked one of the current player's own pieces
        if occupant == self.current_turn:
            if self.selected_node == clicked_node:
                self.selected_node = None
                self.valid_moves.clear()
                self.debug_message = f"Deselected piece at {clicked_node}."
            else:
                self.selected_node = clicked_node
                self.valid_moves = self.get_valid_moves(clicked_node)
                self.debug_message = (
                    f"Selected {clicked_node} ({len(self.valid_moves)} valid moves)."
                )
            return

        # Case 2: Clicked an empty square while a piece is selected
        if occupant is None and self.selected_node is not None:
            if clicked_node not in self.valid_moves:
                self.debug_message = f"Invalid move: cannot reach {clicked_node}."
                return

            from_node = self.selected_node
            to_node = clicked_node

            # Update board dictionary AND occupied positions tracker
            self.board_state[from_node] = None
            self.board_state[to_node] = self.current_turn
            self.occupied_positions.discard(from_node)
            self.occupied_positions.add(to_node)

            # Record move so Undo can reverse it
            self.move_history.append((from_node, to_node, self.current_turn))

            moved_player = self.current_turn
            self.selected_node = None
            self.valid_moves.clear()

            # Check win condition before switching turns
            if self.check_winner(moved_player):
                self.winner = moved_player
                self.debug_message = f"{moved_player} wins! Click anywhere to restart."

            self.switch_turn()
            self.debug_message = f"{moved_player} moved {from_node} -> {to_node}"
            return

        # Case 3: Feedback for clicking out of turn or clicking empty space first
        if occupant is not None and occupant != self.current_turn:
            self.debug_message = f"Wait! It is {self.current_turn}'s turn."
        else:
            self.debug_message = f"Select a {self.current_turn} piece first."

        # Case 3: Helpful feedback if clicking out of turn or empty space first
        if occupant is not None and occupant != self.current_turn:
            self.debug_message = f"Wait! It is {self.current_turn}'s turn."
        else:
            self.debug_message = f"Select a {self.current_turn} piece first."

    # ==========================================================================
    # 6. RENDERING METHODS
    # ==========================================================================
    def draw_top_banner(self):
        """
        Draws the top header displaying whose turn it is and the winner placeholder.
        """
        turn_color = COLOR_HOME_RED if self.current_turn == PLAYER_RED else COLOR_HOME_BLUE
        pygame.draw.circle(self.screen, turn_color, (38, 28), 10)
        pygame.draw.circle(self.screen, COLOR_BLACK, (38, 28), 10, 2)

        turn_text = "Game Over" if self.winner else f"Turn: {self.current_turn}"
        turn_surface = self.font_title.render(turn_text, True, COLOR_TEXT_LIGHT)
        self.screen.blit(turn_surface, (58, 14))

        # Winner display on the top-right of the board area
        if self.winner:
            winner_label = self.winner
            winner_color = COLOR_SELECT_RING
        else:
            winner_label = "None"
            winner_color = COLOR_TEXT_MUTED

        winner_surface = self.font_subtitle.render(
            f"Winner: {winner_label}", True, winner_color
        )
        winner_rect = winner_surface.get_rect(right=BOARD_AREA_WIDTH - 24, centery=28)
        self.screen.blit(winner_surface, winner_rect)

    def draw_board(self):
        """
        Renders the Chinese Checkers board in back-to-front layers:
          1. White center hexagon and 6 Rubik's-cube-colored outer triangles
          2. Thin black lines connecting adjacent board spaces
          3. Thick black borders around the outer star and between homes & main board
          4. Black squares at every board position
          5. 2D circular pieces + gold selection highlight ring
        """
        # Layer 1: Fill center hexagon (white) and all 6 colored outer triangles
        pygame.draw.polygon(self.screen, COLOR_BOARD_WHITE, self.center_hex_poly)
        for zone_name, poly_pts in self.triangle_polys.items():
            fill_color = BOARD_ZONES[zone_name]["bg_color"]
            pygame.draw.polygon(self.screen, fill_color, poly_pts)

        # Layer 2: Thin black lines connecting neighboring spaces
        for start_pos, end_pos in self.grid_edges:
            pygame.draw.line(self.screen, COLOR_BLACK, start_pos, end_pos, GRID_LINE_WIDTH)

        # Layer 3a: Thick black borders separating the 6 player homes from the main board
        pygame.draw.polygon(
            self.screen, COLOR_BLACK, self.center_hex_poly, BORDER_LINE_WIDTH
        )

        # Layer 3b: Thick black outer border along the exterior edges of all 6 triangles
        for poly_pts in self.triangle_polys.values():
            base_left, base_right, tip = poly_pts
            pygame.draw.line(self.screen, COLOR_BLACK, base_left, tip, BORDER_LINE_WIDTH)
            pygame.draw.line(self.screen, COLOR_BLACK, base_right, tip, BORDER_LINE_WIDTH)

        # Layer 4: Black squares marking every board space
        half_sq = SQUARE_SIZE // 2
        for (px, py) in self.nodes.values():
            sq_rect = pygame.Rect(
                int(px - half_sq), int(py - half_sq), SQUARE_SIZE, SQUARE_SIZE
            )
            pygame.draw.rect(self.screen, COLOR_BLACK, sq_rect)

        # Layer 5: 2D Game Pieces (Darker Red and Darker Blue)
        for coord, occupant in self.board_state.items():
            if occupant is None:
                continue

            px, py = self.nodes[coord]
            center = (int(px), int(py))

            # Draw gold highlight ring if this piece is currently selected
            if coord == self.selected_node:
                pygame.draw.circle(self.screen, COLOR_SELECT_RING, center, PIECE_RADIUS + 4, 3)

            piece_color = PLAYER_PIECE_COLORS.get(occupant, COLOR_PIECE_RED)
            pygame.draw.circle(self.screen, piece_color, center, PIECE_RADIUS)
            pygame.draw.circle(self.screen, COLOR_BLACK, center, PIECE_RADIUS, 2)

    def draw_sidebar(self):
        """
        Renders the extra panel on the right containing game status, debug info,
        and the Undo and Forfeit (Restart) buttons.
        """
        sidebar_rect = pygame.Rect(BOARD_AREA_WIDTH, 0, SIDEBAR_WIDTH, WINDOW_HEIGHT)
        pygame.draw.rect(self.screen, COLOR_SIDEBAR_BG, sidebar_rect)
        pygame.draw.line(
            self.screen,
            COLOR_SIDEBAR_DIVIDER,
            (BOARD_AREA_WIDTH, 0),
            (BOARD_AREA_WIDTH, WINDOW_HEIGHT),
            3,
        )

        x_pad = BOARD_AREA_WIDTH + 22
        mouse_pos = pygame.mouse.get_pos()

        # Section Title
        header = self.font_title.render("Controls & Info", True, COLOR_TEXT_LIGHT)
        self.screen.blit(header, (x_pad, 18))

        # Match metadata (Starter alternation, move counter, and 10-piece verification)
        starter_txt = self.font_body.render(
            f"First Move: {self.starting_player}", True, COLOR_TEXT_MUTED
        )
        moves_txt = self.font_body.render(
            f"Moves Recorded: {len(self.move_history)}", True, COLOR_TEXT_MUTED
        )
        red_count = sum(1 for v in self.board_state.values() if v == PLAYER_RED)
        blue_count = sum(1 for v in self.board_state.values() if v == PLAYER_BLUE)
        pieces_txt = self.font_body.render(
            f"Pieces Tracked: Red ({red_count}) | Blue ({blue_count})",
            True,
            COLOR_TEXT_MUTED,
        )

        self.screen.blit(starter_txt, (x_pad, 64))
        self.screen.blit(moves_txt, (x_pad, 90))
        self.screen.blit(pieces_txt, (x_pad, 116))

        # --- UNDO BUTTON ---
        undo_hovered = self.undo_button_rect.collidepoint(mouse_pos)
        undo_color = COLOR_BTN_UNDO_HOVER if undo_hovered else COLOR_BTN_UNDO
        pygame.draw.rect(self.screen, undo_color, self.undo_button_rect, border_radius=8)
        pygame.draw.rect(self.screen, COLOR_BLACK, self.undo_button_rect, 2, border_radius=8)

        undo_label = self.font_subtitle.render("Undo Move", True, COLOR_TEXT_LIGHT)
        self.screen.blit(undo_label, undo_label.get_rect(center=self.undo_button_rect.center))

        # --- FORFEIT (RESTART) BUTTON ---
        forfeit_hovered = self.forfeit_button_rect.collidepoint(mouse_pos)
        forfeit_color = COLOR_BTN_FORFEIT_HOVER if forfeit_hovered else COLOR_BTN_FORFEIT
        pygame.draw.rect(self.screen, forfeit_color, self.forfeit_button_rect, border_radius=8)
        pygame.draw.rect(self.screen, COLOR_BLACK, self.forfeit_button_rect, 2, border_radius=8)

        btn_label = "Play Again" if self.winner else "Forfeit (Restart)"
        forfeit_label = self.font_subtitle.render(btn_label, True, COLOR_TEXT_LIGHT)

        self.screen.blit(
            forfeit_label, forfeit_label.get_rect(center=self.forfeit_button_rect.center)
        )

        # --- DEBUG / SANDBOX STATUS BOX ---
        debug_box = pygame.Rect(x_pad, 292, SIDEBAR_WIDTH - 44, 165)
        pygame.draw.rect(self.screen, (36, 40, 46), debug_box, border_radius=8)
        pygame.draw.rect(self.screen, COLOR_SIDEBAR_DIVIDER, debug_box, 2, border_radius=8)

        dbg_title = self.font_subtitle.render("Debug & Board Tracker", True, COLOR_TEXT_LIGHT)
        self.screen.blit(dbg_title, (x_pad + 12, 304))

        sel_str = str(self.selected_node) if self.selected_node else "None"
        sel_txt = self.font_small.render(f"Selected (q, r): {sel_str}", True, COLOR_TEXT_MUTED)
        self.screen.blit(sel_txt, (x_pad + 12, 334))

        # Wrap debug message neatly inside the box
        words = self.debug_message.split()
        lines, current_line = [], ""
        for word in words:
            test = f"{current_line} {word}".strip()
            if self.font_small.size(test)[0] <= SIDEBAR_WIDTH - 70:
                current_line = test
            else:
                lines.append(current_line)
                current_line = word
        if current_line:
            lines.append(current_line)

        for idx, line in enumerate(lines[:4]):
            msg_surf = self.font_small.render(line, True, COLOR_SELECT_RING)
            self.screen.blit(msg_surf, (x_pad + 12, 362 + idx * 20))

        # Quick usage note at the bottom of the sidebar
        hints = [
            "Sandbox Mode Active:",
            "1. Click your piece to select.",
            "2. Click any black square to move.",
            "3. Forfeit resets & swaps starter.",
        ]
        for idx, hint in enumerate(hints):
            hint_surf = self.font_small.render(hint, True, COLOR_TEXT_MUTED)
            self.screen.blit(hint_surf, (x_pad, 575 + idx * 22))

    # ==========================================================================
    # 7. MAIN GAME LOOP
    # ==========================================================================
    def run(self):
        running = True
        while running:

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN and event.key == pygame.K_w:
                    # Debug shortcut: put all 10 Red pieces in Bottom and trigger win
                    self.board_state = {coord: None for coord in self.nodes}
                    for coord in self.goal_nodes[PLAYER_RED]:
                        self.board_state[coord] = PLAYER_RED
                    self.occupied_positions = set(self.goal_nodes[PLAYER_RED])
                    if self.check_winner(PLAYER_RED):
                        self.winner = PLAYER_RED
                        self.debug_message = f"{PLAYER_RED} wins! Click anywhere to restart."

                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    mouse_pos = event.pos

                    if self.winner is not None:
                        self.forfeit_and_restart()
                        continue

                    # Check sidebar button clicks first
                    if self.undo_button_rect.collidepoint(mouse_pos):
                        self.undo_last_move()
                    elif self.forfeit_button_rect.collidepoint(mouse_pos):
                        self.forfeit_and_restart()
                    else:
                        # Otherwise check if a board space was clicked
                        clicked_node = self.get_clicked_node(mouse_pos)
                        if clicked_node is not None:
                            self.handle_board_click(clicked_node)

            # Render frame
            self.screen.fill(COLOR_WINDOW_BG)
            self.draw_top_banner()
            self.draw_board()
            self.draw_sidebar()

            pygame.display.flip()
            self.clock.tick(FPS)

        pygame.quit()
        sys.exit()


if __name__ == "__main__":
    game = ChineseCheckersFramework()
    game.run()