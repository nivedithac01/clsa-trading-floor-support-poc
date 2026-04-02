"""Tests for VPN & LAN Diagnostics."""
import pytest
from vpn_lan_diagnostics import (
    NetworkInterface, VPNProfile, VPNLANDiagnostics,
    IPAssignmentMethod, ConnectivityStatus,
)


def make_healthy_interface():
    return NetworkInterface(
        name="Ethernet",
        ip_address="10.0.1.50",
        subnet_mask="255.255.255.0",
        gateway="10.0.1.1",
        dns_servers=["10.0.0.1", "8.8.8.8"],
        assignment_method=IPAssignmentMethod.DHCP,
        is_up=True,
    )


def make_healthy_vpn():
    return VPNProfile(
        profile_name="CLSA-VPN",
        username="j.trader",
        server_address="vpn.clsa.com",
        is_connected=True,
        last_auth_success=True,
    )


class TestHealthyConnection:
    def test_all_checks_pass(self):
        diag = VPNLANDiagnostics(make_healthy_interface(), make_healthy_vpn())
        report = diag.run_full_diagnostics("j.trader")
        assert report.overall_connected is True

    def test_no_failed_checks(self):
        diag = VPNLANDiagnostics(make_healthy_interface(), make_healthy_vpn())
        report = diag.run_full_diagnostics("j.trader")
        assert len(report.failed_checks) == 0

    def test_username_preserved(self):
        diag = VPNLANDiagnostics(make_healthy_interface())
        report = diag.run_full_diagnostics("test.user")
        assert report.username == "test.user"


class TestInterfaceDown:
    def test_interface_down_fails(self):
        iface = make_healthy_interface()
        iface.is_up = False
        diag = VPNLANDiagnostics(iface)
        report = diag.run_full_diagnostics("user")
        assert report.overall_connected is False

    def test_interface_down_check_fails(self):
        iface = make_healthy_interface()
        iface.is_up = False
        diag = VPNLANDiagnostics(iface)
        report = diag.run_full_diagnostics("user")
        failed_names = [c.check_name for c in report.failed_checks]
        assert "INTERFACE_UP" in failed_names

    def test_interface_down_action_mentions_device_manager(self):
        iface = make_healthy_interface()
        iface.is_up = False
        diag = VPNLANDiagnostics(iface)
        report = diag.run_full_diagnostics("user")
        failed = next(c for c in report.failed_checks if c.check_name == "INTERFACE_UP")
        assert "device manager" in failed.recommended_action.lower()


class TestIPAssignment:
    def test_no_ip_fails(self):
        iface = make_healthy_interface()
        iface.ip_address = None
        diag = VPNLANDiagnostics(iface)
        report = diag.run_full_diagnostics("user")
        failed_names = [c.check_name for c in report.failed_checks]
        assert "IP_ASSIGNED" in failed_names

    def test_apipa_address_fails(self):
        iface = make_healthy_interface()
        iface.ip_address = "169.254.10.5"
        iface.assignment_method = IPAssignmentMethod.APIPA
        diag = VPNLANDiagnostics(iface)
        report = diag.run_full_diagnostics("user")
        failed_names = [c.check_name for c in report.failed_checks]
        assert "IP_ASSIGNED" in failed_names

    def test_apipa_action_mentions_dhcp(self):
        iface = make_healthy_interface()
        iface.ip_address = "169.254.10.5"
        iface.assignment_method = IPAssignmentMethod.APIPA
        diag = VPNLANDiagnostics(iface)
        report = diag.run_full_diagnostics("user")
        failed = next(c for c in report.failed_checks if c.check_name == "IP_ASSIGNED")
        assert "dhcp" in failed.recommended_action.lower()


class TestDNS:
    def test_no_dns_fails(self):
        iface = make_healthy_interface()
        iface.dns_servers = []
        diag = VPNLANDiagnostics(iface)
        report = diag.run_full_diagnostics("user")
        failed_names = [c.check_name for c in report.failed_checks]
        assert "DNS_RESOLVING" in failed_names

    def test_healthy_dns_passes(self):
        diag = VPNLANDiagnostics(make_healthy_interface())
        report = diag.run_full_diagnostics("user")
        passed_names = [c.check_name for c in report.passed_checks]
        assert "DNS_RESOLVING" in passed_names


class TestVPN:
    def test_vpn_not_connected_fails(self):
        vpn = make_healthy_vpn()
        vpn.is_connected = False
        diag = VPNLANDiagnostics(make_healthy_interface(), vpn)
        report = diag.run_full_diagnostics("user")
        failed_names = [c.check_name for c in report.failed_checks]
        assert "VPN_CONNECTED" in failed_names

    def test_vpn_auth_failure_detected(self):
        vpn = make_healthy_vpn()
        vpn.is_connected = True
        vpn.last_auth_success = False
        vpn.auth_error = "Invalid credentials"
        diag = VPNLANDiagnostics(make_healthy_interface(), vpn)
        report = diag.run_full_diagnostics("user")
        failed_names = [c.check_name for c in report.failed_checks]
        assert "VPN_AUTH_OK" in failed_names

    def test_vpn_auth_error_message_in_action(self):
        vpn = make_healthy_vpn()
        vpn.last_auth_success = False
        vpn.auth_error = "Token expired"
        diag = VPNLANDiagnostics(make_healthy_interface(), vpn)
        report = diag.run_full_diagnostics("user")
        failed = next(c for c in report.failed_checks if c.check_name == "VPN_AUTH_OK")
        assert "mfa" in failed.recommended_action.lower() or "password" in failed.recommended_action.lower()

    def test_no_vpn_profile_skips_vpn_checks(self):
        diag = VPNLANDiagnostics(make_healthy_interface(), vpn_profile=None)
        report = diag.run_full_diagnostics("user")
        check_names = [c.check_name for c in report.checks]
        assert "VPN_CONNECTED" not in check_names
        assert "VPN_AUTH_OK" not in check_names
