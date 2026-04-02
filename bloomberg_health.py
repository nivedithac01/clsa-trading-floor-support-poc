"""
Bloomberg Terminal Health Checker.

Simulates monitoring Bloomberg Terminal connectivity and data-feed health
for a capital markets trading floor IT support environment.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime
from typing import Optional


class FeedStatus(Enum):
    OK = "OK"
    DEGRADED = "DEGRADED"
    DOWN = "DOWN"
    UNKNOWN = "UNKNOWN"


class ComponentStatus(Enum):
    CONNECTED = "CONNECTED"
    DISCONNECTED = "DISCONNECTED"
    PARTIAL = "PARTIAL"


@dataclass
class BloombergTerminal:
    terminal_id: str
    desk_location: str
    trader_name: str
    bloomberg_version: str = "BPS 10.4"
    is_bvps_enabled: bool = True
    is_btca_enabled: bool = True
    data_feed_status: FeedStatus = FeedStatus.OK
    component_status: ComponentStatus = ComponentStatus.CONNECTED
    last_heartbeat: Optional[datetime] = None
    error_code: Optional[str] = None

    def is_healthy(self) -> bool:
        return (
            self.component_status == ComponentStatus.CONNECTED
            and self.data_feed_status in (FeedStatus.OK, FeedStatus.DEGRADED)
        )


@dataclass
class HealthCheckResult:
    terminal_id: str
    desk_location: str
    trader_name: str
    overall_healthy: bool
    issues: list[str] = field(default_factory=list)
    recommended_actions: list[str] = field(default_factory=list)
    severity: str = "OK"  # OK | WARNING | CRITICAL


class BloombergHealthChecker:
    """Checks Bloomberg Terminal health across a trading floor."""

    def __init__(self, terminals: list[BloombergTerminal]) -> None:
        self._terminals: dict[str, BloombergTerminal] = {t.terminal_id: t for t in terminals}

    def check_terminal(self, terminal_id: str) -> HealthCheckResult:
        if terminal_id not in self._terminals:
            raise ValueError(f"Terminal {terminal_id!r} not found")

        t = self._terminals[terminal_id]
        issues: list[str] = []
        actions: list[str] = []
        severity = "OK"

        if t.component_status == ComponentStatus.DISCONNECTED:
            issues.append(f"Terminal {terminal_id} is not connected")
            actions.append(f"Check Bloomberg network connection for desk {t.desk_location}")
            severity = "CRITICAL"

        elif t.component_status == ComponentStatus.PARTIAL:
            issues.append(f"Terminal {terminal_id} has partial connectivity")
            actions.append("Restart Bloomberg BPS service and check licence status")
            severity = "WARNING"

        if t.data_feed_status == FeedStatus.DOWN:
            issues.append(f"Data feed DOWN for {t.trader_name} at {t.desk_location}")
            actions.append("Escalate to Bloomberg TAC; check firewall rules for port 8194/8196")
            severity = "CRITICAL"

        elif t.data_feed_status == FeedStatus.DEGRADED:
            issues.append(f"Data feed DEGRADED for {t.trader_name} — possible packet loss")
            actions.append("Run Bloomberg connectivity test (CONN <GO>) and check LAN utilisation")
            if severity != "CRITICAL":
                severity = "WARNING"

        if t.data_feed_status == FeedStatus.UNKNOWN:
            issues.append(f"Feed status UNKNOWN for terminal {terminal_id}")
            actions.append("Trigger manual heartbeat check and verify Bloomberg service is running")
            if severity == "OK":
                severity = "WARNING"

        if t.error_code:
            issues.append(f"Bloomberg error code: {t.error_code}")
            actions.append(f"Look up error code {t.error_code} in Bloomberg KB; raise TAC case if unresolved")
            if severity == "OK":
                severity = "WARNING"

        if t.is_bvps_enabled is False and severity == "OK":
            issues.append("Bloomberg BVPS not enabled — valuation pricing unavailable")
            actions.append("Enable BVPS via Bloomberg account management")
            severity = "WARNING"

        overall_healthy = len(issues) == 0
        return HealthCheckResult(
            terminal_id=terminal_id,
            desk_location=t.desk_location,
            trader_name=t.trader_name,
            overall_healthy=overall_healthy,
            issues=issues,
            recommended_actions=actions,
            severity=severity,
        )

    def check_all_terminals(self) -> list[HealthCheckResult]:
        return [self.check_terminal(tid) for tid in self._terminals]

    def get_critical_terminals(self) -> list[HealthCheckResult]:
        return [r for r in self.check_all_terminals() if r.severity == "CRITICAL"]

    def get_unhealthy_terminals(self) -> list[HealthCheckResult]:
        return [r for r in self.check_all_terminals() if not r.overall_healthy]

    def floor_summary(self) -> dict:
        results = self.check_all_terminals()
        return {
            "total": len(results),
            "healthy": sum(1 for r in results if r.overall_healthy),
            "warning": sum(1 for r in results if r.severity == "WARNING"),
            "critical": sum(1 for r in results if r.severity == "CRITICAL"),
        }


def make_sample_floor() -> list[BloombergTerminal]:
    return [
        BloombergTerminal("BBG-001", "Floor 2 - Desk A1", "J. Harrison",
                          data_feed_status=FeedStatus.OK,
                          component_status=ComponentStatus.CONNECTED),
        BloombergTerminal("BBG-002", "Floor 2 - Desk A2", "S. Patel",
                          data_feed_status=FeedStatus.DEGRADED,
                          component_status=ComponentStatus.CONNECTED),
        BloombergTerminal("BBG-003", "Floor 2 - Desk B1", "R. Kimura",
                          data_feed_status=FeedStatus.DOWN,
                          component_status=ComponentStatus.DISCONNECTED,
                          error_code="B#4401"),
    ]
