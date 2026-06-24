# oracle_proxy

Microservicio FastAPI que actúa como proxy HTTP para bases de datos Oracle. Recibe una query SQL, la ejecuta y devuelve un link de descarga a un CSV con los resultados. Los archivos se eliminan automáticamente después de 6 horas.

## Endpoints

| Método | Path | Descripción |
|--------|------|-------------|
| `POST` | `/query` | Ejecuta una query SQL y genera un CSV descargable |
| `GET` | `/download/{filename}` | Descarga el CSV generado |
| `GET` | `/files` | Lista los CSVs activos con tamaño y tiempo restante |

### POST /query

**Body JSON:**

```json
{
  "query": "SELECT * FROM mi_tabla",
  "limit": 1000
}
```

- `query` *(requerido)*: sentencia SQL a ejecutar.
- `limit` *(opcional)*: máximo de filas a exportar. Sin este parámetro se exportan todas.

**Respuesta:**

```json
{
  "download_url": "/download/3f7d9e2a1b4c5f8a9c0d1e2f3a4b5c6d.csv",
  "row_count": 1000
}
```

### GET /files

```json
[
  {
    "filename": "3f7d9e2a1b4c5f8a9c0d1e2f3a4b5c6d.csv",
    "download_url": "/download/3f7d9e2a1b4c5f8a9c0d1e2f3a4b5c6d.csv",
    "size_bytes": 48200,
    "created_at": "2026-06-24T10:00:00+00:00",
    "expires_in_seconds": 18432
  }
]
```

## Variables de entorno

Crear un archivo `.env` en la raíz (ver `.env.example`):

| Variable | Descripción |
|----------|-------------|
| `ORACLE_USER` | Usuario de Oracle |
| `ORACLE_PASSWORD` | Contraseña |
| `ORACLE_HOST` | Host o IP del servidor Oracle |
| `ORACLE_PORT` | Puerto (default: `1521`) |
| `ORACLE_SID` | SID o nombre del servicio |

## Setup con Docker

```bash
# Build
docker build -t oracle_proxy ./app

# Run
docker run -d \
  --env-file .env \
  -p 8000:8000 \
  oracle_proxy
```

La API queda disponible en `http://localhost:8000`.

## Ejemplo de uso

```bash
# Ejecutar una query con límite de 500 filas
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{"query": "SELECT * FROM empleados", "limit": 500}'

# Respuesta:
# {"download_url": "/download/abc123...csv", "row_count": 500}

# Descargar el CSV
curl -O http://localhost:8000/download/abc123...csv

# Ver archivos activos
curl http://localhost:8000/files
```

## Notas

- Los CSVs se almacenan en `/tmp/csv_exports` dentro del contenedor y se limpian automáticamente cada hora.
- El servicio no incluye autenticación. Se recomienda no exponerlo públicamente sin un proxy con auth (nginx, API Gateway, etc.).
