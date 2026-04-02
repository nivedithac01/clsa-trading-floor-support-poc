"""Tests for MAC Request Tracker."""
import pytest
from mac_request_tracker import (
    MACRequest, MACType, RequestStatus, Priority, MACRequestTracker,
)


def make_request(req_id="REQ-001", mac_type=MACType.MOVE, priority=Priority.NORMAL,
                 bloomberg=False, vpn=False, ad=False):
    return MACRequest(
        request_id=req_id,
        mac_type=mac_type,
        requester_name="J. Trader",
        requester_desk="Floor 2 - A1",
        target_desk="Floor 3 - B5",
        description="Trader relocation",
        priority=priority,
        requires_bloomberg_reconfigure=bloomberg,
        requires_vpn_update=vpn,
        requires_ad_update=ad,
    )


@pytest.fixture
def tracker():
    return MACRequestTracker()


class TestSubmit:
    def test_submit_stores_request(self, tracker):
        req = make_request()
        tracker.submit(req)
        assert tracker.get("REQ-001") is req

    def test_submit_duplicate_raises(self, tracker):
        req = make_request()
        tracker.submit(req)
        with pytest.raises(ValueError, match="already exists"):
            tracker.submit(req)

    def test_initial_status_pending(self, tracker):
        req = make_request()
        tracker.submit(req)
        assert tracker.get("REQ-001").status == RequestStatus.PENDING


class TestAssign:
    def test_assign_sets_engineer(self, tracker):
        tracker.submit(make_request())
        tracker.assign("REQ-001", "N. Cherukuri")
        assert tracker.get("REQ-001").assigned_to == "N. Cherukuri"

    def test_assign_changes_status(self, tracker):
        tracker.submit(make_request())
        tracker.assign("REQ-001", "N. Cherukuri")
        assert tracker.get("REQ-001").status == RequestStatus.IN_PROGRESS

    def test_assign_completed_raises(self, tracker):
        tracker.submit(make_request())
        tracker.assign("REQ-001", "eng")
        tracker.complete("REQ-001")
        with pytest.raises(ValueError, match="completed"):
            tracker.assign("REQ-001", "eng2")


class TestComplete:
    def test_complete_sets_status(self, tracker):
        tracker.submit(make_request())
        tracker.assign("REQ-001", "eng")
        tracker.complete("REQ-001", notes="Done")
        assert tracker.get("REQ-001").status == RequestStatus.COMPLETED

    def test_complete_sets_timestamp(self, tracker):
        tracker.submit(make_request())
        tracker.assign("REQ-001", "eng")
        tracker.complete("REQ-001")
        assert tracker.get("REQ-001").completed_at is not None

    def test_complete_twice_raises(self, tracker):
        tracker.submit(make_request())
        tracker.assign("REQ-001", "eng")
        tracker.complete("REQ-001")
        with pytest.raises(ValueError, match="already completed"):
            tracker.complete("REQ-001")


class TestCancelBlock:
    def test_cancel_pending(self, tracker):
        tracker.submit(make_request())
        tracker.cancel("REQ-001", "No longer needed")
        assert tracker.get("REQ-001").status == RequestStatus.CANCELLED

    def test_cancel_sets_reason(self, tracker):
        tracker.submit(make_request())
        tracker.cancel("REQ-001", "No longer needed")
        assert "No longer needed" in tracker.get("REQ-001").notes

    def test_cancel_completed_raises(self, tracker):
        tracker.submit(make_request())
        tracker.assign("REQ-001", "eng")
        tracker.complete("REQ-001")
        with pytest.raises(ValueError, match="completed"):
            tracker.cancel("REQ-001")

    def test_block_sets_status(self, tracker):
        tracker.submit(make_request())
        tracker.block("REQ-001", "Awaiting desk availability")
        assert tracker.get("REQ-001").status == RequestStatus.BLOCKED


class TestStats:
    def test_stats_counts(self, tracker):
        tracker.submit(make_request("R1"))
        tracker.submit(make_request("R2"))
        tracker.submit(make_request("R3", priority=Priority.URGENT))
        tracker.assign("R2", "eng")
        tracker.complete("R2")
        stats = tracker.get_stats()
        assert stats.total == 3
        assert stats.pending == 2
        assert stats.completed == 1
        assert stats.urgent_pending == 1

    def test_get_urgent_pending(self, tracker):
        tracker.submit(make_request("R1", priority=Priority.URGENT))
        tracker.submit(make_request("R2", priority=Priority.NORMAL))
        urgent = tracker.get_urgent_pending()
        assert len(urgent) == 1
        assert urgent[0].request_id == "R1"

    def test_bloomberg_reconfigure_filter(self, tracker):
        tracker.submit(make_request("R1", bloomberg=True))
        tracker.submit(make_request("R2", bloomberg=False))
        results = tracker.get_requiring_bloomberg_reconfigure()
        assert len(results) == 1
        assert results[0].request_id == "R1"


class TestChecklist:
    def test_move_checklist_has_disconnect_step(self, tracker):
        tracker.submit(make_request("R1", mac_type=MACType.MOVE))
        checklist = tracker.generate_checklist("R1")
        assert any("disconnect" in step.lower() or "cable" in step.lower() for step in checklist)

    def test_addition_checklist_has_image_step(self, tracker):
        tracker.submit(make_request("R1", mac_type=MACType.ADDITION))
        checklist = tracker.generate_checklist("R1")
        assert any("image" in step.lower() for step in checklist)

    def test_bloomberg_reconfigure_in_checklist(self, tracker):
        tracker.submit(make_request("R1", bloomberg=True))
        checklist = tracker.generate_checklist("R1")
        assert any("bloomberg" in step.lower() for step in checklist)

    def test_vpn_update_in_checklist(self, tracker):
        tracker.submit(make_request("R1", vpn=True))
        checklist = tracker.generate_checklist("R1")
        assert any("vpn" in step.lower() for step in checklist)

    def test_ad_update_in_checklist(self, tracker):
        tracker.submit(make_request("R1", ad=True))
        checklist = tracker.generate_checklist("R1")
        assert any("active directory" in step.lower() for step in checklist)

    def test_checklist_always_ends_with_close(self, tracker):
        tracker.submit(make_request("R1"))
        checklist = tracker.generate_checklist("R1")
        assert "jira" in checklist[-1].lower() or "servicenow" in checklist[-1].lower()
