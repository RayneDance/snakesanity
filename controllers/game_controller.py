"""
controllers/game_controller.py
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
Translates raw InputEvents (from the View) into semantic Commands (for the
Model).

Responsibilities
----------------
* Subscribe to the INPUT channel (published by Views).
* Apply any game-logic rules that belong between input and model
  (e.g., "you can't pause while dead", debouncing rapid key-spam, etc.).
* Publish resulting Commands to the COMMANDS channel.

The controller owns *no* game state.  It is purely a mapping layer.
"""

from __future__ import annotations

import channels
from channels import Command, GamePhase, InputEvent
from core.channel import Subscription


class GameController:
    """
    Input-to-command translator.

    Call ``tick(current_phase)`` once per game-loop iteration so that
    buffered input events are consumed and commands are emitted for that tick.
    """

    def __init__(self) -> None:
        self._input_sub: Subscription[InputEvent] = channels.INPUT.subscribe()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def tick(self, current_phase: GamePhase) -> bool:
        """
        Drain pending input events and publish appropriate Commands.

        Returns ``True`` if a QUIT command was published (so the main loop
        can exit cleanly).
        """
        should_quit = False

        for event in self._input_sub.drain():
            match event:
                case InputEvent.QUIT:
                    channels.COMMANDS.publish(Command.QUIT)
                    should_quit = True

                case InputEvent.RESTART:
                    if current_phase in (GamePhase.WAITING, GamePhase.DEAD):
                        channels.COMMANDS.publish(Command.RESTART)

                case InputEvent.PAUSE:
                    if current_phase == GamePhase.PLAYING:
                        channels.COMMANDS.publish(Command.PAUSE)
                    elif current_phase == GamePhase.PAUSED:
                        channels.COMMANDS.publish(Command.RESUME)

                # Directional inputs – only meaningful while playing
                case InputEvent.MOVE_UP if current_phase == GamePhase.PLAYING:
                    channels.COMMANDS.publish(Command.TURN_UP)
                case InputEvent.MOVE_DOWN if current_phase == GamePhase.PLAYING:
                    channels.COMMANDS.publish(Command.TURN_DOWN)
                case InputEvent.MOVE_LEFT if current_phase == GamePhase.PLAYING:
                    channels.COMMANDS.publish(Command.TURN_LEFT)
                case InputEvent.MOVE_RIGHT if current_phase == GamePhase.PLAYING:
                    channels.COMMANDS.publish(Command.TURN_RIGHT)

        return should_quit
