from fastapi import FastAPI, Response
from mangum import Mangum
import boto3
import pandas as pd
import io
from cachetools import TTLCache

app = FastAPI()
s3 = boto3.client("s3")
BUCKET_NAME = "myapp-data-bucket"
cache = TTLCache(maxsize=10, ttl=300)

# Get latest CSV in raw folder
def get_latest_file(prefix="raw/"):
    response = s3.list_objects_v2(Bucket=BUCKET_NAME, Prefix=prefix)
    if "Contents" not in response:
        return None
    latest = max(response["Contents"], key=lambda x: x["LastModified"])
    return latest["Key"]

def read_s3_file(key):
    if key in cache:
        return cache[key]
    try:
        data = s3.get_object(Bucket=BUCKET_NAME, Key=key)["Body"].read()
        cache[key] = data
        return data
    except:
        return None

# -------------------------
# API 1: Summary JSON
# -------------------------
@app.get("/summary")
def summary():
    file_key = get_latest_file()
    if not file_key:
        return {"error": "No file found"}
    df = pd.read_csv(io.BytesIO(read_s3_file(file_key)))
    return {
        "filename": file_key,
        "rows": len(df),
        "columns": list(df.columns),
        "preview": df.head().to_dict(orient="records")
    }

# -------------------------
# API 2: Download XLS
# -------------------------
@app.get("/download-xls")
def download_xls():
    file_key = get_latest_file()
    if not file_key:
        return {"error": "No file found"}
    df = pd.read_csv(io.BytesIO(read_s3_file(file_key)))
    output = io.BytesIO()
    df.to_excel(output, index=False, engine="openpyxl")
    output.seek(0)
    return Response(
        content=output.read(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={file_key}.xlsx"}
    )

# -------------------------
# API 3: Processed JSON
# -------------------------
@app.get("/process-json")
def process_json():
    file_key = get_latest_file()
    if not file_key:
        return {"error": "No file found"}
    df = pd.read_csv(io.BytesIO(read_s3_file(file_key)))
    numeric_cols = df.select_dtypes(include='number').columns
    summary = df[numeric_cols].sum().to_dict()
    return {"filename": file_key, "summary": summary}

# -------------------------
# API 4: Processed XLS
# -------------------------
@app.get("/process-xls")
def process_xls():
    file_key = get_latest_file()
    if not file_key:
        return {"error": "No file found"}
    df = pd.read_csv(io.BytesIO(read_s3_file(file_key)))
    numeric_cols = df.select_dtypes(include='number').columns
    summary_df = pd.DataFrame(df[numeric_cols].sum()).transpose()
    output = io.BytesIO()
    summary_df.to_excel(output, index=False, engine="openpyxl")
    output.seek(0)
    return Response(
        content=output.read(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={file_key}_processed.xlsx"}
    )

handler = Mangum(app)
