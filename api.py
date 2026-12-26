import json, os, shutil, subprocess, sys, uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import pymupdf, requests
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel
from run import decide

app = FastAPI()
jobs, worker = {}, ThreadPoolExecutor(max_workers=1)

class Claim(BaseModel):
    claim_id: str
    policy_number: str
    files: list[str]
    network: bool = True

def process(job, c):
    jobs[job] = {"status": "processing"}
    try:
        folder = Path("pages") / job
        folder.mkdir(parents=True)
        for n, url in enumerate(c.files):
            r = requests.get(url, timeout=60)
            r.raise_for_status()
            if r.content[:4] == b"%PDF":
                with pymupdf.open(stream=r.content, filetype="pdf") as doc:
                    for i, page in enumerate(doc):
                        page.get_pixmap(dpi=150).save(folder / f"f{n}_p{i}.png")
            else:
                ext = "png" if r.content[:4] == b"\x89PNG" else "jpg"
                (folder / f"f{n}.{ext}").write_bytes(r.content)
        for attempt in range(3):
            done = subprocess.run([sys.executable, "extract.py", job], capture_output=True)
            if done.returncode == 0:
                break
        d = json.loads(Path(f"extracted/{job}.json").read_text(encoding="utf-8"))
        result = {k: v for k, v in decide(d, c.claim_id, c.policy_number, c.network).items() if k != "reason"}
        jobs[job] = {"status": "ready", "result": result}
    except Exception as e:
        print("FAILED", c.claim_id, repr(e))
        jobs[job] = {"status": "failed"}

@app.post("/api/eval/claims")
def submit(c: Claim, request: Request):
    if os.getenv("ENABLE_EVAL_HOOK") != "1":
        raise HTTPException(404)
    job = "job_" + uuid.uuid4().hex
    jobs[job] = {"status": "queued"}
    worker.submit(process, job, c)
    return {"status_url": f"{request.base_url}api/eval/claims/{job}"}

@app.get("/api/eval/claims/{job}")
def status(job: str):
    if os.getenv("ENABLE_EVAL_HOOK") != "1" or job not in jobs:
        raise HTTPException(404)
    return jobs[job]