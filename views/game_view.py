"""
views/game_view.py
~~~~~~~~~~~~~~~~~~
PyGame rendering layer.

Responsibilities
----------------
* Own the pygame window and clock.
* Each tick: poll pygame events → translate to InputEvents → publish to INPUT.
* Subscribe to GAME_STATE → render one frame per snapshot received.

The view holds *no* game logic.  It cannot tell the snake to turn — it can
only report that the player pressed a key.  The model's published GameState
is the single source of truth for every pixel drawn.

Palette (dark-mode cyberpunk)
------------------------------
  BG           #0d0f1a   near-black indigo
  GRID LINE    #1a1d2e   subtle grid
  SNAKE HEAD   #39ff14   neon green
  SNAKE BODY   #1db954   spotify-ish green, slightly dimmer
  FOOD         #ff4f6d   coral-red
  TEXT         #e2e8f0   off-white
  ACCENT       #7c3aed   violet (borders, highlights)
  OVERLAY      #0d0f1a cc  semi-transparent for pause/gameover overlays
"""

from __future__ import annotations

#import sys
from typing import Optional

import pygame

import channels
from channels import GamePhase, GameState, InputEvent
from core.channel import Subscription


# ---------------------------------------------------------------------------
# Palette
# ---------------------------------------------------------------------------

BG_COLOR        = (13,  15,  26)
GRID_COLOR      = (26,  29,  46)
HEAD_COLOR      = (57, 255,  20)   # neon green
BODY_COLOR      = (29, 185,  84)   # dimmer green
FOOD_COLOR      = (255, 79, 109)   # coral-red
TEXT_COLOR      = (226, 232, 240)
ACCENT_COLOR    = (124, 58, 237)   # violet
DIM_COLOR       = (13,  15,  26, 200)  # RGBA overlay


# ---------------------------------------------------------------------------
# Layout helpers
# ---------------------------------------------------------------------------

CELL_SIZE   = 28       # px per grid cell
BORDER      = 4        # px border width around grid
TOP_HUD     = 56       # px reserved for HUD above the grid
CORNER_R    = 8        # border-radius for cell rects


def _cell_rect(col: int, row: int) -> pygame.Rect:
    x = BORDER + col * CELL_SIZE
    y = TOP_HUD + BORDER + row * CELL_SIZE
    return pygame.Rect(x, y, CELL_SIZE, CELL_SIZE)


# ---------------------------------------------------------------------------
# GameView
# ---------------------------------------------------------------------------


