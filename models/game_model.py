"""
models/game_model.py
~~~~~~~~~~~~~~~~~~~~
The authoritative Snake game state machine.

Responsibilities
----------------
* Subscribe to COMMANDS channel (written by the Controller).
* Maintain all mutable game state (snake body, food, score, phase, …).
* After processing commands and advancing physics, publish a GameState
  snapshot to the GAME_STATE channel for views to consume.

The model never imports pygame and has zero rendering concerns.
"""

from __future__ import annotations

import random
from typing import Deque, List, Optional, Tuple
from collections import deque

import channels
from channels import (
    Command,
    Direction,
    GamePhase,
    GameState,
)
from core.channel import Subscription


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

INITIAL_LENGTH = 3


class GameModel:
    """
    Snake game state machine.

    Call ``tick()`` once per game-loop iteration.  The model will:
      1. Drain the COMMANDS channel.
      2. Apply any pending direction change.
      3. Advance the snake (if PLAYING).
      4. Publish a GameState snapshot.
    """

    def __init__(self, grid_cols: int, grid_rows: int) -> None:
        self._cols = grid_cols
        self._rows = grid_rows

        # ------------------------------------------------------------------
        # Pub/sub wiring
        # ------------------------------------------------------------------
        self._cmd_sub: Subscription[Command] = channels.COMMANDS.subscribe()

        # ------------------------------------------------------------------
        # Mutable state (reset on each new game)
        # ------------------------------------------------------------------
        self._phase: GamePhase = GamePhase.WAITING
        self._snake: Deque[Tuple[int, int]] = deque()
        self._direction: Direction = Direction.RIGHT
        self._queued_direction: Optional[Direction] = None
        self._food: Tuple[int, int] = (0, 0)
        self._score: int = 0
        self._high_score: int = 0
        self._tick: int = 0

        self._reset()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def tick(self) -> None:
        """Advance the model by one step and publish state."""
        self._process_commands()
        if self._phase == GamePhase.PLAYING:
            self._step()
        self._tick += 1
        self._publish()

    # ------------------------------------------------------------------
    # Command processing
    # ------------------------------------------------------------------

    def _process_commands(self) -> None:
        for cmd in self._cmd_sub.drain():
            match cmd:
                case Command.TURN_UP:
                    self._request_turn(Direction.UP)
                case Command.TURN_DOWN:
                    self._request_turn(Direction.DOWN)
                case Command.TURN_LEFT:
                    self._request_turn(Direction.LEFT)
                case Command.TURN_RIGHT:
                    self._request_turn(Direction.RIGHT)
                case Command.PAUSE:
                    if self._phase == GamePhase.PLAYING:
                        self._phase = GamePhase.PAUSED
                case Command.RESUME:
                    if self._phase == GamePhase.PAUSED:
                        self._phase = GamePhase.PLAYING
                case Command.RESTART:
                    self._reset()
                    self._phase = GamePhase.PLAYING
                case Command.QUIT:
                    pass  # handled upstream by main loop

    def _request_turn(self, new_dir: Direction) -> None:
        """Queue a direction change, rejecting 180-degree reversals."""
        opposites = {
            Direction.UP: Direction.DOWN,
            Direction.DOWN: Direction.UP,
            Direction.LEFT: Direction.RIGHT,
            Direction.RIGHT: Direction.LEFT,
        }
        current = self._queued_direction or self._direction
        if new_dir != opposites[current]:
            self._queued_direction = new_dir

    # ------------------------------------------------------------------
    # Physics
    # ------------------------------------------------------------------

    def _step(self) -> None:
        """Move the snake one cell in the current direction."""
        if self._queued_direction is not None:
            self._direction = self._queued_direction
            self._queued_direction = None

        head_col, head_row = self._snake[0]
        delta = {
            Direction.UP:    (0, -1),
            Direction.DOWN:  (0,  1),
            Direction.LEFT:  (-1, 0),
            Direction.RIGHT: ( 1, 0),
        }[self._direction]

        new_head = (
            (head_col + delta[0]) % self._cols,
            (head_row + delta[1]) % self._rows,
        )

        # Collision with self
        if new_head in self._snake:
            self._phase = GamePhase.DEAD
            if self._score > self._high_score:
                self._high_score = self._score
            return

        self._snake.appendleft(new_head)

        # Eat food
        if new_head == self._food:
            self._score += 1
            self._place_food()
        else:
            self._snake.pop()

    def _place_food(self) -> None:
        """Place food in a random cell not occupied by the snake."""
        occupied = set(self._snake)
        free = [
            (c, r)
            for c in range(self._cols)
            for r in range(self._rows)
            if (c, r) not in occupied
        ]
        if free:
            self._food = random.choice(free)

    # ------------------------------------------------------------------
    # Reset
    # ------------------------------------------------------------------

    def _reset(self) -> None:
        mid_col = self._cols // 2
        mid_row = self._rows // 2
        self._snake = deque(
            (mid_col - i, mid_row) for i in range(INITIAL_LENGTH)
        )
        self._direction = Direction.RIGHT
        self._queued_direction = None
        self._score = 0
        self._phase = GamePhase.WAITING
        self._place_food()

    # ------------------------------------------------------------------
    # Publishing
    # ------------------------------------------------------------------

    def _publish(self) -> None:
        snapshot = GameState(
            phase=self._phase,
            snake_body=list(self._snake),
            food_pos=self._food,
            score=self._score,
            high_score=self._high_score,
            grid_cols=self._cols,
            grid_rows=self._rows,
            tick=self._tick,
        )
        channels.GAME_STATE.publish(snapshot)
