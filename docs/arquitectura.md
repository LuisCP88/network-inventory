# Arquitectura

## Visión general (híbrida on-premise + nube)

```mermaid
flowchart LR
    subgraph OnPrem["HomeLab (red local)"]
        Scanner["Scanner agent (nmap)<br/>tarea programada"]
        Bot["ChatOps bot<br/>Telegram long polling"]
        WG["WireGuard / Tailscale"]
    end

    subgraph AWS["AWS VPC (free tier)"]
        subgraph EC2["EC2 + Docker"]
            API["FastAPI backend :8000"]
            DB[("PostgreSQL")]
            Prom["Prometheus :9090"]
            Graf["Grafana :3000"]
        end
        SG["Security Groups<br/>solo IP autorizada"]
        SSM["AWS Systems Manager"]
    end

    Scanner -->|"HTTPS + X-API-Key"| API
    API --> DB
    Prom -->|"GET /metrics cada 15s"| API
    Graf --> Prom
    Graf -->|"Alerta: servicio o dispositivo caído"| TG["Telegram"]
    DB -->|"Tabla de inventario"| Graf
    Bot -->|"Comandos y respuestas"| TG
    Bot -->|"/status y /devices"| API
    Bot -->|"/incident: logs de solo lectura"| SSM
    SSM --> API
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
4. **Acceso restringido por Security Group**: SSH, API y Grafana solo aceptan
   la IP pública autorizada del usuario. WireGuard/Tailscale queda para el HomeLab.
5. **CI/CD en GitHub Actions**: cada push a `main` ejecuta tests, construye
   las imágenes Docker y las publica en GHCR. El despliegue es un simple
   `docker compose pull && up -d` en el servidor.
6. **ChatOps sin puertos entrantes**: el bot usa long polling y solo acepta chats
   autorizados. `/incident` ejecuta un comando fijo de solo lectura mediante SSM;
   nunca acepta comandos arbitrarios ni expone Docker socket.

## Estado actual y siguientes pasos

- [x] Esqueleto funcional: API + scanner + compose + CI.
- [ ] HomeLab: Ubuntu Server + WireGuard + Docker, automatizado con Ansible.
- [x] Terraform: VPC + EC2 + SG + IAM, desplegado en AWS.
- [x] Alertas Grafana → Telegram, verificadas con fallos reales.
- [x] Dispositivos ausentes en el último escaneo de su subred pasan a `down`.
- [x] Dashboard Grafana con métricas y tabla PostgreSQL de inventario.
- [x] ChatOps: `/status`, `/devices` y `/incident` con autorización y SSM.
- [ ] HTTPS real y credenciales IAM de mínimos privilegios.
- [ ] HomeLab: Ubuntu Server + WireGuard + Docker, automatizado con Ansible.
- [ ] Migración a Alembic en lugar de `create_all`.
