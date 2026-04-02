"""Tests for Bloomberg Terminal Health Checker."""
import pytest
from bloomberg_health import (
    BloombergTerminal, BloombergHealthChecker, FeedStatus, ComponentStatus,
    make_sample_floor,
)


@pytest.fixture
def healthy_terminal():
    return BloombergTerminal(
        "BBG-100", "Floor 1 - Desk C1", "T. Nguyen",
        data_feed_status=FeedStatus.OK,
        component_status=ComponentStatus.CONNECTED,
    )


@pytest.fixture
def disconnected_terminal():
    return BloombergTerminal(
        "BBG-101", "Floor 1 - Desk C2", "A. Smith",
        data_feed_status=FeedStatus.DOWN,
        component_status=ComponentStatus.DISCONNECTED,
        error_code="B#4401",
    )


@pytest.fixture
def degraded_terminal():
    return BloombergTerminal(
        "BBG-102", "Floor 1 - Desk C3", "M. Lee",
        data_feed_status=FeedStatus.DEGRADED,
        component_status=ComponentStatus.CONNECTED,
    )


@pytest.fixture
def checker(healthy_terminal, disconnected_terminal, degraded_terminal):
    return BloombergHealthChecker([healthy_terminal, disconnected_terminal, degraded_terminal])


class TestHealthyTerminal:
    def test_healthy_terminal_passes(self, checker):
        result = checker.check_terminal("BBG-100")
        assert result.overall_healthy is True

    def test_healthy_terminal_no_issues(self, checker):
        result = checker.check_terminal("BBG-100")
        assert len(result.issues) == 0

    def test_healthy_terminal_ok_severity(self, checker):
        result = checker.check_terminal("BBG-100")
        assert result.severity == "OK"

    def test_healthy_terminal_no_actions(self, checker):
        result = checker.check_terminal("BBG-100")
        assert len(result.recommended_actions) == 0


class TestDisconnectedTerminal:
    def test_disconnected_fails(self, checker):
        result = checker.check_terminal("BBG-101")
        assert result.overall_healthy is False

    def test_disconnected_is_critical(self, checker):
        result = checker.check_terminal("BBG-101")
        assert result.severity == "CRITICAL"

    def test_disconnected_has_issues(self, checker):
        result = checker.check_terminal("BBG-101")
        assert len(result.issues) > 0

    def test_disconnected_has_actions(self, checker):
        result = checker.check_terminal("BBG-101")
        assert len(result.recommended_actions) > 0

    def test_error_code_reported(self, checker):
        result = checker.check_terminal("BBG-101")
        assert any("B#4401" in issue for issue in result.issues)

    def test_error_code_action_provided(self, checker):
        result = checker.check_terminal("BBG-101")
        assert any("B#4401" in action for action in result.recommended_actions)


class TestDegradedTerminal:
    def test_degraded_is_unhealthy(self, checker):
        result = checker.check_terminal("BBG-102")
        assert result.overall_healthy is False

    def test_degraded_severity_warning(self, checker):
        result = checker.check_terminal("BBG-102")
        assert result.severity == "WARNING"

    def test_degraded_mentions_packet_loss(self, checker):
        result = checker.check_terminal("BBG-102")
        assert any("packet loss" in issue.lower() or "degraded" in issue.lower()
                   for issue in result.issues)


class TestFloorOperations:
    def test_check_all_returns_all(self, checker):
        results = checker.check_all_terminals()
        assert len(results) == 3

    def test_critical_terminals_found(self, checker):
        critical = checker.get_critical_terminals()
        assert len(critical) == 1
        assert critical[0].terminal_id == "BBG-101"

    def test_unhealthy_terminals_excludes_healthy(self, checker):
        unhealthy = checker.get_unhealthy_terminals()
        ids = [r.terminal_id for r in unhealthy]
        assert "BBG-100" not in ids

    def test_floor_summary_counts(self, checker):
        summary = checker.floor_summary()
        assert summary["total"] == 3
        assert summary["healthy"] == 1
        assert summary["critical"] == 1

    def test_unknown_terminal_raises(self, checker):
        with pytest.raises(ValueError, match="not found"):
            checker.check_terminal("BBG-NONEXISTENT")

    def test_sample_floor_loadable(self):
        floor = make_sample_floor()
        checker = BloombergHealthChecker(floor)
        results = checker.check_all_terminals()
        assert len(results) == 3


class TestTerminalHealthProperty:
    def test_connected_ok_is_healthy(self):
        t = BloombergTerminal("X1", "Desk", "User",
                              data_feed_status=FeedStatus.OK,
                              component_status=ComponentStatus.CONNECTED)
        assert t.is_healthy() is True

    def test_disconnected_is_not_healthy(self):
        t = BloombergTerminal("X2", "Desk", "User",
                              component_status=ComponentStatus.DISCONNECTED)
        assert t.is_healthy() is False

    def test_degraded_connected_is_healthy(self):
        t = BloombergTerminal("X3", "Desk", "User",
                              data_feed_status=FeedStatus.DEGRADED,
                              component_status=ComponentStatus.CONNECTED)
        assert t.is_healthy() is True

    def test_feed_down_is_not_healthy(self):
        t = BloombergTerminal("X4", "Desk", "User",
                              data_feed_status=FeedStatus.DOWN,
                              component_status=ComponentStatus.CONNECTED)
        assert t.is_healthy() is False
