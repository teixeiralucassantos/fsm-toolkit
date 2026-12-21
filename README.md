# fsm-toolkit

A generic finite state machine: named states, event-triggered
transitions with optional guard predicates and actions, and
`on_enter`/`on_exit` callbacks fired on every state change.

## Decisions worth knowing

- **Transitions for the same `(source, event)` pair are tried in
  registration order, and the first one whose guard passes is
  taken** - not an arbitrary one, and not a "most specific guard"
  heuristic. This makes overlapping-guard precedence fully
  deterministic and caller-controlled: a vending machine that defines
  "enough coin → unlocked" before "insufficient coin → locked" relies
  on exactly this ordering to decide which branch wins for a given
  amount.
- **A self-transition (`source == target`) still fires both
  `on_exit` and `on_enter`**, exactly as a transition to a different
  state would - this is not special-cased to skip the callbacks, so
  a self-transition can be used deliberately to "re-enter" a state
  (resetting a dwell timer, for instance) and have that show up
  consistently in any logging or side effects those callbacks
  perform.
- **`on_exit` always fires before `on_enter`, and any transition
  `action` fires strictly between them** - exit the old state, run
  the transition's own side effect, then enter the new state. This
  ordering is checked directly, not just assumed.
- **`can_fire` never actually transitions the machine** - it's a pure
  check (does some transition from the current state, for this event
  and context, have a passing guard?), useful for a caller that wants
  to decide whether to even attempt firing an event without any side
  effects if the answer is no.

## Usage

```python
from fsm_toolkit import StateMachine

light = StateMachine("red")
light.add_transition("red", "timer", "green", guard=lambda ctx: ctx["elapsed"] >= 30)
light.add_transition("green", "timer", "yellow", guard=lambda ctx: ctx["elapsed"] >= 45)
light.add_transition("yellow", "timer", "red", guard=lambda ctx: ctx["elapsed"] >= 5)

light.fire("timer", {"elapsed": 30})  # -> "green"
```

## Tests

`pytest` (14 tests) plus an end-to-end demo: a guarded traffic-light
controller (minimum dwell time per state, with an early-timer event
correctly rejected) and a vending-machine-style guard-precedence
scenario.

- `test_first_passing_guard_wins_in_registration_order` is the direct
  regression coverage for the guard-precedence decision, checked in
  both directions (which guard passes depends on the input amount).
- `test_self_transition_still_fires_both_exit_and_enter` and
  `test_action_fires_between_exit_and_enter` are the direct
  regression coverage for the callback-ordering guarantees.

## Known limitations

- No support for hierarchical (nested) states or parallel regions -
  this is a flat state machine.
- No built-in event queueing - `fire()` is synchronous and immediate;
  firing an event from inside a callback is possible but entirely the
  caller's responsibility to reason about.
- Guards and actions are plain callables taking a single `context`
  dict - there's no typed schema or validation of what a context is
  expected to contain.
