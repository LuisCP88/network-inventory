"""Network scanner agent.

Runs nmap against the local subnet and reports discovered hosts to the
backend API over HTTPS + API key. Designed to run on-premise (HomeLab),
NEVER in a public cloud instance (active scans from EC2 can trigger AWS
abuse alerts).
"""

import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

import requests

API_URL = os.getenv("API_URL", "http://localhost:8000")
API_KEY = os.getenv("API_KEY", "change-me")
SCAN_SUBNET = os.getenv("SCAN_SUBNET", "192.168.1.0/24")
# "-sV --top-ports 100" needs root/sudo on Linux; use "-sn" for a ping-only sweep.
NMAP_ARGS = os.getenv("NMAP_ARGS", "-sV --top-ports 100").split()


def run_nmap(subnet: str) -> ET.Element:
    """Run nmap and return the parsed XML output."""
    cmd = ["nmap", "-oX", "-", *NMAP_ARGS, subnet]
    result = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return ET.fromstring(result.stdout)


def parse_hosts(root: ET.Element) -> list[dict]:
    hosts = []
    for host in root.findall("host"):
        state = host.find("status")
        status = state.get("state", "up") if state is not None else "up"

        ip = mac = None
        for addr in host.findall("address"):
            if addr.get("addrtype") == "ipv4":
                ip = addr.get("addr")
            elif addr.get("addrtype") == "mac":
                mac = addr.get("addr")
        if not ip:
            continue

        hostname = None
        hn = host.find("hostnames/hostname")
        if hn is not None:
            hostname = hn.get("name")

        ports = []
        for port in host.findall("ports/port"):
            pstate = port.find("state")
            if pstate is None or pstate.get("state") != "open":
                continue
            service = port.find("service")
            ports.append(
                {
                    "port": int(port.get("portid")),
                    "protocol": port.get("protocol", "tcp"),
                    "service": service.get("name") if service is not None else None,
                }
            )

        hosts.append(
            {"ip": ip, "mac": mac, "hostname": hostname, "status": status, "open_ports": ports}
        )
    return hosts


def main() -> int:
    print(f"Scanning {SCAN_SUBNET} ...")
    root = run_nmap(SCAN_SUBNET)
    report = {
        "subnet": SCAN_SUBNET,
        "scanned_at": datetime.now(timezone.utc).isoformat(),
        "hosts": parse_hosts(root),
    }
    resp = requests.post(
        f"{API_URL}/scan",
        json=report,
        headers={"X-API-Key": API_KEY},
        timeout=30,
    )
    resp.raise_for_status()
    print(f"Reported {len(report['hosts'])} hosts -> {resp.json()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
