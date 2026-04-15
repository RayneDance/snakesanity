"""
core/channel.py
~~~~~~~~~~~~~~~
Lightweight synchronous pub/sub channel system.

A Channel[T] is a named FIFO queue.  Publishers push messages in; subscribers
drain them each game-tick.  Multiple subscribers each get their own independent
read-cursor so no message is consumed by the wrong reader.

Usage
-----
    from core.channel import Channel

    cmd_ch: Channel[str] = Channel("commands")
    sub = cmd_ch.subscribe()          # returns a Subscription handle

    cmd_ch.publish("TURN_LEFT")
    cmd_ch.publish("TURN_RIGHT")

    for msg in sub.drain():           # yields all pending messages, clears them
        print(msg)
"""

from __future__ import annotations

from collections import deque
from typing import Deque, Generic, Iterator, List, TypeVar

T = TypeVar("T")


class Subscription(Generic[T]):
    """A per-subscriber view into a Channel's message stream."""

    def __init__(self, channel_name: str) -> None:
        self._name = channel_name
        self._queue: Deque[T] = deque()

    # ------------------------------------------------------------------
    # Internal API (used by Channel)
    # ------------------------------------------------------------------

    def _put(self, message: T) -> None:
        """Enqueue a message (called by the owning Channel on publish)."""
        self._queue.append(message)

    # ------------------------------------------------------------------
    # Public API (used by consumers)
    # ------------------------------------------------------------------

    def drain(self) -> Iterator[T]:
        """Yield every pending message and clear the queue."""
        while self._queue:
            yield self._queue.popleft()

    def peek(self) -> T | None:
        """Return the next pending message without consuming it."""
        return self._queue[0] if self._queue else None

    def has_messages(self) -> bool:
        return bool(self._queue)

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Subscription channel={self._name!r} pending={len(self._queue)}>"


class Channel(Generic[T]):
    """
    A named, typed message channel.

    Multiple subscribers may attach; each receives every published message
    independently (fan-out delivery).
    """

    def __init__(self, name: str) -> None:
        self._name = name
        self._subscribers: List[Subscription[T]] = []

    # ------------------------------------------------------------------
    # Configuration
    # ------------------------------------------------------------------

    def subscribe(self) -> Subscription[T]:
        """Create and return a new Subscription for this channel."""
        sub: Subscription[T] = Subscription(self._name)
        self._subscribers.append(sub)
        return sub

    # ------------------------------------------------------------------
    # Publishing
    # ------------------------------------------------------------------

    def publish(self, message: T) -> None:
        """Fan-out *message* to every active subscriber."""
        for sub in self._subscribers:
            sub._put(message)

    # ------------------------------------------------------------------
    # Introspection
    # ------------------------------------------------------------------

    @property
    def name(self) -> str:
        return self._name

    @property
    def subscriber_count(self) -> int:
        return len(self._subscribers)

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Channel name={self._name!r} subscribers={self.subscriber_count}>"
