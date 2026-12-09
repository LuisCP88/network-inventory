# Network Inventory & Monitoring Platform

> Hybrid (on-premise + cloud) network inventory platform: a local scanner agent
> discovers devices with nmap and reports them to a REST API, with full
> CI/CD, containerization and SRE-style observability.

![CI](https://github.com/LuisCP88/network-inventory/actions/workflows/ci.yml/badge.svg)

## Architecture

```mermaid
flowchart LR
    subgraph OnPrem["HomeLab (on-premise)"]
        Scanner["Scanner agent<br/>(nmap)"]
    end
    subgraph Cloud["AWS (free tier)"]
        API["FastAPI backend"]
        DB[("PostgreSQL")]
        Prom["Prometheus"]
        Graf["Grafana"]
    end
    Scanner -->|"HTTPS + API Key"| API
    API --> DB
    Prom -->|"scrapes /metrics"| API
    Graf --> Prom
    Graf -->|"alerts"| TG["Telegram"]
    DB -->|"inventory table"| Graf
    GH["GitHub Actions"] -->|"build & push images"| GHCR["GHCR"]
    GHCR --> Cloud
```

## Components

| Component   | Path       | Description                                        |
| ----------- | ---------- | -------------------------------------------------- |
| `backend/`  | FastAPI    | REST API + PostgreSQL + `/metrics` (Prometheus)    |
| `scanner/`  | Python     | nmap agent running on the local network            |
| `monitoring/` | Prometheus + Grafana | Metrics, alerts and PostgreSQL inventory dashboard |
| `terraform/` | Terraform | AWS infra as code (VPC, EC2, SG, IAM) |
| `.github/`  | Actions    | CI: tests → build → push images to GHCR            |

## Quickstart (local)

```bash
cp .env.example .env   # set a real API_KEY
docker compose up --build
```

- API docs: http://localhost:8000/docs
- Metrics: http://localhost:8000/metrics
- Prometheus: http://localhost:9090
- Grafana: http://localhost:3000

The Grafana dashboard combines Prometheus metrics with a PostgreSQL-backed
**Device inventory** table (IP, MAC, hostname, status, open ports and last seen).

Run the scanner against your local subnet:

```bash
cd scanner
pip install -r requirements.txt   # requires nmap installed on the host
API_URL=http://localhost:8000 API_KEY=change-me SCAN_SUBNET=192.168.1.0/24 python agent.py
```

## Security notes

- The scanner **never runs in the cloud** (active scans from EC2 can trigger
  AWS abuse alerts). It runs on-premise and reports over HTTPS + API key.
- Remote access to the HomeLab goes through WireGuard/Tailscale — no SSH or
  management ports exposed to the internet.

## Roadmap

- [x] Project skeleton: API, scanner, Docker, CI
- [ ] HomeLab base automated with Ansible
- [x] AWS deployment with Terraform
- [x] Prometheus + Grafana alerts to Telegram
- [x] PostgreSQL device inventory table in Grafana
- [ ] ChatOps bot (status / logs / deploy)
- [ ] k3s + Helm + ArgoCD (GitOps)
