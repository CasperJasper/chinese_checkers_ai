import math
import sys
import pygame

from agents import random_agent, weighted_mobility_agent
from agents.hop_agent import HopAgent
from gui.board import BOARD_ZONES, PLAYER_BLUE, PLAYER_RED, Board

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

# Spacing and sizing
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
COLOR_WINDOW_BG = (58, 63, 71)
COLOR_SIDEBAR_BG = (44, 48, 55)
COLOR_SIDEBAR_DIVIDER = (30, 33, 38)

COLOR_BOARD_WHITE = (255, 255, 255)
COLOR_BLACK = (0, 0, 0)

# Home triangle background colors (Modified Rubik's Cube Opposite Pairs):
#   Top vs. Bottom:         Red <-> Blue  (adjusted from Red <-> Orange)
#   Top-Right vs. Bot-Left: Orange <-> Green
#   Top-Left vs. Bot-Right: Yellow <-> Pink (adjusted from Yellow <-> White)
ZONE_BG_COLORS = {
    "Top":          (225, 65, 65),    # Red
    "Bottom":       (65, 125, 225),   # Blue
    "Top-Right":    (240, 145, 50),   # Orange
    "Bottom-Left":  (75, 185, 95),    # Green
    "Top-Left":     (242, 212, 65),   # Yellow
    "Bottom-Right": (242, 145, 185),  # Pink
}

# Darker 2D piece colors so pieces contrast sharply with their home triangles
ZONE_PIECE_COLORS = {
    "Top":          (135, 15, 15),    # Dark Red
    "Bottom":       (15, 45, 145),    # Dark Blue
    "Top-Right":    (165, 75, 10),    # Dark Orange
    "Bottom-Left":  (20, 105, 40),    # Dark Green
    "Top-Left":     (165, 130, 10),   # Dark Yellow
    "Bottom-Right": (170, 55, 105),   # Dark Pink
}

# Map player names -> colors (automatically supports all 6 players later)
PLAYER_HOME_COLORS = {
    cfg["owner"]: ZONE_BG_COLORS[zone] for zone, cfg in BOARD_ZONES.items()
}
PLAYER_PIECE_COLORS = {
    cfg["owner"]: ZONE_PIECE_COLORS[zone] for zone, cfg in BOARD_ZONES.items()
}

AGENT_MOBILITY = "Mobility"
AGENT_HOPS = "Hops"
MODE_AI_VS_AI = "AI vs AI"

# Selection, move highlights & UI colors
COLOR_SELECT_RING = (255, 215, 0)       # Gold ring around selected piece
COLOR_VALID_MOVE = (46, 204, 113)       # Green dot for valid move destinations
COLOR_TEXT_LIGHT = (240, 242, 245)
COLOR_TEXT_MUTED = (175, 182, 192)
COLOR_BTN_UNDO = (78, 86, 98)
COLOR_BTN_UNDO_HOVER = (98, 108, 122)
COLOR_BTN_FORFEIT = (175, 55, 55)
COLOR_BTN_FORFEIT_HOVER = (200, 70, 70)
COLOR_BTN_AGENT = (78, 86, 98)
COLOR_BTN_AGENT_HOVER = (98, 108, 122)
COLOR_BTN_AGENT_ACTIVE = (46, 150, 105)
COLOR_BTN_AGENT_ACTIVE_HOVER = (58, 172, 122)


# ==============================================================================
# 3. PIXEL & POLYGON GEOMETRY HELPERS (Rendering only)
# ==============================================================================
def hex_to_pixel(q: float, r: float) -> tuple[float, float]:
    """
    Converts axial hex coordinates (q, r) into screen pixel coordinates (x, y).
    Pointy-top orientation aligns the Top and Bottom triangles vertically.
    """
    x = BOARD_CENTER_X + NODE_SPACING * (q + r / 2.0)
    y = BOARD_CENTER_Y + NODE_SPACING * (math.sqrt(3) / 2.0 * r)
    return (x, y)


def get_region_polygons() -> tuple[list[tuple[float, float]], dict[str, list[tuple[float, float]]]]:
    """
    Computes polygon vertices (in pixels) for the center white hexagon and
    each of the 6 outer colored triangles.
    """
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
    return center_hex_poly, triangle_polys


