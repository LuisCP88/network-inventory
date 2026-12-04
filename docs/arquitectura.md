# Arquitectura

## Visión general (híbrida on-premise + nube)

```mermaid
flowchart LR
    subgraph OnPrem["HomeLab (red local)"]
        Scanner["Scanner agent (nmap)<br/>cron / systemd timer"]
        WG["WireGuard / Tailscale"]
    end

    subgraph AWS["AWS VPC (free tier)"]
        subgraph EC2["EC2 + Docker"]
            API["FastAPI backend :8000"]
            DB[("PostgreSQL")]
            Prom["Prometheus :9090"]
            Graf["Grafana :3000"]
        end
        SG["Security Groups<br/>443 abierto · resto solo VPN"]
    end

    Scanner -->|"HTTPS + X-API-Key"| API
    API --> DB
    Prom -->|"GET /metrics cada 15s"| API
    Graf --> Prom
    Graf -->|"Alerta: servicio caído / latencia alta"| TG["Telegram"]
    Dev["git push"] --> GH["GitHub Actions<br/>tests → build → push"]
    GH --> GHCR["GitHub Container Registry"]
    GHCR -->|"docker compose pull"| EC2
    WG -.->|"acceso remoto seguro"| EC2
```

## Decisiones de diseño (y por qué)

1. **El escáner vive on-premise, nunca en AWS.** Los escaneos activos desde
   EC2 hacia redes externas pueden activar alertas de abuso de AWS. Además,
   esto convierte al proyecto en una demostración de arquitectura híbrida.
2. **Autenticación por API Key** (`X-API-Key`) en el endpoint de ingesta
   `POST /scan`. En producción se servirá detrás de HTTPS.
3. **Métricas estilo SRE**: la API expone `/metrics` (latencia, nº de
   peticiones, códigos de estado) para que Prometheus recolecte señales
   reales de la aplicación, no solo del servidor.
4. **Acceso de administración por VPN** (WireGuard/Tailscale): ningún puerto
   de gestión (SSH, Grafana, Prometheus) se expone directamente a internet.
5. **CI/CD en GitHub Actions**: cada push a `main` ejecuta tests, construye
   las imágenes Docker y las publica en GHCR. El despliegue es un simple
   `docker compose pull && up -d` en el servidor.

## Estado actual y siguientes pasos

- [x] Esqueleto funcional: API + scanner + compose + CI.
- [ ] HomeLab: Ubuntu Server + WireGuard + Docker, automatizado con Ansible.
- [ ] Terraform: VPC + EC2 + SG + IAM (este archivo, `terraform/main.tf`).
- [ ] Alertas Grafana → Telegram.
- [ ] Marcar dispositivos "down" tras N escaneos sin aparecer.
- [ ] Migración a Alembic en lugar de `create_all`.
