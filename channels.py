"""
channels.py
~~~~~~~~~~~
Central registry of every pub/sub channel in the game.

Import this module everywhere – controllers, models, and views all share the
*same* Channel instances because Python caches module imports.

Channel taxonomy
----------------
  INPUT       (view   → controller)  Raw pygame input events
  COMMANDS    (controller → model)   Semantic game commands
  GAME_STATE  (model  → view)        Full authoritative game state snapshot
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, auto
from typing import List, Tuple

from core.channel import Channel


# ---------------------------------------------------------------------------
# Shared message types
# ---------------------------------------------------------------------------


class Direction(Enum):
    UP = auto()
    DOWN = auto()
    LEFT = auto()
    RIGHT = auto()


class InputEvent(Enum):
    """Raw player-intent signals published by the View."""
    MOVE_UP = auto()
    MOVE_DOWN = auto()
    MOVE_LEFT = auto()
    MOVE_RIGHT = auto()
    PAUSE = auto()
    QUIT = auto()
    RESTART = auto()


class Command(Enum):
    """Semantic game commands published by the Controller."""
    TURN_UP = auto()
    TURN_DOWN = auto()
    TURN_LEFT = auto()
    TURN_RIGHT = auto()
    PAUSE = auto()
    RESUME = auto()
    QUIT = auto()
    RESTART = auto()


class GamePhase(Enum):
    WAITING = auto()   # before first game
    PLAYING = auto()
    PAUSED = auto()
    DEAD = auto()      # game-over screen


@dataclass(frozen=True)
class GameState:
    """
    Immutable snapshot of the full game state, published once per tick.

    Views should treat this as their single source of truth and render
    a frame purely from its contents — no local mutable state required.
    """
    phase: GamePhase
    snake_body: List[Tuple[int, int]]   # list of (col, row) grid cells; head first
    food_pos: Tuple[int, int]           # (col, row)
    score: int
    high_score: int
    grid_cols: int
    grid_rows: int
    tick: int                           # monotonic frame counter


# ---------------------------------------------------------------------------
# Channel instances (singletons via module cache)
# ---------------------------------------------------------------------------

#: View → Controller: player input events
INPUT: Channel[InputEvent] = Channel("input")

#: Controller → Model: semantic game commands
COMMANDS: Channel[Command] = Channel("commands")

#: Model → View: authoritative game state snapshot
GAME_STATE: Channel[GameState] = Channel("game_state")
