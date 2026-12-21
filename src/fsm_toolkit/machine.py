"""A generic finite state machine: states, event-triggered transitions
with optional guard predicates and actions, and on_enter/on_exit
callbacks fired on every state change.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

__all__ = ["FSMError", "StateMachine", "Transition"]


class FSMError(ValueError):
    pass


@dataclass
class Transition:
    event: str
    target: str
    guard: Callable[[dict], bool] | None = None
    action: Callable[[dict], None] | None = None


class StateMachine:
    def __init__(self, initial_state: str) -> None:
        self._current_state = initial_state
        self._states: set[str] = {initial_state}
        self._transitions: dict[str, list[Transition]] = {}
        self._on_enter: dict[str, Callable[[dict], None]] = {}
        self._on_exit: dict[str, Callable[[dict], None]] = {}
        self.history: list[str] = [initial_state]

    @property
    def state(self) -> str:
        return self._current_state

    def add_state(self, name: str, on_enter=None, on_exit=None) -> None:
        self._states.add(name)
        if on_enter is not None:
            self._on_enter[name] = on_enter
        if on_exit is not None:
            self._on_exit[name] = on_exit

    def add_transition(
        self,
        source: str,
        event: str,
        target: str,
        guard: Callable[[dict], bool] | None = None,
        action: Callable[[dict], None] | None = None,
    ) -> None:
        if target not in self._states:
            self._states.add(target)
        self._states.add(source)
        # Transitions for the same (source, event) pair are kept in
        # registration order - fire() tries each guard in that exact
        # order and takes the first one that passes, so precedence
        # among overlapping guarded transitions is deterministic and
        # caller-controlled, not dependent on dict iteration order.
        self._transitions.setdefault(source, []).append(
            Transition(event=event, target=target, guard=guard, action=action)
        )

    def can_fire(self, event: str, context: dict | None = None) -> bool:
        context = context or {}
        candidates = self._transitions.get(self._current_state, [])
        return any(
            t.event == event and (t.guard is None or t.guard(context))
            for t in candidates
        )

    def fire(self, event: str, context: dict | None = None) -> str:
        context = context or {}
        candidates = self._transitions.get(self._current_state, [])

        matching = [t for t in candidates if t.event == event]
        if not matching:
            raise FSMError(
                f"no transition for event {event!r} from state {self._current_state!r}"
            )

        chosen = next((t for t in matching if t.guard is None or t.guard(context)), None)
        if chosen is None:
            raise FSMError(
                f"event {event!r} is defined from state {self._current_state!r}, "
                "but no guard condition passed"
            )

        source = self._current_state

        # Exit the old state before entering the new one, even for a
        # self-transition (source == target) - both callbacks always
        # fire in that case, which is the documented, consistent
        # behavior rather than a special-cased skip.
        if source in self._on_exit:
            self._on_exit[source](context)

        if chosen.action is not None:
            chosen.action(context)

        self._current_state = chosen.target
        self.history.append(chosen.target)

        if chosen.target in self._on_enter:
            self._on_enter[chosen.target](context)

        return self._current_state
