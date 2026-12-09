# Network Inventory ChatOps Bot

Bot de Telegram para consultar el inventario y obtener logs del backend sin
abrir Grafana ni conectarse al servidor.

## Comandos

| Comando | Resultado |
| --- | --- |
| `/start`, `/help` | Ayuda y lista de comandos |
| `/status` | Estado de la API y totales de dispositivos up/down |
| `/devices` | IP, MAC, hostname, estado y puertos de cada dispositivo |
| `/incident` | Últimas 80 líneas de logs del backend en EC2 |

## Arquitectura

```text
Telegram <── long polling HTTPS ── Bot en el PC/HomeLab
                                      ├── HTTPS ──> API FastAPI en AWS
                                      └── AWS SSM ──> logs del backend en EC2
```

El bot utiliza **long polling**, no un webhook. Por eso no necesita abrir
puertos entrantes, exponer una URL pública ni modificar el router.

En esta primera versión el proceso se ejecuta en el PC del usuario: responde
mientras ese equipo está encendido y el bot está iniciado. Las alertas de
Grafana son independientes y siguen funcionando aunque el bot esté detenido.

## Configuración

El bot carga `../.env` automáticamente. Las variables se documentan en
`.env.example`; los secretos reales nunca deben subirse a Git.

| Variable | Obligatoria | Descripción |
| --- | --- | --- |
| `TELEGRAM_BOT_TOKEN` | Sí | Token entregado por BotFather |
| `TELEGRAM_CHAT_ID` | Sí* | Chat autorizado |
| `TELEGRAM_ALLOWED_CHAT_IDS` | Sí* | Lista separada por comas; sustituye a `TELEGRAM_CHAT_ID` |
| `API_URL` | No | URL de la API; por defecto `http://localhost:8000` |
| `AWS_INSTANCE_ID` | Para `/incident` | Instancia EC2 que ejecuta el backend |
| `AWS_REGION` | No | Región AWS; por defecto `eu-north-1` |
| `AWS_CLI` | No | Ruta de AWS CLI; por defecto `aws` |

`*` Configura una de las dos variables de chats autorizados.

AWS CLI utiliza las credenciales del perfil local (`aws configure`). No se
copian access keys al código ni al archivo del bot.

## Ejecución manual en Windows

Desde `chatops/`:

```powershell
python -m pip install -r requirements.txt
python bot.py
```

En Windows también se puede ejecutar `run_chatops.bat`, que carga el `.env`,
configura las rutas del proyecto y guarda la salida en `chatops.log` (ignorado
por Git).

## Seguridad

- Solo responde a los IDs de chat incluidos en la lista de autorización; los
  demás mensajes se ignoran.
- `/incident` ejecuta un comando **fijo y de solo lectura** mediante SSM:
  `docker logs --tail 80 network-inventory-backend-1`.
- No acepta comandos shell, nombres de contenedor ni argumentos del usuario.
- No utiliza `shell=True`, Docker socket ni acceso root directo desde Telegram.
- No incluye el token de Telegram ni las credenciales AWS en el repositorio.
- Las respuestas largas se dividen para respetar el límite de Telegram.

## Alcance de esta iteración

Quedan para una iteración posterior: `/deploy`, reinicio de contenedores,
ejecución de pipelines y la generación automática de un incidente desde una
alerta de Grafana. Antes de añadir acciones de escritura conviene sustituir las
credenciales AWS actuales por una identidad IAM de mínimos privilegios.
