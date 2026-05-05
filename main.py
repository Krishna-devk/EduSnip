from fastapi import FastAPI, UploadFile, File
import shutil
from pipeline import run_pipeline

app = FastAPI()

@app.post("/process")
async def process_video(file: UploadFile = File(...)):
    video_path = f"temp_{file.filename}"

    with open(video_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    job_id = run_pipeline(video_path)

    return {
        "message": "Processing complete",
        "job_id": job_id
    }