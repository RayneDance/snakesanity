# snakesanity 🐍

A dumb experiment: what happens if you implement Snake — a game so simple it ships pre-installed on Nokia 3310s — using full enterprise-grade MVC *and* a pub/sub message bus?

Spoiler: the snake still just eats dots and dies.

## The "Architecture"

```
[OS events] → view.poll_input() → INPUT channel
                                       ↓
                              controller.tick()  → COMMANDS channel
                                                        ↓
                                               model.tick() → GAME_STATE channel
                                                                     ↓
                                                            view.render(state)
```

Three decoupled layers. Three message channels. One snake that doesn't care about any of it.

| Layer | File | Does |
|-------|------|------|
| **View** | `views/game_view.py` | Draws pixels, publishes key-presses to `INPUT` |
| **Controller** | `controllers/game_controller.py` | Reads `INPUT`, emits phase-filtered `COMMANDS` |
| **Model** | `models/game_model.py` | Reads `COMMANDS`, advances snake physics, publishes `GAME_STATE` |
| **Channel bus** | `core/channel.py` | Typed fan-out FIFO queues connecting everything |
| **Channels** | `channels.py` | The three singleton channel instances + all message types |

## Running it

```bash
pip install pygame
python main.py
```

Arrow keys or WASD to move. P or Space to pause. R or Enter to restart. Escape to quit.

## Why

Honestly? To see if it felt natural or insane to pass a keypress through three abstraction layers before the snake turns left.

It feels a little insane. But the model is genuinely testable without a display, the view has zero game logic, and the controller is stateless — so maybe the enterprise architects were onto something. Or maybe Snake should just be 100 lines of spaghetti. Both are valid.
