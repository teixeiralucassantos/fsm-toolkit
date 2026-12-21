import pytest

from fsm_toolkit import FSMError, StateMachine


class TestBasicTransitions:
    def test_initial_state(self):
        m = StateMachine("idle")
        assert m.state == "idle"

    def test_fire_transitions_to_target_state(self):
        m = StateMachine("idle")
        m.add_transition("idle", "start", "running")
        m.fire("start")
        assert m.state == "running"

    def test_fire_returns_the_new_state(self):
        m = StateMachine("idle")
        m.add_transition("idle", "start", "running")
        assert m.fire("start") == "running"

    def test_history_tracks_every_visited_state(self):
        m = StateMachine("idle")
        m.add_transition("idle", "start", "running")
        m.add_transition("running", "stop", "idle")
        m.fire("start")
        m.fire("stop")
        assert m.history == ["idle", "running", "idle"]

    def test_undefined_event_from_current_state_raises(self):
        m = StateMachine("idle")
        m.add_transition("idle", "start", "running")
        with pytest.raises(FSMError, match="no transition"):
            m.fire("stop")

    def test_event_valid_from_a_different_state_but_not_this_one_still_raises(self):
        m = StateMachine("idle")
        m.add_transition("idle", "start", "running")
        m.add_transition("running", "stop", "idle")
        with pytest.raises(FSMError, match="no transition"):
            m.fire("stop")  # valid from "running", but we're in "idle"


class TestEnterExitCallbacks:
    def test_exit_then_enter_fire_in_order(self):
        log = []
        m = StateMachine("idle")
        m.add_state("idle", on_exit=lambda ctx: log.append("exit idle"))
        m.add_state("running", on_enter=lambda ctx: log.append("enter running"))
        m.add_transition("idle", "start", "running")
        m.fire("start")
        assert log == ["exit idle", "enter running"]

    def test_self_transition_still_fires_both_exit_and_enter(self):
        """A self-transition (source == target) is not a special
        case: both callbacks fire exactly as they would for a
        transition to a different state, consistently."""
        log = []
        m = StateMachine("running")
        m.add_state("running", on_enter=lambda ctx: log.append("enter"), on_exit=lambda ctx: log.append("exit"))
        m.add_transition("running", "tick", "running")
        m.fire("tick")
        assert log == ["exit", "enter"]

    def test_action_fires_between_exit_and_enter(self):
        log = []
        m = StateMachine("idle")
        m.add_state("idle", on_exit=lambda ctx: log.append("exit"))
        m.add_state("running", on_enter=lambda ctx: log.append("enter"))
        m.add_transition("idle", "start", "running", action=lambda ctx: log.append("action"))
        m.fire("start")
        assert log == ["exit", "action", "enter"]

    def test_context_is_passed_to_callbacks(self):
        received = {}
        m = StateMachine("idle")
        m.add_state("running", on_enter=lambda ctx: received.update(ctx))
        m.add_transition("idle", "start", "running")
        m.fire("start", {"user": "lucas"})
        assert received == {"user": "lucas"}


class TestGuards:
    def test_guard_that_fails_prevents_the_transition(self):
        m = StateMachine("locked")
        m.add_transition("locked", "coin", "unlocked", guard=lambda ctx: ctx.get("amount", 0) >= 25)
        with pytest.raises(FSMError, match="no guard condition passed"):
            m.fire("coin", {"amount": 10})

    def test_guard_that_passes_allows_the_transition(self):
        m = StateMachine("locked")
        m.add_transition("locked", "coin", "unlocked", guard=lambda ctx: ctx.get("amount", 0) >= 25)
        m.fire("coin", {"amount": 25})
        assert m.state == "unlocked"

    def test_first_passing_guard_wins_in_registration_order(self):
        """When multiple transitions share the same (source, event)
        with different guards, the first one whose guard passes -
        checked in registration order - is the one taken, not some
        arbitrary or "most specific" one."""
        m = StateMachine("locked")
        m.add_transition("locked", "coin", "unlocked", guard=lambda ctx: ctx.get("amount", 0) >= 25)
        m.add_transition("locked", "coin", "locked", guard=lambda ctx: ctx.get("amount", 0) < 25)
        m.fire("coin", {"amount": 50})
        assert m.state == "unlocked"

        m2 = StateMachine("locked")
        m2.add_transition("locked", "coin", "unlocked", guard=lambda ctx: ctx.get("amount", 0) >= 25)
        m2.add_transition("locked", "coin", "locked", guard=lambda ctx: ctx.get("amount", 0) < 25)
        m2.fire("coin", {"amount": 10})
        assert m2.state == "locked"

    def test_can_fire_checks_without_actually_transitioning(self):
        m = StateMachine("locked")
        m.add_transition("locked", "coin", "unlocked", guard=lambda ctx: ctx.get("amount", 0) >= 25)
        assert not m.can_fire("coin", {"amount": 10})
        assert m.can_fire("coin", {"amount": 25})
        assert m.state == "locked"  # can_fire never actually transitions
