# Minecraft RCON Web Console

A tiny Flask-based web console for Minecraft servers with RCON enabled.

Features:

- Send Minecraft/RCON commands from a browser
- Clears the input after submit
- Reads `latest.log` from a read-only mounted Minecraft data directory
- Auto-refreshing log viewer
- Renders Minecraft formatting/color codes, including hex colors like `§x§3§4§9§f§d§a`
- Filters routine RCON connect/disconnect noise from displayed logs
- No authentication built in; put it behind a reverse proxy with auth, such as Caddy `basic_auth`

## Environment variables

| Variable | Default | Description |
| --- | --- | --- |
| `RCON_HOST` | `purpur` | Minecraft server hostname/container name |
| `RCON_PORT` | `25575` | RCON port |
| `RCON_PASSWORD` | required | RCON password |
| `LOG_FILE` | `/mc-data/logs/latest.log` | Path to mounted Minecraft log file |

## Docker Compose example

```yaml
services:
  rcon-web:
    build: .
    restart: unless-stopped
    environment:
      RCON_HOST: purpur
      RCON_PORT: "25575"
      RCON_PASSWORD: "change-me"
      LOG_FILE: /mc-data/logs/latest.log
    volumes:
      - /path/to/minecraft/data:/mc-data:ro
    networks:
      - caddynet

networks:
  caddynet:
    external: true
```

Do not publish the container port directly to the internet. Put it behind a reverse proxy with HTTPS and authentication.

## Caddy example

```caddy
mcadmin.example.com {
    basic_auth {
        admin <hashed-password>
    }
    reverse_proxy rcon-web:8080
}
```

Generate the Caddy password hash with:

```bash
caddy hash-password --plaintext 'your-password'
```
