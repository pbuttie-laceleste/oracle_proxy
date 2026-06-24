import os
import re
import csv
import uuid
import time
import asyncio
import oracledb
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, FileResponse
from dotenv import load_dotenv

load_dotenv()

oracledb.init_oracle_client(lib_dir="/opt/oracle/instantclient_21_13")

CSV_DIR = "/tmp/csv_exports"
os.makedirs(CSV_DIR, exist_ok=True)

CSV_EXPIRATION = 6 * 60 * 60  # 6 horas

# Solo acepta nombres generados por esta app (UUID hex + .csv)
UUID_CSV_RE = re.compile(r'^[a-f0-9]{32}\.csv$')


def get_connection():
    return oracledb.connect(
        user=os.getenv("ORACLE_USER"),
        password=os.getenv("ORACLE_PASSWORD"),
        dsn=f"{os.getenv('ORACLE_HOST')}:{os.getenv('ORACLE_PORT')}/{os.getenv('ORACLE_SID')}"
    )


def cleanup_old_csvs():
    now = time.time()
    for filename in os.listdir(CSV_DIR):
        filepath = os.path.join(CSV_DIR, filename)
        if os.path.isfile(filepath):
            if now - os.path.getmtime(filepath) > CSV_EXPIRATION:
                try:
                    os.remove(filepath)
                except Exception as e:
                    print(f"No se pudo borrar {filepath}: {e}")


async def periodic_cleanup():
    while True:
        await asyncio.sleep(3600)
        cleanup_old_csvs()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    task = asyncio.create_task(periodic_cleanup())
    yield
    task.cancel()


app = FastAPI(lifespan=lifespan)


@app.post("/query")
async def run_query(request: Request):
    try:
        body = await request.json()
        sql = body.get("query")
        limit = body.get("limit")

        if not sql:
            return JSONResponse({"error": "Falta el parámetro 'query'"}, status_code=400)

        if limit is not None and (not isinstance(limit, int) or limit <= 0):
            return JSONResponse({"error": "'limit' debe ser un entero positivo"}, status_code=400)

        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(sql)

        columns = [col[0] for col in cursor.description]
        rows = cursor.fetchmany(limit) if limit else cursor.fetchall()

        filename = f"{uuid.uuid4().hex}.csv"
        filepath = os.path.join(CSV_DIR, filename)

        with open(filepath, mode="w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(columns)
            writer.writerows(rows)

        cursor.close()
        conn.close()

        return {"download_url": f"/download/{filename}", "row_count": len(rows)}

    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)


@app.get("/download/{filename}")
def download_csv(filename: str):
    if not UUID_CSV_RE.match(filename):
        return JSONResponse({"error": "Nombre de archivo inválido"}, status_code=400)
    filepath = os.path.join(CSV_DIR, filename)
    if not os.path.isfile(filepath):
        return JSONResponse({"error": "Archivo no encontrado"}, status_code=404)
    return FileResponse(filepath, media_type="text/csv", filename=filename)


@app.get("/files")
def list_files():
    now = time.time()
    files = []
    for filename in os.listdir(CSV_DIR):
        if not UUID_CSV_RE.match(filename):
            continue
        filepath = os.path.join(CSV_DIR, filename)
        if not os.path.isfile(filepath):
            continue
        mtime = os.path.getmtime(filepath)
        files.append({
            "filename": filename,
            "download_url": f"/download/{filename}",
            "size_bytes": os.path.getsize(filepath),
            "created_at": datetime.fromtimestamp(mtime, tz=timezone.utc).isoformat(),
            "expires_in_seconds": int(max(0, CSV_EXPIRATION - (now - mtime))),
        })
    return files
