"""A generic finite state machine with guards, actions, and
enter/exit callbacks."""

from .machine import FSMError, StateMachine, Transition

__version__ = "0.1.0"

__all__ = ["FSMError", "StateMachine", "Transition"]
