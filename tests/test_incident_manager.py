"""Tests for Incident Manager."""
import pytest
from datetime import datetime, timedelta
from incident_manager import (
    Incident, IncidentCategory, IncidentPriority, IncidentStatus,
    IncidentManager, SLA_RESPONSE_MINUTES,
)


def make_incident(inc_id="INC-001", category=IncidentCategory.BLOOMBERG,
                  priority=IncidentPriority.P2):
    return Incident(
        incident_id=inc_id,
        title="Bloomberg Terminal disconnected",
        description="Trader unable to connect to Bloomberg at desk B2",
        reporter="j.trader",
        category=category,
        priority=priority,
    )


@pytest.fixture
def manager():
    return IncidentManager()


class TestOpenIncident:
    def test_open_stores_incident(self, manager):
        inc = make_incident()
        manager.open_incident(inc)
        assert manager._get("INC-001") is inc

    def test_open_duplicate_raises(self, manager):
        inc = make_incident()
        manager.open_incident(inc)
        with pytest.raises(ValueError, match="already exists"):
            manager.open_incident(inc)

    def test_open_adds_audit_entry(self, manager):
        inc = make_incident()
        manager.open_incident(inc)
        assert len(inc.audit_log) == 1
        assert inc.audit_log[0].action == "OPENED"


class TestAssignResolve:
    def test_assign_sets_in_progress(self, manager):
        inc = make_incident()
        manager.open_incident(inc)
        manager.assign("INC-001", "n.cherukuri")
        assert inc.status == IncidentStatus.IN_PROGRESS

    def test_assign_adds_audit(self, manager):
        inc = make_incident()
        manager.open_incident(inc)
        manager.assign("INC-001", "n.cherukuri")
        actions = [e.action for e in inc.audit_log]
        assert "ASSIGNED" in actions

    def test_resolve_sets_resolved(self, manager):
        inc = make_incident()
        manager.open_incident(inc)
        manager.assign("INC-001", "n.cherukuri")
        manager.resolve("INC-001", "n.cherukuri", "Reconnected Bloomberg BPS")
        assert inc.status == IncidentStatus.RESOLVED

    def test_resolve_sets_timestamp(self, manager):
        inc = make_incident()
        manager.open_incident(inc)
        manager.assign("INC-001", "n.cherukuri")
        manager.resolve("INC-001", "n.cherukuri", "Fixed")
        assert inc.resolved_at is not None

    def test_resolve_twice_raises(self, manager):
        inc = make_incident()
        manager.open_incident(inc)
        manager.assign("INC-001", "n.cherukuri")
        manager.resolve("INC-001", "eng", "Fixed")
        with pytest.raises(ValueError, match="already resolved"):
            manager.resolve("INC-001", "eng", "Fixed again")

    def test_close_requires_resolved_first(self, manager):
        inc = make_incident()
        manager.open_incident(inc)
        with pytest.raises(ValueError, match="resolved"):
            manager.close("INC-001", "eng")


class TestEscalation:
    def test_escalate_sets_status(self, manager):
        inc = make_incident()
        manager.open_incident(inc)
        manager.assign("INC-001", "n.cherukuri")
        manager.escalate("INC-001", "n.cherukuri", "Bloomberg TAC needed")
        assert inc.status == IncidentStatus.ESCALATED

    def test_escalate_adds_audit(self, manager):
        inc = make_incident()
        manager.open_incident(inc)
        manager.assign("INC-001", "n.cherukuri")
        manager.escalate("INC-001", "n.cherukuri", "TAC")
        actions = [e.action for e in inc.audit_log]
        assert "ESCALATED" in actions


class TestSLA:
    def test_p1_sla_threshold_is_15_minutes(self):
        assert SLA_RESPONSE_MINUTES[IncidentPriority.P1] == 15

    def test_p2_sla_threshold_is_60_minutes(self):
        assert SLA_RESPONSE_MINUTES[IncidentPriority.P2] == 60

    def test_sla_not_breached_when_fast(self, manager):
        inc = make_incident(priority=IncidentPriority.P2)
        manager.open_incident(inc)
        manager.assign("INC-001", "eng")
        manager.resolve("INC-001", "eng", "Fixed")
        # resolved_at and created_at are almost the same in tests
        assert inc.is_sla_breached() is False

    def test_sla_breached_when_old(self, manager):
        inc = make_incident(priority=IncidentPriority.P1)
        inc.created_at = datetime.now() - timedelta(hours=2)
        manager.open_incident(inc)
        assert inc.is_sla_breached() is True

    def test_get_sla_breached_returns_open_only(self, manager):
        inc = make_incident("INC-X", priority=IncidentPriority.P1)
        inc.created_at = datetime.now() - timedelta(hours=2)
        manager.open_incident(inc)
        breached = manager.get_sla_breached()
        assert any(i.incident_id == "INC-X" for i in breached)


class TestFCR:
    def test_fcr_100_percent_no_escalations(self, manager):
        for i in range(3):
            inc = make_incident(f"INC-{i}")
            manager.open_incident(inc)
            manager.assign(f"INC-{i}", "eng")
            manager.resolve(f"INC-{i}", "eng", "Fixed")
        assert manager.first_call_resolution_rate() == pytest.approx(100.0)

    def test_fcr_reduced_by_escalation(self, manager):
        inc1 = make_incident("INC-A")
        manager.open_incident(inc1)
        manager.assign("INC-A", "eng")
        manager.resolve("INC-A", "eng", "Fixed")

        inc2 = make_incident("INC-B")
        manager.open_incident(inc2)
        manager.assign("INC-B", "eng")
        manager.escalate("INC-B", "eng", "TAC needed")
        manager.resolve("INC-B", "eng", "TAC resolved")

        rate = manager.first_call_resolution_rate()
        assert rate == pytest.approx(50.0)

    def test_fcr_zero_when_no_resolved(self, manager):
        assert manager.first_call_resolution_rate() == 0.0


class TestCategoryFilter:
    def test_get_by_category(self, manager):
        manager.open_incident(make_incident("I1", IncidentCategory.BLOOMBERG))
        manager.open_incident(make_incident("I2", IncidentCategory.NETWORK))
        bloomberg = manager.get_by_category(IncidentCategory.BLOOMBERG)
        assert len(bloomberg) == 1
        assert bloomberg[0].incident_id == "I1"

    def test_get_open_excludes_closed(self, manager):
        inc = make_incident("I1")
        manager.open_incident(inc)
        manager.assign("I1", "eng")
        manager.resolve("I1", "eng", "Fixed")
        manager.close("I1", "eng")
        assert len(manager.get_open()) == 0

    def test_get_nonexistent_raises(self, manager):
        with pytest.raises(KeyError, match="not found"):
            manager._get("NO-SUCH-ID")