# ==============================================================================
# 4. PYGAME APPLICATION CLASS
# ==============================================================================
class ChineseCheckersUI:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
        pygame.display.set_caption("Chinese Checkers - Red vs Blue")
        self.clock = pygame.time.Clock()

        # Fonts
        self.font_title = pygame.font.SysFont("arial", 24, bold=True)
        self.font_subtitle = pygame.font.SysFont("arial", 18, bold=True)
        self.font_body = pygame.font.SysFont("arial", 15)
        self.font_small = pygame.font.SysFont("arial", 13)

        # Create the logical board state object from board.py
        self.board = Board()

        # Precompute pixel coordinates and static drawing geometry from self.board.nodes
        self.node_pixels: dict[tuple[int, int], tuple[float, float]] = {
            coord: hex_to_pixel(*coord) for coord in self.board.nodes
        }
        self.center_hex_poly, self.triangle_polys = get_region_polygons()
        self.grid_edges = self._build_grid_edges()

        # Sidebar buttons
        btn_x = BOARD_AREA_WIDTH + 30
        btn_width = SIDEBAR_WIDTH - 60
        agent_btn_height = 36
        btn_height = 40

        self.mobility_button_rect = pygame.Rect(btn_x, 166, btn_width, agent_btn_height)
        self.hops_button_rect = pygame.Rect(btn_x, 208, btn_width, agent_btn_height)
        self.ai_vs_ai_button_rect = pygame.Rect(btn_x, 250, btn_width, agent_btn_height)
        self.agent_buttons = [
            (AGENT_MOBILITY, self.mobility_button_rect),
            (AGENT_HOPS, self.hops_button_rect),
            (MODE_AI_VS_AI, self.ai_vs_ai_button_rect),
        ]

        self.undo_button_rect = pygame.Rect(btn_x, 300, btn_width, btn_height)
        self.forfeit_button_rect = pygame.Rect(btn_x, 346, btn_width, btn_height)

        # UI selection & AI turn state (None = Human vs. Human)
        self.selected_agent: str | None = None
        self.ai_player: str = PLAYER_BLUE  # Side the AI plays in Human vs. AI mode
        self.ai_move_delay_ms: int = 250  # Delay between AI moves (in ms)
        self.ai_move_ready_at: int | None = None

        # Separate HopAgent instances so state_visits/temp don't collide
        self.hop_agents = {
            PLAYER_RED: HopAgent(),
            PLAYER_BLUE: HopAgent(),
        }

        # Matchup used in AI vs AI mode (Red vs Blue)
        self.ai_agents = {
            PLAYER_RED: AGENT_HOPS,
            PLAYER_BLUE: AGENT_MOBILITY,
        }

        self.selected_node: tuple[int, int] | None = None
        self.valid_moves: list[tuple[int, int]] = []
        self.debug_message: str = f"Click a {self.board.current_turn} piece to select it."

    def _build_grid_edges(self) -> list[tuple[tuple[float, float], tuple[float, float]]]:
        """Builds unique pairs of adjacent pixel positions for drawing grid lines."""
        directions = [(1, 0), (0, 1), (1, -1)]
        edges = []
        for (q, r), pos1 in self.node_pixels.items():
            for dq, dr in directions:
                neighbor = (q + dq, r + dr)
                if neighbor in self.node_pixels:
                    edges.append((pos1, self.node_pixels[neighbor]))
        return edges

    # --------------------------------------------------------------------------
    # Input & Action Handlers
    # --------------------------------------------------------------------------
    def get_clicked_node(self, mouse_pos: tuple[int, int]) -> tuple[int, int] | None:
        """Returns the closest (q, r) board node within CLICK_RADIUS, or None."""
        mx, my = mouse_pos
        closest_node = None
        closest_dist = float("inf")

        for coord, (nx, ny) in self.node_pixels.items():
            dist = math.hypot(mx - nx, my - ny)
            if dist <= CLICK_RADIUS and dist < closest_dist:
                closest_dist = dist
                closest_node = coord
        return closest_node

    def is_ai_turn(self) -> bool:
        """Returns True when the current turn is controlled by an AI agent."""
        if self.selected_agent == MODE_AI_VS_AI:
            return True
        if self.selected_agent is not None:
            return self.board.current_turn == self.ai_player
        return False

    def reset_agents(self):
        """Resets internal state (like temperature/visit history) on stateful agents."""
        for agent in self.hop_agents.values():
            if hasattr(agent, "reset"):
                agent.reset()

    def handle_select_agent(self, mode_name: str):
        """
        Toggles an AI mode. Clicking the currently active button returns to
        Human vs. Human (None).
        """
        if self.selected_agent == mode_name:
            self.selected_agent = None
            self.debug_message = "AI cleared: Human vs. Human mode."
        else:
            self.selected_agent = mode_name
            if mode_name == MODE_AI_VS_AI:
                self.debug_message = "AI vs AI started! Click AI vs AI again to stop."
            else:
                self.debug_message = f"Selected {mode_name} agent."

        self.reset_agents()
        self.selected_node = None
        self.valid_moves.clear()
        self.ai_move_ready_at = None

    def handle_ai_turn(self):
        """Runs the agent selected for the current mode/turn."""
        active_player = self.board.current_turn
        legal_moves = self.board.get_all_valid_moves(active_player)

        if not legal_moves:
            self.board.switch_turn()
            self.ai_move_ready_at = None
            self.debug_message = f"{active_player} has no legal moves (turn skipped)."
            return

        agent_type = (
            self.ai_agents[active_player]
            if self.selected_agent == MODE_AI_VS_AI
            else self.selected_agent
        )

        if agent_type == AGENT_HOPS:
            chosen_move = self.hop_agents[active_player].choose_move(
                legal_moves, self.board
            )
        elif agent_type == AGENT_MOBILITY:
            chosen_move = weighted_mobility_agent.choose_mobility_move(
                self.board
            )
        else:
            self.ai_move_ready_at = None
            self.debug_message = f"Unknown agent mode: {agent_type}"
            return

        if chosen_move is None:
            self.board.switch_turn()
            self.ai_move_ready_at = None
            self.debug_message = f"{active_player} returned no move (turn skipped)."
            return

        from_node, to_node = chosen_move
        moved, status_msg = self.board.make_move(from_node, to_node)

        self.selected_node = None
        self.valid_moves.clear()
        self.ai_move_ready_at = None
        self.debug_message = (
            f"[{active_player} - {agent_type}] {status_msg}" if moved else status_msg
        )

    def handle_undo(self):
        """Reverts the last move; when playing an agent, also undoes its reply."""
        undone = self.board.undo_last_move()
        if undone is None:
            self.debug_message = "Nothing to undo."
            return

        if self.selected_agent == MODE_AI_VS_AI:
            self.selected_agent = None
            self.selected_node = None
            self.valid_moves.clear()
            self.ai_move_ready_at = None
            from_node, to_node, player = undone
            self.debug_message = f"Undid {player} move (AI vs AI paused)."
            return

        # If undoing landed back on the AI's turn, step back one more move
        if (
            self.selected_agent is not None
            and self.board.current_turn == self.ai_player
            and self.board.move_history
        ):
            undone = self.board.undo_last_move()

        self.selected_node = None
        self.valid_moves.clear()
        self.ai_move_ready_at = None

        from_node, to_node, player = undone
        self.debug_message = f"Undid to {player}'s turn ({to_node} -> {from_node})."

    def handle_forfeit_restart(self):
        """Asks Board to swap starter & reset, then clears UI state."""
        self.board.forfeit_and_restart()
        self.selected_node = None
        self.valid_moves.clear()
        self.reset_agents()
        self.ai_move_ready_at = None
        self.debug_message = f"Match restarted! {self.board.starting_player} goes first."

    def handle_board_click(self, clicked_node: tuple[int, int]):
        """Delegates validation and state updates to self.board."""
        if self.board.winner is not None:
            return
        if self.is_ai_turn():
            return

        occupant = self.board.get_piece_at(clicked_node)

        # Case 1: Clicked one of the current player's own pieces
        if occupant == self.board.current_turn:
            if self.selected_node == clicked_node:
                self.selected_node = None
                self.valid_moves.clear()
                self.debug_message = f"Deselected piece at {clicked_node}."
            else:
                self.selected_node = clicked_node
                self.valid_moves = self.board.get_valid_moves(clicked_node)
                self.debug_message = (
                    f"Selected {clicked_node} ({len(self.valid_moves)} valid moves)."
                )
            return

        # Case 2: Clicked an empty square while a piece is selected
        if occupant is None and self.selected_node is not None:
            moved, status_msg = self.board.make_move(self.selected_node, clicked_node)
            self.debug_message = status_msg
            if moved:
                self.selected_node = None
                self.valid_moves.clear()
            return

        # Case 3: Clicking out of turn or clicking empty space without a selection
        if occupant is not None:
            self.debug_message = f"Wait! It is {self.board.current_turn}'s turn."
        else:
            self.debug_message = f"Select a {self.board.current_turn} piece first."

    # --------------------------------------------------------------------------
    # Rendering Methods
    # --------------------------------------------------------------------------
    def draw_top_banner(self):
        """Draws the top header displaying current turn and winner status."""
        active_color = PLAYER_HOME_COLORS.get(self.board.current_turn, COLOR_TEXT_MUTED)
        pygame.draw.circle(self.screen, active_color, (38, 28), 10)
        pygame.draw.circle(self.screen, COLOR_BLACK, (38, 28), 10, 2)

        if self.board.winner:
            turn_text = "Game Over"
        elif self.selected_agent == MODE_AI_VS_AI:
            active_name = self.ai_agents.get(self.board.current_turn, self.board.current_turn)
            turn_text = f"Turn: {active_name}"
        else:
            turn_text = f"Turn: {self.board.current_turn}"

        turn_surface = self.font_title.render(turn_text, True, COLOR_TEXT_LIGHT)
        self.screen.blit(turn_surface, (58, 14))

        if self.board.winner:
            if self.selected_agent == MODE_AI_VS_AI:
                winner_label = self.ai_agents.get(self.board.winner, self.board.winner)
            else:
                winner_label = self.board.winner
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
        """Renders the board back-to-front using state from self.board."""
        # Layer 1: Center white hexagon & 6 colored outer triangles
        pygame.draw.polygon(self.screen, COLOR_BOARD_WHITE, self.center_hex_poly)
        for zone_name, poly_pts in self.triangle_polys.items():
            pygame.draw.polygon(self.screen, ZONE_BG_COLORS[zone_name], poly_pts)

        # Layer 2: Thin black connecting lines
        for start_pos, end_pos in self.grid_edges:
            pygame.draw.line(self.screen, COLOR_BLACK, start_pos, end_pos, GRID_LINE_WIDTH)

        # Layer 3a: Thick black borders between player homes and main board
        pygame.draw.polygon(
            self.screen, COLOR_BLACK, self.center_hex_poly, BORDER_LINE_WIDTH
        )

        # Layer 3b: Thick black outer border along all 6 triangle exteriors
        for poly_pts in self.triangle_polys.values():
            base_left, base_right, tip = poly_pts
            pygame.draw.line(self.screen, COLOR_BLACK, base_left, tip, BORDER_LINE_WIDTH)
            pygame.draw.line(self.screen, COLOR_BLACK, base_right, tip, BORDER_LINE_WIDTH)

        # Layer 4: Black squares marking every board space
        half_sq = SQUARE_SIZE // 2
        for (px, py) in self.node_pixels.values():
            sq_rect = pygame.Rect(
                int(px - half_sq), int(py - half_sq), SQUARE_SIZE, SQUARE_SIZE
            )
            pygame.draw.rect(self.screen, COLOR_BLACK, sq_rect)

        # Layer 4.5: Highlight valid destinations for the selected piece
        for move_coord in self.valid_moves:
            mx, my = self.node_pixels[move_coord]
            center = (int(mx), int(my))
            pygame.draw.circle(self.screen, COLOR_VALID_MOVE, center, 8)
            pygame.draw.circle(self.screen, COLOR_BLACK, center, 8, 2)

        # Layer 5: 2D Game Pieces
        for coord, occupant in self.board.board_state.items():
            if occupant is None:
                continue

            px, py = self.node_pixels[coord]
            center = (int(px), int(py))

            if coord == self.selected_node:
                pygame.draw.circle(self.screen, COLOR_SELECT_RING, center, PIECE_RADIUS + 4, 3)

            piece_color = PLAYER_PIECE_COLORS.get(occupant, (100, 100, 100))
            pygame.draw.circle(self.screen, piece_color, center, PIECE_RADIUS)
            pygame.draw.circle(self.screen, COLOR_BLACK, center, PIECE_RADIUS, 2)

    def draw_sidebar(self):
        """Renders controls, live stats, and debug info on the right panel."""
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

        header = self.font_title.render("Controls & Info", True, COLOR_TEXT_LIGHT)
        self.screen.blit(header, (x_pad, 18))

        # Match stats queried from self.board
        red_count = len(self.board.get_player_pieces(PLAYER_RED))
        blue_count = len(self.board.get_player_pieces(PLAYER_BLUE))

        starter_txt = self.font_body.render(
            f"First Move: {self.board.starting_player}", True, COLOR_TEXT_MUTED
        )
        moves_txt = self.font_body.render(
            f"Moves Recorded: {len(self.board.move_history)}", True, COLOR_TEXT_MUTED
        )
        pieces_txt = self.font_body.render(
            f"Pieces Tracked: Red ({red_count}) | Blue ({blue_count})",
            True,
            COLOR_TEXT_MUTED,
        )
        self.screen.blit(starter_txt, (x_pad, 64))
        self.screen.blit(moves_txt, (x_pad, 90))
        self.screen.blit(pieces_txt, (x_pad, 116))

        # --- AGENT SELECTION BUTTONS ---
        if self.selected_agent == MODE_AI_VS_AI:
            opponent_label = "AI vs AI"
        elif self.selected_agent:
            opponent_label = self.selected_agent
        else:
            opponent_label = "Human (2P)"

        agent_header = self.font_body.render(
            f"Opponent: {opponent_label}", True, COLOR_TEXT_LIGHT
        )
        self.screen.blit(agent_header, (x_pad, 142))

        for agent_name, rect in self.agent_buttons:
            is_active = self.selected_agent == agent_name
            is_hovered = rect.collidepoint(mouse_pos)

            if is_active:
                btn_color = (
                    COLOR_BTN_AGENT_ACTIVE_HOVER
                    if is_hovered
                    else COLOR_BTN_AGENT_ACTIVE
                )
                border_color = COLOR_SELECT_RING
                border_width = 3
            else:
                btn_color = COLOR_BTN_AGENT_HOVER if is_hovered else COLOR_BTN_AGENT
                border_color = COLOR_BLACK
                border_width = 2

            pygame.draw.rect(self.screen, btn_color, rect, border_radius=8)
            pygame.draw.rect(
                self.screen, border_color, rect, border_width, border_radius=8
            )

            if agent_name == MODE_AI_VS_AI:
                label_text = "AI vs AI (Active)" if is_active else "AI vs AI"
            else:
                label_text = f"{agent_name} (Active)" if is_active else f"{agent_name} Agent"
            label_surf = self.font_subtitle.render(label_text, True, COLOR_TEXT_LIGHT)
            self.screen.blit(label_surf, label_surf.get_rect(center=rect.center))

        # --- UNDO BUTTON ---
        undo_hovered = self.undo_button_rect.collidepoint(mouse_pos)
        undo_color = COLOR_BTN_UNDO_HOVER if undo_hovered else COLOR_BTN_UNDO
        pygame.draw.rect(self.screen, undo_color, self.undo_button_rect, border_radius=8)
        pygame.draw.rect(self.screen, COLOR_BLACK, self.undo_button_rect, 2, border_radius=8)

        undo_label = self.font_subtitle.render("Undo Move", True, COLOR_TEXT_LIGHT)
        self.screen.blit(undo_label, undo_label.get_rect(center=self.undo_button_rect.center))

        # --- FORFEIT / PLAY AGAIN BUTTON ---
        forfeit_hovered = self.forfeit_button_rect.collidepoint(mouse_pos)
        forfeit_color = COLOR_BTN_FORFEIT_HOVER if forfeit_hovered else COLOR_BTN_FORFEIT
        pygame.draw.rect(self.screen, forfeit_color, self.forfeit_button_rect, border_radius=8)
        pygame.draw.rect(self.screen, COLOR_BLACK, self.forfeit_button_rect, 2, border_radius=8)

        btn_text = "Play Again" if self.board.winner else "Forfeit (Restart)"
        forfeit_label = self.font_subtitle.render(btn_text, True, COLOR_TEXT_LIGHT)
        self.screen.blit(
            forfeit_label, forfeit_label.get_rect(center=self.forfeit_button_rect.center)
        )

        # --- DEBUG / TRACKER BOX ---
        debug_box = pygame.Rect(x_pad, 402, SIDEBAR_WIDTH - 44, 165)
        pygame.draw.rect(self.screen, (36, 40, 46), debug_box, border_radius=8)
        pygame.draw.rect(self.screen, COLOR_SIDEBAR_DIVIDER, debug_box, 2, border_radius=8)

        dbg_title = self.font_subtitle.render("Debug & Board Tracker", True, COLOR_TEXT_LIGHT)
        self.screen.blit(dbg_title, (x_pad + 12, 414))

        sel_str = str(self.selected_node) if self.selected_node else "None"
        sel_txt = self.font_small.render(f"Selected (q, r): {sel_str}", True, COLOR_TEXT_MUTED)
        occ_txt = self.font_small.render(
            f"Occupied Slots: {len(self.board.occupied_positions)}", True, COLOR_TEXT_MUTED
        )
        self.screen.blit(sel_txt, (x_pad + 12, 444))
        self.screen.blit(occ_txt, (x_pad + 12, 462))

        # Word-wrap debug status message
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
            self.screen.blit(msg_surf, (x_pad + 12, 488 + idx * 19))

        # Bottom hints
        hints = [
            "Controls:",
            "1. Click your piece to see valid moves.",
            "2. Click a green dot to step or jump.",
            "3. Forfeit resets & swaps starter.",
        ]
        for idx, hint in enumerate(hints):
            hint_surf = self.font_small.render(hint, True, COLOR_TEXT_MUTED)
            self.screen.blit(hint_surf, (x_pad, 575 + idx * 22))

    def draw_game_over_overlay(self):
        """Dims the board area and shows the winner card until clicked."""
        dim_surface = pygame.Surface((BOARD_AREA_WIDTH, WINDOW_HEIGHT - 56), pygame.SRCALPHA)
        dim_surface.fill((20, 24, 30, 170))
        self.screen.blit(dim_surface, (0, 56))

        card_rect = pygame.Rect(0, 0, 420, 190)
        card_rect.center = (BOARD_AREA_WIDTH // 2, BOARD_CENTER_Y)
        pygame.draw.rect(self.screen, COLOR_SIDEBAR_BG, card_rect, border_radius=14)

        accent_color = PLAYER_HOME_COLORS.get(self.board.winner, COLOR_SELECT_RING)
        pygame.draw.rect(self.screen, accent_color, card_rect, 4, border_radius=14)

        win_surf = self.font_title.render(
            f"{self.board.winner} Wins!", True, COLOR_TEXT_LIGHT
        )
        self.screen.blit(
            win_surf, win_surf.get_rect(center=(card_rect.centerx, card_rect.top + 52))
        )

        moves_surf = self.font_body.render(
            f"Completed in {len(self.board.move_history)} moves", True, COLOR_TEXT_MUTED
        )
        self.screen.blit(
            moves_surf, moves_surf.get_rect(center=(card_rect.centerx, card_rect.top + 96))
        )

        prompt_surf = self.font_subtitle.render(
            "Click anywhere to start again", True, COLOR_SELECT_RING
        )
        self.screen.blit(
            prompt_surf, prompt_surf.get_rect(center=(card_rect.centerx, card_rect.top + 142))
        )

    # --------------------------------------------------------------------------
    # Main Loop
    # --------------------------------------------------------------------------
    def run(self):
        running = True
        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False

                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    mouse_pos = event.pos

                    # While paused on the end screen, any click restarts the match
                    if self.board.winner is not None:
                        self.handle_forfeit_restart()
                        continue

                    if self.mobility_button_rect.collidepoint(mouse_pos):
                        self.handle_select_agent(AGENT_MOBILITY)
                    elif self.hops_button_rect.collidepoint(mouse_pos):
                        self.handle_select_agent(AGENT_HOPS)
                    elif self.ai_vs_ai_button_rect.collidepoint(mouse_pos):
                        self.handle_select_agent(MODE_AI_VS_AI)
                    elif self.undo_button_rect.collidepoint(mouse_pos):
                        self.handle_undo()
                    elif self.forfeit_button_rect.collidepoint(mouse_pos):
                        self.handle_forfeit_restart()
                    else:
                        clicked_node = self.get_clicked_node(mouse_pos)
                        if clicked_node is not None:
                            self.handle_board_click(clicked_node)

            if self.is_ai_turn() and self.board.winner is None:
                now = pygame.time.get_ticks()
                if self.ai_move_ready_at is None:
                    self.ai_move_ready_at = now + self.ai_move_delay_ms
                elif now >= self.ai_move_ready_at:
                    self.handle_ai_turn()
            else:
                self.ai_move_ready_at = None

            self.screen.fill(COLOR_WINDOW_BG)
            self.draw_top_banner()
            self.draw_board()
            self.draw_sidebar()

            if self.board.winner is not None:
                self.draw_game_over_overlay()

            pygame.display.flip()
            self.clock.tick(FPS)

        pygame.quit()
        sys.exit()


if __name__ == "__main__":
    app = ChineseCheckersUI()
    app.run()