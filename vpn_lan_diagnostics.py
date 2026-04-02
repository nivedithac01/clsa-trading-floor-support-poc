"""
VPN & LAN Diagnostics Toolkit.

Simulates Tier 1 network diagnostics for remote VPN users and LAN
connectivity issues — a core daily task for trading floor IT support.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class ConnectivityStatus(Enum):
    CONNECTED = "CONNECTED"
    DISCONNECTED = "DISCONNECTED"
    PARTIAL = "PARTIAL"


class IPAssignmentMethod(Enum):
    DHCP = "DHCP"
    STATIC = "STATIC"
    APIPA = "APIPA"  # 169.254.x.x — DHCP failure indicator


@dataclass
class NetworkInterface:
    name: str
    ip_address: Optional[str]
    subnet_mask: Optional[str]
    gateway: Optional[str]
    dns_servers: list[str] = field(default_factory=list)
    assignment_method: IPAssignmentMethod = IPAssignmentMethod.DHCP
    is_up: bool = True


@dataclass
class VPNProfile:
    profile_name: str
    username: str
    server_address: str
    is_connected: bool = False
    split_tunnelling: bool = True
    last_auth_success: bool = True
    auth_error: Optional[str] = None


@dataclass
class DiagnosticResult:
    check_name: str
    passed: bool
    detail: str
    recommended_action: Optional[str] = None


@dataclass
class NetworkDiagnosticsReport:
    username: str
    overall_connected: bool
    checks: list[DiagnosticResult] = field(default_factory=list)

    @property
    def failed_checks(self) -> list[DiagnosticResult]:
        return [c for c in self.checks if not c.passed]

    @property
    def passed_checks(self) -> list[DiagnosticResult]:
        return [c for c in self.checks if c.passed]


class VPNLANDiagnostics:
    """Runs Tier 1 VPN and LAN diagnostics for a user."""

    def __init__(
        self,
        interface: NetworkInterface,
        vpn_profile: Optional[VPNProfile] = None,
    ) -> None:
        self._iface = interface
        self._vpn = vpn_profile

    def run_full_diagnostics(self, username: str) -> NetworkDiagnosticsReport:
        checks: list[DiagnosticResult] = []

        # 1. Interface up check
        checks.append(self._check_interface_up())
        # 2. DHCP / IP assignment
        checks.append(self._check_ip_assignment())
        # 3. Gateway reachability
        checks.append(self._check_gateway())
        # 4. DNS resolution
        checks.append(self._check_dns())
        # 5. VPN (if profile present)
        if self._vpn is not None:
            checks.append(self._check_vpn_connection())
            checks.append(self._check_vpn_auth())

        overall = all(c.passed for c in checks)
        return NetworkDiagnosticsReport(
            username=username,
            overall_connected=overall,
            checks=checks,
        )

    def _check_interface_up(self) -> DiagnosticResult:
        if self._iface.is_up:
            return DiagnosticResult("INTERFACE_UP", True, f"{self._iface.name} is up")
        return DiagnosticResult(
            "INTERFACE_UP", False,
            f"Network interface {self._iface.name!r} is down",
            "Check physical cable or wireless adapter; re-enable adapter in Device Manager",
        )

    def _check_ip_assignment(self) -> DiagnosticResult:
        ip = self._iface.ip_address
        if not ip:
            return DiagnosticResult(
                "IP_ASSIGNED", False,
                "No IP address assigned",
                "Run 'ipconfig /release && ipconfig /renew'; check DHCP server availability",
            )
        if self._iface.assignment_method == IPAssignmentMethod.APIPA:
            return DiagnosticResult(
                "IP_ASSIGNED", False,
                f"APIPA address detected ({ip}) — DHCP server unreachable",
                "DHCP server may be down; check LAN switch port and DHCP scope",
            )
        return DiagnosticResult("IP_ASSIGNED", True, f"IP assigned: {ip} ({self._iface.assignment_method.value})")

    def _check_gateway(self) -> DiagnosticResult:
        gw = self._iface.gateway
        if not gw:
            return DiagnosticResult(
                "GATEWAY_REACHABLE", False,
                "No default gateway configured",
                "Check DHCP scope options or static network config",
            )
        # Simulate ping — if IP is APIPA or missing, gateway is unreachable
        if (
            not self._iface.ip_address
            or self._iface.assignment_method == IPAssignmentMethod.APIPA
        ):
            return DiagnosticResult(
                "GATEWAY_REACHABLE", False,
                f"Gateway {gw} unreachable — no valid IP on interface",
                "Resolve IP assignment issue first",
            )
        return DiagnosticResult("GATEWAY_REACHABLE", True, f"Gateway {gw} reachable")

    def _check_dns(self) -> DiagnosticResult:
        if not self._iface.dns_servers:
            return DiagnosticResult(
                "DNS_RESOLVING", False,
                "No DNS servers configured",
                "Add DNS servers (e.g. 8.8.8.8) via DHCP or static config",
            )
        # If interface is healthy, DNS is assumed to resolve
        if (
            self._iface.is_up
            and self._iface.ip_address
            and self._iface.assignment_method != IPAssignmentMethod.APIPA
        ):
            return DiagnosticResult(
                "DNS_RESOLVING", True,
                f"DNS resolving via {self._iface.dns_servers[0]}",
            )
        return DiagnosticResult(
            "DNS_RESOLVING", False,
            "DNS resolution failing — dependent on IP/gateway fix",
            "Flush DNS cache: 'ipconfig /flushdns'; verify DNS server addresses",
        )

    def _check_vpn_connection(self) -> DiagnosticResult:
        assert self._vpn is not None
        if self._vpn.is_connected:
            return DiagnosticResult(
                "VPN_CONNECTED", True,
                f"VPN '{self._vpn.profile_name}' connected to {self._vpn.server_address}",
            )
        return DiagnosticResult(
            "VPN_CONNECTED", False,
            f"VPN '{self._vpn.profile_name}' not connected",
            f"Connect via VPN client to {self._vpn.server_address}; check firewall rules for UDP 4500/500",
        )

    def _check_vpn_auth(self) -> DiagnosticResult:
        assert self._vpn is not None
        if self._vpn.last_auth_success:
            return DiagnosticResult("VPN_AUTH_OK", True, "VPN authentication successful")
        err = self._vpn.auth_error or "Unknown auth error"
        return DiagnosticResult(
            "VPN_AUTH_OK", False,
            f"VPN authentication failed: {err}",
            "Verify credentials; check MFA token; reset password via IT portal if locked",
        )
