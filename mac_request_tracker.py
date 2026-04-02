"""
MAC Request Tracker (Moves, Additions, Changes).

Tracks and manages MAC requests for a capital markets trading floor — the
primary workflow for IT support in financial services environments.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional


class MACType(Enum):
    MOVE = "MOVE"
    ADDITION = "ADDITION"
    CHANGE = "CHANGE"
    DECOMMISSION = "DECOMMISSION"


class RequestStatus(Enum):
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"
    BLOCKED = "BLOCKED"


class Priority(Enum):
    LOW = 1
    NORMAL = 2
    HIGH = 3
    URGENT = 4


@dataclass
class MACRequest:
    request_id: str
    mac_type: MACType
    requester_name: str
    requester_desk: str
    target_desk: Optional[str]
    description: str
    priority: Priority = Priority.NORMAL
    status: RequestStatus = RequestStatus.PENDING
    assigned_to: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.now)
    completed_at: Optional[datetime] = None
    notes: str = ""
    requires_bloomberg_reconfigure: bool = False
    requires_vpn_update: bool = False
    requires_ad_update: bool = False

    def is_active(self) -> bool:
        return self.status in (RequestStatus.PENDING, RequestStatus.IN_PROGRESS)


@dataclass
class MACStats:
    total: int
    pending: int
    in_progress: int
    completed: int
    blocked: int
    urgent_pending: int


class MACRequestTracker:
    """Manages MAC requests for a trading floor environment."""

    def __init__(self) -> None:
        self._requests: dict[str, MACRequest] = {}

    def submit(self, request: MACRequest) -> None:
        if request.request_id in self._requests:
            raise ValueError(f"Request {request.request_id!r} already exists")
        self._requests[request.request_id] = request

    def get(self, request_id: str) -> MACRequest:
        if request_id not in self._requests:
            raise KeyError(f"Request {request_id!r} not found")
        return self._requests[request_id]

    def assign(self, request_id: str, engineer: str) -> None:
        req = self.get(request_id)
        if req.status == RequestStatus.COMPLETED:
            raise ValueError("Cannot assign a completed request")
        req.assigned_to = engineer
        req.status = RequestStatus.IN_PROGRESS

    def complete(self, request_id: str, notes: str = "") -> None:
        req = self.get(request_id)
        if req.status == RequestStatus.COMPLETED:
            raise ValueError("Request is already completed")
        req.status = RequestStatus.COMPLETED
        req.completed_at = datetime.now()
        if notes:
            req.notes = notes

    def cancel(self, request_id: str, reason: str = "") -> None:
        req = self.get(request_id)
        if req.status == RequestStatus.COMPLETED:
            raise ValueError("Cannot cancel a completed request")
        req.status = RequestStatus.CANCELLED
        if reason:
            req.notes = reason

    def block(self, request_id: str, reason: str) -> None:
        req = self.get(request_id)
        req.status = RequestStatus.BLOCKED
        req.notes = reason

    def get_by_status(self, status: RequestStatus) -> list[MACRequest]:
        return [r for r in self._requests.values() if r.status == status]

    def get_urgent_pending(self) -> list[MACRequest]:
        return [
            r for r in self._requests.values()
            if r.status == RequestStatus.PENDING and r.priority == Priority.URGENT
        ]

    def get_requiring_bloomberg_reconfigure(self) -> list[MACRequest]:
        return [
            r for r in self._requests.values()
            if r.requires_bloomberg_reconfigure and r.is_active()
        ]

    def get_stats(self) -> MACStats:
        reqs = list(self._requests.values())
        return MACStats(
            total=len(reqs),
            pending=sum(1 for r in reqs if r.status == RequestStatus.PENDING),
            in_progress=sum(1 for r in reqs if r.status == RequestStatus.IN_PROGRESS),
            completed=sum(1 for r in reqs if r.status == RequestStatus.COMPLETED),
            blocked=sum(1 for r in reqs if r.status == RequestStatus.BLOCKED),
            urgent_pending=sum(
                1 for r in reqs
                if r.status == RequestStatus.PENDING and r.priority == Priority.URGENT
            ),
        )

    def generate_checklist(self, request_id: str) -> list[str]:
        """Return ordered tasks for completing a MAC request."""
        req = self.get(request_id)
        tasks: list[str] = []

        if req.mac_type == MACType.MOVE:
            tasks += [
                f"Confirm new desk location: {req.target_desk}",
                "Disconnect and label all cables at current desk",
                "Transport and reconnect workstation hardware",
                "Verify network connectivity at new location (ping test)",
            ]
        elif req.mac_type == MACType.ADDITION:
            tasks += [
                "Procure and configure new hardware",
                "Image workstation to standard build",
                "Connect to LAN and verify DHCP assignment",
            ]
        elif req.mac_type == MACType.CHANGE:
            tasks += [
                "Confirm change scope with requester",
                "Back up user data if hardware swap required",
                "Apply configuration change",
                "Verify change with user sign-off",
            ]

        if req.requires_bloomberg_reconfigure:
            tasks.append("Reconfigure Bloomberg Terminal at new desk (BPS setup, licence transfer)")
        if req.requires_vpn_update:
            tasks.append("Update VPN profile and verify remote access connectivity")
        if req.requires_ad_update:
            tasks.append("Update Active Directory — OU, group membership, desk attribute")

        tasks.append(f"Close MAC request {request_id} in Jira / ServiceNow")
        return tasks
