"""
Incident Manager — Jira/ServiceNow-style ticketing for trading floor IT.

Manages incident lifecycle, SLA tracking, FCA-compliance audit logging,
and escalation to Tier 2 / Bloomberg TAC for capital markets environments.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Optional


class IncidentCategory(Enum):
    BLOOMBERG = "BLOOMBERG"
    END_USER = "END_USER"
    NETWORK = "NETWORK"
    VPN = "VPN"
    VOICE_VIDEO = "VOICE_VIDEO"
    ACCESS = "ACCESS"
    HARDWARE = "HARDWARE"
    OTHER = "OTHER"


class IncidentPriority(Enum):
    P1 = 1  # Critical — trading impact
    P2 = 2  # High — single user blocked
    P3 = 3  # Medium — degraded service
    P4 = 4  # Low — general request


class IncidentStatus(Enum):
    OPEN = "OPEN"
    IN_PROGRESS = "IN_PROGRESS"
    PENDING_USER = "PENDING_USER"
    ESCALATED = "ESCALATED"
    RESOLVED = "RESOLVED"
    CLOSED = "CLOSED"


# SLA response times by priority (minutes)
SLA_RESPONSE_MINUTES = {
    IncidentPriority.P1: 15,
    IncidentPriority.P2: 60,
    IncidentPriority.P3: 240,
    IncidentPriority.P4: 480,
}


@dataclass
class AuditEntry:
    timestamp: datetime
    action: str
    actor: str
    detail: str


@dataclass
class Incident:
    incident_id: str
    title: str
    description: str
    reporter: str
    category: IncidentCategory
    priority: IncidentPriority
    status: IncidentStatus = IncidentStatus.OPEN
    assigned_to: Optional[str] = None
    resolution_notes: str = ""
    created_at: datetime = field(default_factory=datetime.now)
    resolved_at: Optional[datetime] = None
    audit_log: list[AuditEntry] = field(default_factory=list)

    def is_sla_breached(self) -> bool:
        threshold = timedelta(minutes=SLA_RESPONSE_MINUTES[self.priority])
        reference = self.resolved_at if self.resolved_at else datetime.now()
        return (reference - self.created_at) > threshold

    def response_time_minutes(self) -> float:
        end = self.resolved_at if self.resolved_at else datetime.now()
        return (end - self.created_at).total_seconds() / 60


class IncidentManager:
    """Manages incident lifecycle for trading floor IT support."""

    def __init__(self) -> None:
        self._incidents: dict[str, Incident] = {}

    def open_incident(self, incident: Incident) -> None:
        if incident.incident_id in self._incidents:
            raise ValueError(f"Incident {incident.incident_id!r} already exists")
        self._incidents[incident.incident_id] = incident
        incident.audit_log.append(AuditEntry(
            timestamp=incident.created_at,
            action="OPENED",
            actor=incident.reporter,
            detail=f"Incident opened: {incident.title}",
        ))

    def assign(self, incident_id: str, engineer: str) -> None:
        inc = self._get(incident_id)
        inc.assigned_to = engineer
        inc.status = IncidentStatus.IN_PROGRESS
        inc.audit_log.append(AuditEntry(
            timestamp=datetime.now(), action="ASSIGNED",
            actor=engineer, detail=f"Assigned to {engineer}",
        ))

    def escalate(self, incident_id: str, escalated_by: str, reason: str) -> None:
        inc = self._get(incident_id)
        inc.status = IncidentStatus.ESCALATED
        inc.audit_log.append(AuditEntry(
            timestamp=datetime.now(), action="ESCALATED",
            actor=escalated_by, detail=f"Escalated: {reason}",
        ))

    def resolve(self, incident_id: str, resolved_by: str, resolution: str) -> None:
        inc = self._get(incident_id)
        if inc.status == IncidentStatus.RESOLVED:
            raise ValueError("Incident is already resolved")
        inc.status = IncidentStatus.RESOLVED
        inc.resolved_at = datetime.now()
        inc.resolution_notes = resolution
        inc.audit_log.append(AuditEntry(
            timestamp=inc.resolved_at, action="RESOLVED",
            actor=resolved_by, detail=resolution,
        ))

    def close(self, incident_id: str, closed_by: str) -> None:
        inc = self._get(incident_id)
        if inc.status != IncidentStatus.RESOLVED:
            raise ValueError("Only resolved incidents can be closed")
        inc.status = IncidentStatus.CLOSED
        inc.audit_log.append(AuditEntry(
            timestamp=datetime.now(), action="CLOSED",
            actor=closed_by, detail="Incident closed",
        ))

    def get_sla_breached(self) -> list[Incident]:
        return [
            inc for inc in self._incidents.values()
            if inc.status not in (IncidentStatus.RESOLVED, IncidentStatus.CLOSED)
            and inc.is_sla_breached()
        ]

    def get_by_category(self, category: IncidentCategory) -> list[Incident]:
        return [i for i in self._incidents.values() if i.category == category]

    def get_open(self) -> list[Incident]:
        return [
            i for i in self._incidents.values()
            if i.status not in (IncidentStatus.RESOLVED, IncidentStatus.CLOSED)
        ]

    def first_call_resolution_rate(self) -> float:
        """FCR: resolved incidents that were never escalated."""
        resolved = [
            i for i in self._incidents.values()
            if i.status in (IncidentStatus.RESOLVED, IncidentStatus.CLOSED)
        ]
        if not resolved:
            return 0.0
        fcr = sum(
            1 for i in resolved
            if not any(e.action == "ESCALATED" for e in i.audit_log)
        )
        return fcr / len(resolved) * 100

    def _get(self, incident_id: str) -> Incident:
        if incident_id not in self._incidents:
            raise KeyError(f"Incident {incident_id!r} not found")
        return self._incidents[incident_id]
