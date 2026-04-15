"""
main.py
~~~~~~~
Entry point.  Wires the three MVC layers together through pub/sub channels
and drives the game loop.

Game-loop tick order
--------------------
  1. view.poll_input()
        pygame OS events → InputEvent messages → INPUT channel

  2. controller.tick(phase)
        INPUT channel → apply rules → Command messages → COMMANDS channel

  3. model.tick()
        COMMANDS channel → advance state → GameState snapshot → GAME_STATE channel

  4. render latest GameState snapshot
        GAME_STATE channel → view.render(state)

  5. clock.tick(FPS) — maintain fixed frame-rate

This ordering ensures every component sees a consistent view within a single
tick: input is gathered first, commands are derived, state is updated, then
the new state is rendered.
"""

from __future__ import annotations

import sys

import pygame

from channels import GamePhase, GameState
from controllers.game_controller import GameController
from models.game_model import GameModel
from views.game_view import GameView

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

GRID_COLS = 20
GRID_ROWS = 16
FPS       = 10   # snake ticks per second (increase to speed up game)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    # Instantiate layers — each subscribes to its relevant channels
    view       = GameView(GRID_COLS, GRID_ROWS)
    controller = GameController()
    model      = GameModel(GRID_COLS, GRID_ROWS)

    clock  = pygame.time.Clock()
    phase  = GamePhase.WAITING
    state: GameState | None = None

    running = True
    while running:
        # ----------------------------------------------------------------
        # 1. Gather OS input → publish InputEvents
        # ----------------------------------------------------------------
        view.poll_input()

        # ----------------------------------------------------------------
        # 2. Translate InputEvents → Commands  (controller reads phase for
        #    context-sensitive filtering, e.g. can't move while paused)
        # ----------------------------------------------------------------
        should_quit = controller.tick(phase)
        if should_quit:
            running = False
            break

        # ----------------------------------------------------------------
        # 3. Advance model → publish GameState snapshot
        # ----------------------------------------------------------------
        model.tick()

        # ----------------------------------------------------------------
        # 4. Consume the latest GameState and render
        # ----------------------------------------------------------------
        latest = view.latest_state()
        if latest is not None:
            state = latest
            phase = state.phase   # keep controller in sync next tick

        if state is not None:
            view.render(state)

        # ----------------------------------------------------------------
        # 5. Cap frame-rate
        # ----------------------------------------------------------------
        clock.tick(FPS)

    view.quit()
    sys.exit(0)


if __name__ == "__main__":
    main()
