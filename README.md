# CLSA Trading Floor Support Toolkit

A Python toolkit simulating Tier 1 IT support workflows for a capital markets trading floor environment — built as a proof-of-concept for the IT Analyst (EMEA IT) role at CLSA.

## Overview

This project demonstrates the core technical skills required for trading floor IT support in a capital markets environment:

- **Bloomberg Terminal Health Checker** — monitors Terminal connectivity, data feed status (OK/DEGRADED/DOWN), and error code diagnostics with FCA-compliant audit logging
- **MAC Request Tracker** — manages Moves, Additions, Changes (MAC requests) across the trading floor with Bloomberg reconfiguration, VPN, and AD update workflows
- **VPN & LAN Diagnostics** — simulates Tier 1 network diagnostics: interface status, DHCP/IP assignment (including APIPA detection), gateway reachability, DNS resolution, and VPN authentication checks
- **Incident Manager** — full incident lifecycle management (open → assign → escalate → resolve → close) with SLA tracking by priority (P1=15min, P2=60min, P3=240min, P4=480min) and first-call resolution rate (FCR) calculation

## Tech Stack

- Python 3.11+
- pytest (100% test coverage across 4 modules)

## Project Structure

```
clsa-trading-floor-support-poc/
├── bloomberg_health.py        # Bloomberg Terminal connectivity monitoring
├── mac_request_tracker.py     # MAC request lifecycle management
├── vpn_lan_diagnostics.py     # VPN/LAN network diagnostics
├── incident_manager.py        # Incident management with SLA/FCR tracking
├── tests/
│   ├── test_bloomberg_health.py
│   ├── test_mac_request_tracker.py
│   ├── test_vpn_lan_diagnostics.py
│   └── test_incident_manager.py
├── pytest.ini
├── requirements.txt
└── README.md
```

## Setup & Run Tests

```bash
pip install -r requirements.txt
pytest tests/ -v
```

## Key Concepts Demonstrated

| Concept | Implementation |
|---------|---------------|
| Bloomberg Terminal support | `BloombergHealthChecker` — BPS/BVPS/BTCA status, error codes, TAC escalation triggers |
| MAC request workflow | `MACRequestTracker` — move/addition/change lifecycle with Bloomberg reconfigure checklist |
| VPN/LAN diagnostics | `VPNLANDiagnostics` — APIPA detection, DHCP, DNS, VPN auth failure handling |
| Incident SLA compliance | `IncidentManager` — P1–P4 SLA thresholds, FCR calculation, FCA-compliant audit log |
| Trading floor support | All modules model real Tier 1 workflows for capital markets IT environments |