class GameView:
    """
    The single pygame window.

    Tick flow
    ---------
    1. ``poll_input()`` — drain OS events → publish InputEvents.
    2. ``render(state)`` — draw one frame from the given GameState snapshot.

    Both are called by the main loop; the view itself does not own the
    game-clock ticking.
    """

    def __init__(self, grid_cols: int, grid_rows: int) -> None:
        pygame.init()
        pygame.display.set_caption("Snake Sanity 🐍")

        self._cols = grid_cols
        self._rows = grid_rows

        win_w = grid_cols * CELL_SIZE + BORDER * 2
        win_h = TOP_HUD + grid_rows * CELL_SIZE + BORDER * 2

        self._surface = pygame.display.set_mode((win_w, win_h))

        # Fonts
        self._font_large  = pygame.font.SysFont("Consolas", 28, bold=True)
        self._font_medium = pygame.font.SysFont("Consolas", 20)
        self._font_small  = pygame.font.SysFont("Consolas", 15)

        # Subscribe to game state (for reference; main loop passes it directly)
        self._state_sub: Subscription[GameState] = channels.GAME_STATE.subscribe()

    # ------------------------------------------------------------------
    # Input polling  (view → INPUT channel)
    # ------------------------------------------------------------------

    def poll_input(self) -> None:
        """
        Translate OS events into InputEvents and publish them to INPUT.
        Must be called once per game-loop iteration (before model tick).
        """
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                channels.INPUT.publish(InputEvent.QUIT)

            elif event.type == pygame.KEYDOWN:
                match event.key:
                    case pygame.K_ESCAPE:
                        channels.INPUT.publish(InputEvent.QUIT)
                    case pygame.K_p | pygame.K_SPACE:
                        channels.INPUT.publish(InputEvent.PAUSE)
                    case pygame.K_r | pygame.K_RETURN:
                        channels.INPUT.publish(InputEvent.RESTART)
                    case pygame.K_UP    | pygame.K_w:
                        channels.INPUT.publish(InputEvent.MOVE_UP)
                    case pygame.K_DOWN  | pygame.K_s:
                        channels.INPUT.publish(InputEvent.MOVE_DOWN)
                    case pygame.K_LEFT  | pygame.K_a:
                        channels.INPUT.publish(InputEvent.MOVE_LEFT)
                    case pygame.K_RIGHT | pygame.K_d:
                        channels.INPUT.publish(InputEvent.MOVE_RIGHT)

    # ------------------------------------------------------------------
    # Rendering  (GAME_STATE → pixels)
    # ------------------------------------------------------------------

    def render(self, state: GameState) -> None:
        """Draw one complete frame from *state*."""
        self._surface.fill(BG_COLOR)
        self._draw_grid()
        self._draw_food(state)
        self._draw_snake(state)
        self._draw_hud(state)

        if state.phase == GamePhase.PAUSED:
            self._draw_overlay("PAUSED", "press P or SPACE to resume")
        elif state.phase == GamePhase.DEAD:
            self._draw_overlay("GAME OVER", "press R or ENTER to restart")
        elif state.phase == GamePhase.WAITING:
            self._draw_overlay("SNAKE SANITY", "press R or ENTER to start")

        pygame.display.flip()

    # ------------------------------------------------------------------
    # Drawing helpers
    # ------------------------------------------------------------------

    def _draw_grid(self) -> None:
        surf = self._surface
        for col in range(self._cols + 1):
            x = BORDER + col * CELL_SIZE
            pygame.draw.line(surf, GRID_COLOR, (x, TOP_HUD + BORDER),
                             (x, TOP_HUD + BORDER + self._rows * CELL_SIZE))
        for row in range(self._rows + 1):
            y = TOP_HUD + BORDER + row * CELL_SIZE
            pygame.draw.line(surf, GRID_COLOR, (BORDER, y),
                             (BORDER + self._cols * CELL_SIZE, y))

        # Outer border
        border_rect = pygame.Rect(
            BORDER - 2, TOP_HUD + BORDER - 2,
            self._cols * CELL_SIZE + 4,
            self._rows * CELL_SIZE + 4,
        )
        pygame.draw.rect(self._surface, ACCENT_COLOR, border_rect, 2, border_radius=4)

    def _draw_food(self, state: GameState) -> None:
        col, row = state.food_pos
        rect = _cell_rect(col, row).inflate(-6, -6)
        pygame.draw.ellipse(self._surface, FOOD_COLOR, rect)

        # Subtle glow: slightly larger, transparent circle
        glow = rect.inflate(6, 6)
        glow_surf = pygame.Surface(glow.size, pygame.SRCALPHA)
        pygame.draw.ellipse(glow_surf, (*FOOD_COLOR, 60), glow_surf.get_rect())
        self._surface.blit(glow_surf, glow.topleft)

    def _draw_snake(self, state: GameState) -> None:
        for i, (col, row) in enumerate(state.snake_body):
            color = HEAD_COLOR if i == 0 else BODY_COLOR
            rect = _cell_rect(col, row).inflate(-4, -4)
            pygame.draw.rect(self._surface, color, rect, border_radius=CORNER_R)

            # Head gets an accent ring
            if i == 0:
                pygame.draw.rect(
                    self._surface, ACCENT_COLOR,
                    rect.inflate(2, 2), 2,
                    border_radius=CORNER_R,
                )

    def _draw_hud(self, state: GameState) -> None:
        # Score (left)
        score_surf = self._font_large.render(
            f"SCORE  {state.score:04d}", True, TEXT_COLOR
        )
        self._surface.blit(score_surf, (BORDER + 8, 12))

        # High score (right)
        hi_surf = self._font_medium.render(
            f"BEST  {state.high_score:04d}", True, ACCENT_COLOR
        )
        self._surface.blit(
            hi_surf,
            (self._surface.get_width() - hi_surf.get_width() - BORDER - 8, 18),
        )

    def _draw_overlay(self, title: str, subtitle: str) -> None:
        w, h = self._surface.get_size()

        # Semi-transparent dark layer
        overlay = pygame.Surface((w, h), pygame.SRCALPHA)
        overlay.fill(DIM_COLOR)
        self._surface.blit(overlay, (0, 0))

        # Title
        title_surf = self._font_large.render(title, True, HEAD_COLOR)
        self._surface.blit(
            title_surf,
            ((w - title_surf.get_width()) // 2, h // 2 - 30),
        )

        # Subtitle
        sub_surf = self._font_small.render(subtitle, True, TEXT_COLOR)
        self._surface.blit(
            sub_surf,
            ((w - sub_surf.get_width()) // 2, h // 2 + 8),
        )

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def latest_state(self) -> Optional[GameState]:
        """Return the most recent state snapshot (or None if none yet)."""
        last: Optional[GameState] = None
        for state in self._state_sub.drain():
            last = state
        return last

    def quit(self) -> None:
        pygame.quit()
