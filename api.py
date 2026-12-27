import json, os, secrets, subprocess, sys, time, uuid
from concurrent.futures import ThreadPoolExecutor
from html import escape
from pathlib import Path
from urllib.parse import parse_qs, urlparse
import pymupdf, requests
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel
from run import decide

app = FastAPI()
jobs, records, worker = {}, {}, ThreadPoolExecutor(max_workers=1)

class Claim(BaseModel):
    claim_id: str
    policy_number: str
    files: list[str]
    network: bool = True

def audit(job, actor, action, **detail):
    with open("audit.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"time": time.strftime("%Y-%m-%d %H:%M:%S"), "job": job,
                            "actor": actor, "action": action, **detail}) + "\n")

def public(out):
    return {k: v for k, v in out.items() if k != "reason"}

def process(job, c):
    jobs[job] = {"status": "processing"}
    start = time.time()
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
        if done.returncode:
            raise RuntimeError(done.stderr.decode(errors="replace")[-300:])
        d = json.loads(Path(f"extracted/{job}.json").read_text(encoding="utf-8"))
        d = d[0] if isinstance(d, list) else d
        out = decide(d, c.claim_id, c.policy_number, c.network)
        records[job] = {"claim": c, "data": d, "out": out,
                        "seconds": time.time() - start, "officer": None}
        jobs[job] = {"status": "ready", "result": public(out)}
        audit(job, "system", "decided", result=out)
    except Exception as e:
        print("FAILED", c.claim_id, repr(e))
        jobs[job] = {"status": "failed"}
        audit(job, "system", "failed")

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

# ---------- officer workbench ----------
def officer(cred: HTTPBasicCredentials = Depends(HTTPBasic())):
    password = os.getenv("OFFICER_PASSWORD")
    if not password or not secrets.compare_digest(cred.password.encode(), password.encode()):
        raise HTTPException(401, headers={"WWW-Authenticate": "Basic"})
    return cred.username

@app.get("/officer", response_class=HTMLResponse)
def queue(user=Depends(officer)):
    rows = ""
    for job, state in jobs.items():
        r = records.get(job)
        if r:
            o = r["out"]
            final = r["officer"] or "pending"
            rows += (f"<tr><td><a href='/officer/{job}'>{escape(r['claim'].claim_id)}</a></td>"
                     f"<td>{o['claim_type']}</td><td>{o['decision']}</td><td>{o['payable_amount']}</td>"
                     f"<td>{escape(final)}</td></tr>")
        else:
            rows += f"<tr><td>{job[:12]}</td><td colspan=4>{state['status']}</td></tr>"
    times = [r["seconds"] for r in records.values()]
    done = [r for r in records.values() if r["officer"]]
    changed = sum(r["officer"].startswith("override") for r in done)
    avg = sum(times) / len(times) if times else 0
    return (f"<h2>Claim queue</h2><p>Processed: {len(times)} | Average turnaround: {avg:.0f}s | "
            f"Reviewed: {len(done)} | Overridden: {changed}</p><table border=1 cellpadding=6>"
            f"<tr><th>Claim</th><th>Type</th><th>Suggested</th><th>Payable</th><th>Officer</th></tr>{rows}</table>")

@app.get("/officer/page/{job}/{name}")
def page(job: str, name: str, user=Depends(officer)):
    folder = Path("pages") / job
    if job not in records or name not in os.listdir(folder):
        raise HTTPException(404)
    return FileResponse(folder / name)

@app.get("/officer/{job}", response_class=HTMLResponse)
def view(job: str, user=Depends(officer)):
    r = records.get(job)
    if not r:
        raise HTTPException(404)
    d, o = r["data"], r["out"]
    def link(name):
        return f"<a target=_blank href='/officer/page/{job}/{escape(str(name))}'>source</a>"
    def first(kind):
        return next((link(p["file"]) for p in d["pages"] if p["type"] == kind), "")
    fields = "".join(f"<li>{k}: <b>{escape(str(v))}</b> {first('bill' if k == 'total_billed' else 'discharge')}</li>"
                     for k, v in o["fields"].items())
    lines = "".join(f"<tr><td>{escape(str(i['desc']))}</td><td>{i['amount']}</td><td>{link(i['file'])}</td></tr>"
                    for i in d["lines"])
    return f"""<a href=/officer>Back</a><h2>{escape(r['claim'].claim_id)} ({o['claim_type']})</h2>
<p><b>{o['decision']}</b>, payable {o['payable_amount']}<br>{escape(o['reason'])}<br>
Fraud flags: {', '.join(o['fraud_flags']) or 'none'}<br>Officer: {escape(r['officer'] or 'pending')}</p>
<ul>{fields}</ul><table border=1 cellpadding=4>{lines}</table>
<h3>Officer action</h3><form method=post>
<select name=action><option>approve suggestion</option><option>override</option><option>set network and recalculate</option></select>
<select name=decision><option>approve</option><option>partial</option><option>reject</option><option>query</option></select>
Amount <input name=amount type=number value={o['payable_amount']}>
Network hospital <select name=network><option>yes</option><option>no</option></select><br>
Reason <input name=reason required size=60> <button>Save</button></form>"""

@app.post("/officer/{job}")
async def act(job: str, request: Request, user=Depends(officer)):
    origin = request.headers.get("origin")
    if origin and urlparse(origin).netloc != request.headers["host"]:
        raise HTTPException(403)
    r = records.get(job)
    f = {k: v[0] for k, v in parse_qs((await request.body()).decode()).items()}
    if not r or not f.get("reason", "").strip():
        raise HTTPException(400, "Reason required")
    if f["action"] == "set network and recalculate":
        c = r["claim"]
        r["out"] = await run_in_threadpool(decide, r["data"], c.claim_id, c.policy_number, f["network"] == "yes")
        r["officer"] = None
        jobs[job]["result"] = public(r["out"])
    elif f["action"] == "override":
        r["officer"] = f"override: {f['decision']} {f.get('amount', '0')} ({f['reason']})"
    else:
        r["officer"] = f"approved ({f['reason']})"
    audit(job, user, f["action"], form=f, result=r["out"])
    return RedirectResponse(f"/officer/{job}", status_code=303)
@app.get("/", response_class=HTMLResponse)
def home():
    return ("<h2>Starr claims copilot</h2><p><a href=/officer>Officer screen</a> (login in the README)</p>"
            "<p><a href=/docs>Test hook</a></p>")