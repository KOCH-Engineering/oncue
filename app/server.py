"""OnCue – OMR-server.

Tager fotos/PDF'er af nodestemmer imod, kører dem gennem homr (OMR) og sender
MusicXML tilbage. Serveren gemmer ingen noder: hvert job slettes, når resultatet
er hentet (eller efter JOB_TTL sekunder). Biblioteket ligger på brugerens enhed.

KOCH Engineering, Henrik J. Koch, Denmark
"""
import os, re, io, json, uuid, time, shutil, threading, queue, subprocess, tempfile
import xml.etree.ElementTree as ET
from fastapi import FastAPI, UploadFile, File, Form, Header, HTTPException, Body, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

ACCESS_CODE = os.environ.get("ACCESS_CODE", "").strip()
ADMIN_CODE = os.environ.get("ADMIN_CODE", "").strip()
SHARE_TTL = int(os.environ.get("SHARE_TTL", str(7 * 24 * 3600)))
SHARE_DIR = os.environ.get("SHARE_DIR", "/data/shares")
LIB_DIR = os.environ.get("LIB_DIR", "/data/library")
JOB_TTL = int(os.environ.get("JOB_TTL", "3600"))
MAX_PAGES = int(os.environ.get("MAX_PAGES", "12"))
MAX_SIDE = int(os.environ.get("MAX_SIDE", "3600"))      # downscale very large photos
HOMR_TIMEOUT = int(os.environ.get("HOMR_TIMEOUT", "1500"))  # seconds per page
STATIC = os.path.join(os.path.dirname(__file__), "static")

app = FastAPI(title="OnCue")
jobs: dict[str, dict] = {}
work: "queue.Queue[str]" = queue.Queue()
lock = threading.Lock()


def check_code(code: str | None):
    c = (code or "").strip()
    if not ACCESS_CODE or c == ACCESS_CODE:
        return
    if c.lower().startswith("user:"):  # a member with a profile doesn't need the orchestra code as well
        try:
            if os.path.exists(os.path.join(USERS_DIR, _ucode(c[5:]), "user.json")):
                return
        except Exception:  # noqa: BLE001
            pass
    raise HTTPException(401, "Forkert eller manglende orkesterkode")


# ---------------------------------------------------------------- pages
def to_pages(name: str, data: bytes, outdir: str, start: int, only: list[int] | None = None) -> list[str]:
    """Turn an upload (image or PDF) into PNG page files. `only`: 1-based PDF page numbers to use, in that order."""
    from PIL import Image, ImageOps
    pages = []
    if name.lower().endswith(".pdf") or data[:4] == b"%PDF":
        import pypdfium2 as pdfium
        pdf = pdfium.PdfDocument(data)
        for i in ([k - 1 for k in only if 0 < k <= len(pdf)] if only else range(len(pdf))):
            img = pdf[i].render(scale=250 / 72).to_pil()
            p = os.path.join(outdir, f"page{start + len(pages):03d}.png")
            img.convert("RGB").save(p)
            pages.append(p)
    else:
        img = Image.open(io.BytesIO(data))
        img = ImageOps.exif_transpose(img).convert("RGB")
        if max(img.size) > MAX_SIDE:
            img.thumbnail((MAX_SIDE, MAX_SIDE))
        p = os.path.join(outdir, f"page{start:03d}.png")
        img.save(p)
        pages.append(p)
    return pages


# ---------------------------------------------------------------- MusicXML helpers
def merge_pages(files: list[str]) -> ET.ElementTree:
    """Append the measures of page 2..n to page 1."""
    tree = ET.parse(files[0])
    part = tree.getroot().find("part")
    for f in files[1:]:
        p2 = ET.parse(f).getroot().find("part")
        for i, m in enumerate(p2.findall("measure")):
            if i == 0:
                # a new page starts a new system; drop attributes that only repeat clef/key/time
                pr = m.find("print")
                if pr is None:
                    pr = ET.Element("print"); m.insert(0, pr)
                pr.set("new-system", "yes"); pr.set("new-page", "yes")
            part.append(m)
    return tree


def measure_len(m: ET.Element, div: int) -> float:
    cur = mx = 0.0
    for n in m:
        if n.tag == "backup":
            cur -= int(n.findtext("duration") or 0) / div
        elif n.tag == "forward":
            cur += int(n.findtext("duration") or 0) / div; mx = max(mx, cur)
        elif n.tag == "note" and n.find("chord") is None and n.find("grace") is None:
            cur += int(n.findtext("duration") or 0) / div; mx = max(mx, cur)
    return mx


def set_credits(tree: ET.ElementTree, composer: str | None, arranger: str | None):
    """Composer and arranger read from the page go in as creators (shown under the title)."""
    root = tree.getroot()
    if not (composer or arranger):
        return
    ident = root.find("identification")
    if ident is None:
        ident = ET.Element("identification")
        w = root.find("work"); root.insert(list(root).index(w) + 1 if w is not None else 0, ident)
    for typ, val in (("composer", composer), ("arranger", arranger)):
        if val and ident.find(f"creator[@type='{typ}']") is None:
            c = ET.Element("creator"); c.set("type", typ); c.text = val if typ == "composer" else "Arr. " + val
            ident.insert(0, c)


def autofix(tree: ET.ElementTree, title: str, part_name: str, tempo: int | None) -> dict:
    """Small automatic repairs. Returns notes about what was changed."""
    root = tree.getroot(); part = root.find("part"); notes = []
    ms = part.findall("measure")
    div = int(root.findtext(".//divisions") or 1)
    beats = int(root.findtext(".//time/beats") or 4); bt = int(root.findtext(".//time/beat-type") or 4)
    # pickup: first bar shorter than the time signature and not a whole-bar rest
    if ms:
        first = ms[0]
        ln = measure_len(first, div)
        full = beats * 4 / bt
        if 0 < ln < full - 1e-6 and first.find(".//rest[@measure='yes']") is None:
            first.set("implicit", "yes"); notes.append("Første takt er sat som optakt")
    # numbering: pickup = 0
    base = 0 if ms and ms[0].get("implicit") == "yes" else 1
    for i, m in enumerate(ms):
        m.set("number", str(base + i))
    # titles
    if title:
        w = root.find("work")
        if w is None:
            w = ET.Element("work"); root.insert(0, w)
        wt = w.find("work-title")
        if wt is None:
            wt = ET.SubElement(w, "work-title")
        wt.text = title
    if part_name:
        pn = root.find("part-list/score-part/part-name")
        if pn is not None:
            pn.text = part_name
    if tempo and ms:
        d = ET.Element("direction"); d.set("placement", "above")
        ET.SubElement(d, "direction-type")
        s = ET.SubElement(d, "sound"); s.set("tempo", str(tempo))
        ms[0].insert(0, d)
    # bars whose length doesn't match the time signature (likely misread)
    bad = []
    for m in ms:
        t = m.find(".//time")
        if t is not None:
            beats = int(t.findtext("beats")); bt = int(t.findtext("beat-type"))
        if m.get("implicit") == "yes" or m.find(".//rest[@measure='yes']") is not None:
            continue
        ln = measure_len(m, div)
        if abs(ln - beats * 4 / bt) > 1e-3:
            bad.append(m.get("number"))
    if bad:
        notes.append("Takter med forkert længde: " + ", ".join(bad[:20]))
    return {"notes": notes, "suspect": bad}


# ---------------------------------------------------------------- worker
# Jobs are kept on disk (/data/jobs/<id>) until the result is fetched, so a restart – e.g. an automatic
# update from Portainer – doesn't lose them: the new container picks up unfinished jobs and runs them again.
JOBS_DIR = os.environ.get("JOBS_DIR", os.path.join(os.environ.get("DATA_DIR", "/data"), "jobs"))


_stopping = threading.Event()   # set on shutdown: an interrupted job is left on disk to be resumed


# ---- tell the owner when a new version is running: POST to NOTIFY_URL (a Home Assistant webhook, ntfy topic, …)
NOTIFY_URL = os.environ.get("NOTIFY_URL", "").strip()


def _notify_version():
    import urllib.request
    sha = os.environ.get("ONCUE_SHA", "dev")
    if not NOTIFY_URL or sha == "dev":
        return
    mark = os.path.join(os.environ.get("DATA_DIR", "/data"), "notified_version.txt")
    try:
        if open(mark, encoding="utf-8").read().strip() == sha:
            return  # only once per version, not on every restart
    except OSError:
        pass
    time.sleep(5)
    build = os.environ.get("ONCUE_BUILD", "0"); when = os.environ.get("ONCUE_BUILD_DATE", "")
    waiting = sum(1 for j in jobs.values() if j.get("state") in ("queued", "running"))
    msg = f"Build {build} · sha-{sha[:7]} kører nu" + (f" (bygget {when})" if when else "") + \
          (f". {waiting} scanning(er) fortsætter." if waiting else ".")
    try:
        if "ntfy" in NOTIFY_URL:
            req = urllib.request.Request(NOTIFY_URL, data=msg.encode("utf-8"), headers={"Title": "OnCue opdateret", "Tags": "musical_note"})
        else:
            body = json.dumps({"title": "OnCue opdateret", "message": msg, "build": build, "sha": sha[:7]}).encode("utf-8")
            req = urllib.request.Request(NOTIFY_URL, data=body, headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=15).read()
        with open(mark, "w", encoding="utf-8") as f:
            f.write(sha)
        print("version notice sent:", msg, flush=True)
    except Exception as e:  # noqa: BLE001
        print("version notice failed:", e, flush=True)


@app.on_event("startup")
def _on_startup():
    threading.Thread(target=_notify_version, daemon=True).start()


@app.on_event("shutdown")
def _on_shutdown():
    _stopping.set()


def _jdir(jid: str) -> str:
    return os.path.join(JOBS_DIR, re.sub(r"[^a-f0-9]", "", jid)[:40])


def _job_save_inputs(jid: str, job: dict):
    d = _jdir(jid); os.makedirs(d, exist_ok=True)
    names = []
    for i, (name, data) in enumerate(job["uploads"]):
        fn = f"in{i:02d}" + (".pdf" if data[:4] == b"%PDF" else ".img"); names.append([name, fn])
        with open(os.path.join(d, fn), "wb") as f:
            f.write(data)
    with open(os.path.join(d, "job.json"), "w", encoding="utf-8") as f:
        json.dump({k: job.get(k) for k in ("t", "title", "part", "tempo", "sel")} | {"names": names}, f)


def _job_save_result(jid: str, job: dict):
    d = _jdir(jid)
    if not os.path.isdir(d):
        return
    with open(os.path.join(d, "result.json"), "w", encoding="utf-8") as f:
        json.dump({k: job.get(k) for k in ("t", "state", "msg", "xml", "info", "pages")}, f)
    for fn in os.listdir(d):
        if fn.startswith("in"):
            os.remove(os.path.join(d, fn))


def _jobs_recover():
    os.makedirs(JOBS_DIR, exist_ok=True)
    for jid in sorted(os.listdir(JOBS_DIR), key=lambda x: os.path.getmtime(os.path.join(JOBS_DIR, x))):
        d = _jdir(jid)
        try:
            if os.path.exists(os.path.join(d, "result.json")):
                with open(os.path.join(d, "result.json"), encoding="utf-8") as f:
                    jobs[jid] = json.load(f)
            elif os.path.exists(os.path.join(d, "job.json")):
                with open(os.path.join(d, "job.json"), encoding="utf-8") as f:
                    meta = json.load(f)
                ups = []
                for name, fn in meta.pop("names"):
                    with open(os.path.join(d, fn), "rb") as f:
                        ups.append((name, f.read()))
                jobs[jid] = meta | {"state": "queued", "msg": "Serveren blev genstartet – genkendelsen er startet forfra…",
                                    "dir": tempfile.mkdtemp(prefix="omr_"), "uploads": ups}
                work.put(jid)
            else:
                shutil.rmtree(d, ignore_errors=True)
        except Exception as e:  # noqa: BLE001
            print("could not recover job", jid, e, flush=True)
            shutil.rmtree(d, ignore_errors=True)


# ---- the header of the first page: title, composer, arranger and part name are printed text,
# which the OMR (homr) does not read – Tesseract OCR reads them from the top of the page.
_PART_WORDS = re.compile(r"(?i)\b(trompet|trumpet|kornet|cornet|fl(ø|o)jte|flute|klarinet|clarinet|sax|saxofon|horn|althorn|basun|trombone|tuba|euphonium|baryton|bariton|slagt(ø|o)j|drums?|percussion|piano|bas|bass|stemme|part|solo|[1-4]\.? ?(st|nd|rd|th)?)\b")
_ARR = re.compile(r"(?i)\b(arr\.?|arrangeret|arranged|bearb\.?)\b")

def read_header(img_path: str) -> dict:
    """OCR the top of the first page. Returns any of title, composer, arranger, part. Never raises."""
    if not shutil.which("tesseract"):
        return {}
    try:
        from PIL import Image
        im = Image.open(img_path).convert("L")
        w, h = im.size
        top = im.crop((0, 0, w, int(h * 0.22)))
        if w > 2400:
            top = top.resize((2400, int(top.height * 2400 / w)))
        tmp = img_path + ".head.png"; top.save(tmp)
        r = subprocess.run(["tesseract", tmp, "-", "-l", "dan+eng", "--psm", "3", "tsv"], capture_output=True, text=True, timeout=60)
        os.remove(tmp)
        lines = {}
        for row in r.stdout.splitlines()[1:]:
            c = row.split("\t")
            if len(c) < 12 or not c[11].strip() or float(c[10] or -1) < 55:
                continue
            k = (c[2], c[3], c[4])
            lines.setdefault(k, []).append((int(c[6]), int(c[7]), int(c[8]), int(c[9]), c[11].strip()))
        W = top.width; out = {}; cand = []
        segs = []  # a line may hold text far apart (part name left, arranger right): split at wide gaps
        for ws in lines.values():
            ws.sort(); cur = [ws[0]]
            for x in ws[1:]:
                p = cur[-1]
                if x[0] - (p[0] + p[2]) > 2.5 * max(p[3], x[3]):
                    segs.append(cur); cur = [x]
                else:
                    cur.append(x)
            segs.append(cur)
        for ws in segs:
            text = " ".join(x[4] for x in ws).strip(" .,-–:;|")
            letters = sum(ch.isalpha() for ch in text)
            if letters < 3:
                continue
            hgt = sorted(x[3] for x in ws)[len(ws) // 2]
            left = min(x[0] for x in ws); right = max(x[0] + x[2] for x in ws)
            cand.append({"t": text, "h": hgt, "l": left / W, "r": right / W})
        for c in cand:
            if _ARR.search(c["t"]) and "arranger" not in out:
                out["arranger"] = _ARR.sub("", c["t"]).strip(" .:,-–")
        rest = [c for c in cand if not _ARR.search(c["t"])]
        parts = [c for c in rest if _PART_WORDS.search(c["t"]) and len(c["t"]) <= 30]
        if parts:
            out["part"] = parts[0]["t"]
        ttl = [c for c in rest if c not in parts]
        if ttl:
            best = max(ttl, key=lambda c: c["h"])
            if best["h"] >= 1.15 * sorted(c["h"] for c in cand)[len(cand) // 2] or len(ttl) == 1:
                out["title"] = best["t"]
            comp = [c for c in ttl if c is not best and c["l"] > 0.5]
            if comp:
                out["composer"] = comp[0]["t"]
        return {k: v for k, v in out.items() if v}
    except Exception as e:  # noqa: BLE001
        print("header OCR failed:", e, flush=True)
        return {}


def page_scan(img: str, xml: str, page_no: int) -> dict:
    """Keep a view of the scanned page so the app can show the original line next to a bar.
    Uses homr's teaser (the page as homr saw it, staves outlined) and its staff positions, which share
    one coordinate frame. Each measure in the page's MusicXML is tagged oncue-src="page,line"."""
    import base64
    from PIL import Image
    out = {"img": "", "staffs": []}
    try:
        base = os.path.splitext(img)[0]
        src = base + "_teaser.png" if os.path.exists(base + "_teaser.png") else img
        im = Image.open(src).convert("RGB")
        if im.width > 1400:
            im = im.resize((1400, round(im.height * 1400 / im.width)))
        buf = io.BytesIO(); im.save(buf, "JPEG", quality=68)
        out["img"] = "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
        if os.path.exists(base + ".txt"):
            for ln in open(base + ".txt", encoding="utf-8"):
                c = ln.split()
                if len(c) >= 5:
                    out["staffs"].append([round(float(v), 4) for v in c[1:5]])   # centre x, centre y, width, height (0..1)
            out["staffs"].sort(key=lambda a: a[1])
        t = ET.parse(xml); line = 0
        for i, m in enumerate(t.getroot().find("part").findall("measure")):
            pr = m.find("print")
            if i > 0 and pr is not None and pr.get("new-system") == "yes":
                line += 1
            m.set("oncue-src", f"{page_no},{line}")
        t.write(xml, encoding="UTF-8", xml_declaration=True)
    except Exception as e:  # noqa: BLE001
        print("page view failed:", e, flush=True)
    return out


def _run_homr(img: str, cwd: str, job: dict, i: int, n: int) -> tuple[int, str]:
    """Run homr on one page and turn its log into progress: 'Found 9 staffs' and
    'Running TrOmr inference on staff image 3' → side i af n · nodelinje 3 af 9 (and a percentage)."""
    pr = subprocess.Popen(["homr", "--write-staff-positions", img], cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    killer = threading.Timer(HOMR_TIMEOUT, pr.kill); killer.start()
    tail, staffs, done = [], 0, 0
    try:
        for line in pr.stdout:
            tail.append(line); tail[:] = tail[-40:]
            m = re.search(r"Found (\d+) staffs", line)
            if m:
                staffs = int(m.group(1))
            m = re.search(r"inference on staff image (\d+)", line)
            if m and staffs:
                done = min(staffs, int(m.group(1)) + 1)
            if staffs:
                frac = 0.2 + 0.8 * (done / staffs)   # finding the staves is roughly the first fifth of a page
                job.update(msg=f"Side {i + 1} af {n} · nodelinje {max(done, 1)} af {staffs}",
                           pct=min(99, round(100 * (i + frac) / n)), staff=done, staffs=staffs)
        pr.wait()
    finally:
        killer.cancel()
    return pr.returncode, "".join(tail)


def run_job(jid: str):
    job = jobs[jid]
    d = job["dir"]
    try:
        pages = []
        sel = job.get("sel") or []
        for i, (name, data) in enumerate(job.pop("uploads")):
            only = [int(x) for x in (sel[i] if i < len(sel) else "").split(",") if x.strip().isdigit()]
            pages += to_pages(name, data, d, len(pages), only or None)
            if len(pages) > MAX_PAGES:
                raise RuntimeError(f"For mange sider (højst {MAX_PAGES})")
        job["pages"] = len(pages)
        head = read_header(pages[0]) if pages else {}
        xmls = []
        n = len(pages); scans = []
        for i, p in enumerate(pages):
            job.update(state="running", page=i + 1, msg=f"Side {i + 1} af {n} · finder nodelinjerne…",
                       pct=round(100 * i / n))
            rc, out = _run_homr(p, d, job, i, n)
            x = os.path.splitext(p)[0] + ".musicxml"
            if rc < 0 or _stopping.is_set():
                raise InterruptedError("stopped")
            if rc != 0 or not os.path.exists(x):
                raise RuntimeError(f"OMR fejlede på side {i + 1}: " + out[-400:])
            scans.append(page_scan(p, x, i))
            xmls.append(x)
        job.update(msg="Sætter siderne sammen…", pct=99)
        tree = merge_pages(xmls)
        info = autofix(tree, job["title"] or head.get("title", ""), job["part"], job["tempo"])
        set_credits(tree, head.get("composer"), head.get("arranger"))
        info["head"] = head
        info["scan"] = scans
        buf = io.BytesIO(); tree.write(buf, encoding="UTF-8", xml_declaration=True)
        job.update(state="done", msg="Færdig", xml=buf.getvalue().decode("utf-8"), info=info)
    except InterruptedError:
        job.update(state="queued", msg="Serveren genstarter – genkendelsen fortsætter om lidt…")
        shutil.rmtree(d, ignore_errors=True)
        return  # inputs stay in /data/jobs and the next container resumes the job
    except Exception as e:  # noqa: BLE001
        if _stopping.is_set():
            shutil.rmtree(d, ignore_errors=True)
            return
        job.update(state="error", msg=str(e))
    finally:
        shutil.rmtree(d, ignore_errors=True)
    try:
        _job_save_result(jid, job)
    except OSError as e:
        print("could not save job result", jid, e, flush=True)


def worker():
    while True:
        jid = work.get()
        if jid in jobs:
            run_job(jid)


def janitor():
    while True:
        time.sleep(300)
        now = time.time()
        with lock:
            for k in [k for k, j in jobs.items() if now - j["t"] > JOB_TTL and j.get("state") in ("done", "error")]:
                shutil.rmtree(jobs[k].get("dir", ""), ignore_errors=True)
                shutil.rmtree(_jdir(k), ignore_errors=True)
                jobs.pop(k, None)


_jobs_recover()
threading.Thread(target=worker, daemon=True).start()
threading.Thread(target=janitor, daemon=True).start()


# ---------------------------------------------------------------- API
_latest = {"t": 0, "sha": "", "ok": 0, "pending": "", "pending_msg": "", "etag": "", "commits": None, "good": 0}
_deploy = {}   # code sha (7) -> the "Deploy image" commit Portainer shows
def latest_built(fresh=False):
    """Newest image GitHub has built, plus the newest code commit on main (which may not be built yet).
    One call to GitHub's commit list: the bot's "Deploy image sha-…" commits say what is built; the newest other
    commit is the newest change. Falls back to docker-compose.yml on raw.githubusercontent.com (CDN-cached ~5 min).
    Cached 90 s; failures retried after 20 s."""
    import urllib.request
    age = time.time() - _latest["t"]
    if age > (30 if _latest["ok"] else 15) or (fresh and age > 5):   # fresh: page (re)load asks GitHub right away
        _latest["t"] = time.time()
        got = False
        if not os.environ.get("ONCUE_COMPOSE_URL"):
            try:
                # conditional request: an unchanged answer (304) does not count against GitHub's 60 calls/hour
                # without login, which every app on the same internet connection shares
                import urllib.error
                hdr = {"Accept": "application/vnd.github+json", "User-Agent": "OnCue"}
                if _latest["etag"] and _latest["commits"] is not None:
                    hdr["If-None-Match"] = _latest["etag"]
                if os.environ.get("GITHUB_TOKEN"):
                    hdr["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
                req = urllib.request.Request("https://api.github.com/repos/KOCH-Engineering/oncue/commits?sha=main&per_page=20", headers=hdr)
                try:
                    r = urllib.request.urlopen(req, timeout=6)
                    commits = json.loads(r.read())
                    _latest["etag"], _latest["commits"] = r.headers.get("ETag", ""), commits
                except urllib.error.HTTPError as he:
                    if he.code != 304:
                        raise
                    commits = _latest["commits"]
                _latest["good"] = time.time()
                built = None
                for c in commits:
                    m = re.search(r"Deploy image sha-([0-9a-f]{7,40})", c.get("commit", {}).get("message", ""))
                    if m:
                        _deploy[m.group(1)[:7]] = c["sha"][:7]
                        built = built or m.group(1)
                code = next((c for c in commits if not c.get("commit", {}).get("message", "").startswith("Deploy image")), None)
                _latest["pending"] = code["sha"] if code else ""
                _latest["pending_msg"] = code["commit"]["message"].split("\n")[0][:90] if code else ""
                if built:
                    _latest.update(sha=built, ok=1)
                    got = True
            except Exception as e:
                print("update check (commits) failed:", e, flush=True)
        if not got:
            for u in [os.environ.get("ONCUE_COMPOSE_URL") or "https://raw.githubusercontent.com/KOCH-Engineering/oncue/main/docker-compose.yml"]:
                try:
                    req = urllib.request.Request(u, headers={"Accept": "application/vnd.github.raw", "User-Agent": "OnCue"})
                    m = re.search(r"image:\s*\S+:sha-([0-9a-f]{7,40})", urllib.request.urlopen(req, timeout=6).read().decode())
                    if m:
                        _latest.update(sha=m.group(1), ok=1)
                        got = True
                except Exception as e:
                    print("update check failed:", u, e, flush=True)
            if not got:
                _latest["ok"] = 0
    return _latest["sha"]


# ---------------------------------------------------------------- the machine OnCue runs on (Raspberry Pi 5)
_started = time.time()


def _read(path):
    try:
        with open(path) as fh:
            return fh.read().strip().strip("\x00")
    except OSError:
        return None


def system_status():
    """Health of the host as seen from the container: model, CPU temperature, fan, load, memory, disk, uptime,
    and the Pi's under-voltage alarm. /proc and /sys show the host's values, so no extra rights are needed."""
    import glob
    model = _read("/sys/firmware/devicetree/base/model") or _read("/proc/device-tree/model") or ""
    if not model:   # inside a container the device tree is often hidden; the Pi kernel also names the board here
        m = re.search(r"^Model\s*:\s*(.+)$", _read("/proc/cpuinfo") or "", re.M)
        model = m.group(1).strip() if m else ""
    out = {"model": model}
    temps = []
    for z in glob.glob("/sys/class/thermal/thermal_zone*"):
        t, kind = _read(z + "/temp"), (_read(z + "/type") or "")
        if t and t.lstrip("-").isdigit():
            temps.append((0 if "cpu" in kind.lower() else 1, int(t) / 1000))
    out["temp_c"] = round(sorted(temps)[0][1], 1) if temps else None
    for h in glob.glob("/sys/class/hwmon/hwmon*"):
        name = _read(h + "/name") or ""
        if _read(h + "/fan1_input") and out.get("fan_rpm") is None:
            try:
                out["fan_rpm"] = int(_read(h + "/fan1_input"))
            except ValueError:
                pass
        if name == "rpi_volt":
            out["undervoltage"] = _read(h + "/in0_lcrit_alarm") == "1"
    try:
        l1, l5, l15 = os.getloadavg()
        n = os.cpu_count() or 1
        out.update(load=[round(l1, 2), round(l5, 2), round(l15, 2)], cpus=n, cpu_pct=min(100, round(l1 / n * 100)))
    except OSError:
        pass
    mem = {}
    for line in (_read("/proc/meminfo") or "").splitlines():
        k, _, v = line.partition(":")
        if v.strip().split()[:1] and v.strip().split()[0].isdigit():
            mem[k] = int(v.split()[0]) * 1024
    if mem.get("MemTotal"):
        out["mem_total"], out["mem_used"] = mem["MemTotal"], mem["MemTotal"] - mem.get("MemAvailable", mem.get("MemFree", 0))
    try:
        du = shutil.disk_usage(os.environ.get("DATA_DIR", "/data"))
        out["disk_total"], out["disk_used"] = du.total, du.used
    except OSError:
        pass
    up = _read("/proc/uptime")
    out["uptime_s"] = int(float(up.split()[0])) if up else None
    out["app_uptime_s"] = int(time.time() - _started)
    warn = []
    if out["temp_c"] is not None and out["temp_c"] >= 80:
        warn.append("CPU'en er meget varm – den skruer ned for farten")
    elif out["temp_c"] is not None and out["temp_c"] >= 70:
        warn.append("CPU'en er varm")
    if out.get("undervoltage"):
        warn.append("For lav spænding – tjek strømforsyningen / PoE")
    if out.get("disk_total") and out["disk_used"] / out["disk_total"] > 0.9:
        warn.append("Disken er næsten fuld")
    if out.get("mem_total") and out["mem_used"] / out["mem_total"] > 0.9:
        warn.append("Hukommelsen er næsten brugt op")
    out["warnings"] = warn
    return out


@app.get("/api/next-code")
def next_code():
    with tx() as c:
        return {"code": spool_code(next_spool_id(c))}


@app.get("/api/system")
def system_api():
    return system_status()


# ---------------------------------------------------------------- install a new version at once via Portainer
# Portainer polls GitHub every 5 minutes. With PORTAINER_URL and PORTAINER_TOKEN in the stack's environment
# (Portainer → My account → Access tokens) OnCue asks Portainer to pull and redeploy its stack as soon as a new
# image is ready – also on F5. Polling stays on as the fallback. The token never leaves the server.
_pt = {"sha": "", "t": 0, "msg": "", "ok": None}


def _pt_conf():
    return {"url": os.environ.get("PORTAINER_URL", "").rstrip("/"), "token": os.environ.get("PORTAINER_TOKEN", ""),
            "stack": os.environ.get("PORTAINER_STACK", "oncue")}


def _pt_call(conf, method, path, body=None):
    import ssl, urllib.request, urllib.error
    ctx = ssl.create_default_context()
    if re.match(r"^https://(10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.|localhost|127\.|[^/]*\.local\b)", conf["url"]):
        ctx.check_hostname, ctx.verify_mode = False, ssl.CERT_NONE      # Portainer's own self-signed certificate on the LAN
    req = urllib.request.Request(conf["url"] + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"X-API-Key": conf["token"], "Content-Type": "application/json", "User-Agent": "OnCue"})
    try:
        with urllib.request.urlopen(req, timeout=20, context=ctx) as r:
            raw = r.read()
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Portainer svarede {e.code}: {e.read().decode('utf-8', 'replace')[:200] or e.reason}")
    except Exception as e:
        raise RuntimeError(f"kunne ikke nå Portainer på {conf['url']}: {e}")
    return json.loads(raw or b"null")


def pt_install(sha=""):
    """Pull and redeploy the stack now. The stack's own environment goes back unchanged (Portainer replaces it)."""
    conf = _pt_conf()
    if not (conf["url"] and conf["token"]):
        raise RuntimeError("PORTAINER_URL og PORTAINER_TOKEN er ikke sat på stakken")
    stacks = _pt_call(conf, "GET", "/api/stacks") or []
    st = next((x for x in stacks if str(x.get("Name", "")).lower() == conf["stack"].lower()), None)
    if not st:
        raise RuntimeError(f"ingen stak ved navn '{conf['stack']}' (der er: {', '.join(x.get('Name', '') for x in stacks)})")
    ref = (st.get("GitConfig") or {}).get("ReferenceName") or "refs/heads/main"
    print(f"update: asking Portainer to install {sha[:7]} now (stack {st.get('Name')})", flush=True)
    _pt_call(conf, "PUT", f"/api/stacks/{st['Id']}/git/redeploy?endpointId={st.get('EndpointId')}",
             {"env": st.get("Env") or [], "prune": False, "pullImage": True, "repositoryReferenceName": ref,
              "repositoryAuthentication": False, "stackName": st.get("Name")})
    _pt.update(ok=True)
    return {"ok": True}


def _pt_auto(sha):
    """At most once per new version (again after 3 minutes if it did not take)."""
    conf = _pt_conf()
    if not (conf["url"] and conf["token"]) or (_pt["sha"] == sha and time.time() - _pt["t"] < 180):
        return
    _pt.update(sha=sha, t=time.time(), msg="installing", ok=None)

    def run():
        try:
            pt_install(sha)
        except Exception as e:
            _pt.update(ok=False, msg=str(e))
            print("update: Portainer could not install:", e, flush=True)
    threading.Thread(target=run, daemon=True).start()


@app.post("/api/update/install")
def update_install():
    """Anyone may ask for this: it only installs the version GitHub has already built and tested."""
    sha = os.environ.get("ONCUE_SHA", "dev")
    new = latest_built(True) if sha != "dev" else ""
    if not new or new.startswith(sha[:7]):
        return {"ok": True, "nothing": True}
    _pt.update(sha="", t=0)
    _pt_auto(new)
    return {"ok": True}


@app.get("/api/version")
def version(fresh: int = 0):
    sha = os.environ.get("ONCUE_SHA", "dev")
    new = latest_built(bool(fresh)) if sha != "dev" else ""
    upd = bool(new) and not new.startswith(sha[:7])
    if upd:
        _pt_auto(new)            # a new version is ready: ask Portainer to install it now (if set up)
    return {"build": os.environ.get("ONCUE_BUILD", "0"), "sha": sha, "short": sha[:7],
            "installing": upd and _pt["sha"] == new and _pt["ok"] is not False and time.time() - _pt["t"] < 300,
            "install_error": _pt["msg"] if upd and _pt["sha"] == new and _pt["ok"] is False else "",
            "can_install": bool(_pt_conf()["url"] and _pt_conf()["token"]),
            "date": os.environ.get("ONCUE_BUILD_DATE", ""),
            "url": f"https://github.com/KOCH-Engineering/oncue/commit/{sha}" if sha != "dev" else "",
            "update": upd, "latest": new[:7] if upd else "", "checked": bool(new), "box": bool(box_link()),
            "deploy": _deploy.get(sha[:7], ""),
            # a newer change on GitHub that is neither running nor built yet (GitHub Actions is building it)
            "building": bool(_latest["pending"]) and sha != "dev" and not _latest["pending"].startswith(sha[:7]) and not _latest["pending"].startswith(new[:7] or "-"),
            "pending": _latest["pending"][:7], "pending_msg": _latest["pending_msg"]}


@app.get("/api/ping")
def ping(x_access_code: str | None = Header(None)):
    check_code(x_access_code)
    return {"ok": True, "queue": work.qsize()}


@app.post("/api/pdfthumbs")
async def pdf_thumbs(file: UploadFile = File(...), x_access_code: str | None = Header(None)):
    """Small previews of every page in a PDF, so the user can pick only the pages with their part."""
    import base64, pypdfium2 as pdfium
    check_code(x_access_code)
    data = await file.read()
    try:
        pdf = pdfium.PdfDocument(data)
    except Exception:
        raise HTTPException(400, "Kunne ikke læse PDF'en")
    out = []
    heads = []
    enc = lambda im, q: "data:image/jpeg;base64," + base64.b64encode((lambda b: (im.save(b, "JPEG", quality=q), b)[1])(io.BytesIO()).getvalue()).decode()
    for i in range(min(len(pdf), 300)):
        pg = pdf[i]; w = pg.get_width() or 600
        img = pg.render(scale=900 / w).to_pil().convert("L")   # 900 px wide, greyscale
        # the top of the page, where title and part name ("Trumpet 3") are – big enough to read
        heads.append(enc(img.crop((0, 0, img.width, int(img.height * 0.2))), 70))
        full = img.copy(); full.thumbnail((700, 1000))
        out.append(enc(full, 60))
    return {"pages": len(pdf), "thumbs": out, "heads": heads, "max": MAX_PAGES}


@app.post("/api/convert")
async def convert(files: list[UploadFile] = File(...), title: str = Form(""), part: str = Form(""),
                  tempo: str = Form(""), sel: str = Form(""), x_access_code: str | None = Header(None)):
    check_code(x_access_code)
    if not files:
        raise HTTPException(400, "Ingen filer")
    jid = uuid.uuid4().hex
    ups = [(f.filename or "upload", await f.read()) for f in files]
    t = int(tempo) if re.fullmatch(r"\d{2,3}", tempo or "") else None
    with lock:
        jobs[jid] = {"t": time.time(), "state": "queued", "msg": "I kø…", "dir": tempfile.mkdtemp(prefix="omr_"),
                     "uploads": ups, "title": title.strip(), "part": part.strip(), "tempo": t,
                     "sel": (json.loads(sel) if sel.startswith("[") else [])}
        try:
            _job_save_inputs(jid, jobs[jid])
        except OSError as e:
            print("could not save job to disk", jid, e, flush=True)
    work.put(jid)
    return {"id": jid, "ahead": work.qsize() - 1}


def _direct_link(u: str) -> list[str]:
    """Turn a share link from Box / Dropbox / Google Drive / OneDrive into URLs that return the file itself."""
    m = re.match(r"https://([\w.-]*box\.com)/s/([A-Za-z0-9]+)", u)
    if m:  # Box shared link -> static download link (works for links open to "people with the link")
        return list(dict.fromkeys([f"https://{m.group(1)}/shared/static/{m.group(2)}", f"https://app.box.com/shared/static/{m.group(2)}"]))
    if "dropbox.com" in u:
        return [re.sub(r"([?&])dl=0", r"\1dl=1", u) if "dl=0" in u else u + ("&" if "?" in u else "?") + "dl=1"]
    m = re.search(r"drive\.google\.com/(?:file/d/|open\?id=|uc\?id=)([\w-]+)", u)
    if m:
        return [f"https://drive.google.com/uc?export=download&id={m.group(1)}"]
    if "1drv.ms" in u or "onedrive.live.com" in u:
        return [u + ("&" if "?" in u else "?") + "download=1", u]
    return [u]


def _public_host(host: str) -> bool:
    import socket, ipaddress
    try:
        for fam, _, _, _, sa in socket.getaddrinfo(host, 443):
            ip = ipaddress.ip_address(sa[0])
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
                return False
        return True
    except Exception:
        return False


# ---------------------------------------------------------------- Box (shared folder, read-only)
BOX_FILE = os.path.join(os.environ.get("DATA_DIR", "/data"), "box.json")


def box_link() -> str:
    """The shared Box folder: set by an admin in the app (kept in /data), or BOX_LINK in the environment."""
    try:
        with open(BOX_FILE) as f:
            v = json.load(f).get("link", "")
        if v:
            return v
    except Exception:
        pass
    return os.environ.get("BOX_LINK", "").strip()
_box_cache: dict = {}
_box_names: dict = {}


def _box_get(url: str) -> str:
    import urllib.request
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                                               "(KHTML, like Gecko) Chrome/131.0 Safari/537.36", "Accept-Language": "da,en;q=0.8"})
    return urllib.request.urlopen(req, timeout=20).read().decode("utf-8", "replace")


def _box_stream(html: str) -> dict:
    """Box embeds the folder listing as JSON in the page (Box.postStreamData = {...};)."""
    m = re.search(r"postStreamData\s*=\s*(\{.*?\});\s*\n", html, re.S) or re.search(r"postStreamData\s*=\s*(\{.*?\})\s*;?\s*</script>", html, re.S)
    if not m:
        raise HTTPException(502, "Kunne ikke læse mappen fra Box (ukendt sideformat – er linket delt med 'People with the link'?)")
    data = json.loads(m.group(1))
    for k, v in data.items():
        if "shared-folder" in k and isinstance(v, dict):
            return v
    raise HTTPException(502, "Box-siden indeholdt ingen mappeliste")


def _box_base():
    m = re.match(r"(https://[\w.-]*box\.com)/s/([A-Za-z0-9]+)", box_link())
    if not m:
        raise HTTPException(404, "Ingen Box-mappe sat op (BOX_LINK)")
    return m.group(1), m.group(2)


@app.get("/api/box")
def box_list(folder: str = "", x_access_code: str | None = Header(None)):
    """List a folder of the orchestra's shared Box folder (cached 10 min)."""
    check_code(x_access_code)
    host, name = _box_base()
    key = folder or "root"
    hit = _box_cache.get(key)
    if hit and time.time() - hit[0] < 600:
        return hit[1]
    base = f"{host}/s/{name}" + (f"/folder/{folder}" if folder else "")
    items, page, pages, title, crumbs = [], 1, 1, "", []
    while page <= pages and page <= 40:
        sf = _box_stream(_box_get(base + (f"?page={page}" if page > 1 else "")))
        pages = int(sf.get("pageCount") or 1)
        title = title or sf.get("currentFolderName") or (sf.get("folder") or {}).get("name") or ""
        crumbs = crumbs or [{"id": str(c.get("id")), "name": c.get("name")} for c in (sf.get("breadcrumbs") or sf.get("folderPath") or []) if isinstance(c, dict)]
        for it in sf.get("items") or []:
            tid = str(it.get("typedID") or "")
            typ = it.get("type") or ("folder" if tid.startswith("d_") else "file")
            iid = str(it.get("id") or tid[2:])
            nm = it.get("name") or ""
            items.append({"id": iid, "type": typ, "name": nm, "size": it.get("itemSize") or it.get("size"),
                          "date": it.get("contentUpdated") or it.get("date")})
            if typ == "file":
                _box_names[iid] = nm
        page += 1
    items.sort(key=lambda x: (x["type"] != "folder", x["name"].lower()))
    out = {"folder": folder, "title": title, "crumbs": crumbs, "items": items}
    if not items:
        out["keys"] = sorted(sf.keys())  # helps if Box changes its page format
    _box_cache[key] = (time.time(), out)
    return out


@app.post("/api/box/config")
def box_config(body: dict = Body(...), x_admin_code: str | None = Header(None)):
    """Admin: set (or clear) the orchestra's shared Box folder link."""
    _check_admin_share(x_admin_code)
    link = str(body.get("link", "")).strip()
    if link and not re.match(r"https://[\w.-]*box\.com/s/[A-Za-z0-9]+/?$", link):
        raise HTTPException(400, "Det ligner ikke et delt Box-link (https://app.box.com/s/…)")
    os.makedirs(os.path.dirname(BOX_FILE), exist_ok=True)
    with open(BOX_FILE, "w") as f:
        json.dump({"link": link.rstrip("/")}, f)
    _box_cache.clear()
    return {"ok": True, "box": bool(link)}


@app.get("/api/box/file")
def box_file(id: str, x_access_code: str | None = Header(None)):
    """Download one file from the shared Box folder (read-only)."""
    import urllib.request, urllib.parse
    check_code(x_access_code)
    host, name = _box_base()
    if not re.fullmatch(r"\d+", id):
        raise HTTPException(400, "Ugyldigt fil-id")
    url = f"{host}/index.php?rm=box_download_shared_file&shared_name={name}&file_id=f_{id}"
    r = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 OnCue"}), timeout=60)
    data = r.read(60 * 1024 * 1024 + 1)
    if len(data) > 60 * 1024 * 1024:
        raise HTTPException(413, "Filen er større end 60 MB")
    if data[:4] == b"%PDF":
        ctype = "application/pdf"
    elif data[:3] == b"\xff\xd8\xff":
        ctype = "image/jpeg"
    elif data[:8] == b"\x89PNG\r\n\x1a\n":
        ctype = "image/png"
    else:
        raise HTTPException(415, "Filen er hverken en PDF eller et billede")
    nm = _box_names.get(id, "box-fil")
    return Response(data, media_type=ctype, headers={"X-Filename": urllib.parse.quote(nm)})


@app.post("/api/fetch")
def fetch_url(body: dict = Body(...), x_access_code: str | None = Header(None)):
    """Download a PDF/image from a share link (Box, Dropbox, Google Drive, OneDrive or a plain https URL)."""
    import urllib.request, urllib.parse
    check_code(x_access_code)
    url = str(body.get("url", "")).strip()
    if not url.startswith("https://"):
        raise HTTPException(400, "Linket skal starte med https://")
    last = "ukendt fejl"
    for cand in _direct_link(url):
        try:
            req = urllib.request.Request(cand, headers={"User-Agent": "Mozilla/5.0 OnCue"})
            # follow redirects ourselves, so every hop is checked against private addresses
            for _ in range(8):
                host = urllib.parse.urlparse(req.full_url).hostname or ""
                if not _public_host(host):
                    raise HTTPException(400, "Linket peger ikke på en offentlig adresse")
                class NoRedirect(urllib.request.HTTPRedirectHandler):
                    def redirect_request(self, *a, **k): return None
                try:
                    r = urllib.request.build_opener(NoRedirect).open(req, timeout=20)
                except urllib.error.HTTPError as e:
                    if e.code in (301, 302, 303, 307, 308) and e.headers.get("Location"):
                        req = urllib.request.Request(urllib.parse.urljoin(req.full_url, e.headers["Location"]),
                                                     headers={"User-Agent": "Mozilla/5.0 OnCue"})
                        continue
                    raise
                break
            else:
                raise HTTPException(400, "For mange omdirigeringer")
            data = r.read(40 * 1024 * 1024 + 1)
            if len(data) > 40 * 1024 * 1024:
                raise HTTPException(413, "Filen er større end 40 MB")
            ctype = (r.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            if data[:4] == b"%PDF":
                ctype, ext = "application/pdf", ".pdf"
            elif data[:3] == b"\xff\xd8\xff":
                ctype, ext = "image/jpeg", ".jpg"
            elif data[:8] == b"\x89PNG\r\n\x1a\n":
                ctype, ext = "image/png", ".png"
            else:
                last = "linket gav ikke en PDF eller et billede (er det delt med 'alle med linket'?)"
                continue
            name = urllib.parse.unquote(os.path.basename(urllib.parse.urlparse(r.geturl()).path)) or "fil"
            cd = r.headers.get("Content-Disposition") or ""
            m = re.search(r"filename\*?=(?:UTF-8'')?\"?([^\";]+)", cd)
            if m:
                name = urllib.parse.unquote(m.group(1))
            if not name.lower().endswith(ext):
                name = re.sub(r"\.[A-Za-z0-9]{1,5}$", "", name) + ext
            return Response(data, media_type=ctype, headers={"X-Filename": urllib.parse.quote(name)})
        except HTTPException:
            raise
        except Exception as e:
            last = str(e)
    raise HTTPException(400, "Kunne ikke hente filen: " + last)


@app.get("/api/jobs/{jid}")
def job_status(jid: str, x_access_code: str | None = Header(None)):
    check_code(x_access_code)
    j = jobs.get(jid)
    if not j:
        raise HTTPException(404, "Ukendt job")
    out = {k: j.get(k) for k in ("state", "msg", "page", "pages", "pct", "staff", "staffs")}
    if j["state"] in ("done", "error"):
        out["xml"] = j.get("xml"); out["info"] = j.get("info")
        jobs.pop(jid, None)  # nothing is kept on the server once fetched
        shutil.rmtree(_jdir(jid), ignore_errors=True)
    return JSONResponse(out)


# ---------------------------------------------------------------- admin sharing
# An admin can hand a song to another user through a short code (for testing).
# Shares live in SHARE_DIR and expire after SHARE_TTL seconds.
import json, secrets
from fastapi import Body
os.makedirs(SHARE_DIR, exist_ok=True)
ALPH = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def _is_admin(code) -> bool:
    """The admin code from Portainer, or 'user:<personal code>' of a profile the admin has made an admin."""
    c = (code or "").strip()
    if ADMIN_CODE and c == ADMIN_CODE:
        return True
    if c.lower().startswith("user:"):
        try:
            with open(os.path.join(USERS_DIR, _ucode(c[5:]), "user.json"), encoding="utf-8") as f:
                return bool(json.load(f).get("admin"))
        except (OSError, ValueError):
            return False
    return False


def _check_admin_share(code):
    if not _is_admin(code):
        raise HTTPException(401, "Forkert admin-kode")


def _share_path(code: str) -> str:
    return os.path.join(SHARE_DIR, re.sub(r"[^A-Z0-9]", "", code.upper())[:12] + ".json")


@app.post("/api/share")
def share_create(song: dict = Body(...), x_admin_code: str | None = Header(None), x_user_code: str | None = Header(None)):
    if not (x_user_code and os.path.exists(os.path.join(_udir(x_user_code), "user.json"))):  # members with a profile may share too
        _check_admin_share(x_admin_code)
    if not isinstance(song.get("xml"), str) or len(song["xml"]) > 5_000_000:
        raise HTTPException(400, "Ingen eller for stor sang")
    keep = {k: song.get(k) for k in ("title", "instr", "voice", "part", "xml", "settings")}
    code = "".join(secrets.choice(ALPH) for _ in range(6))
    with open(_share_path(code), "w", encoding="utf-8") as f:
        json.dump({"t": time.time(), "song": keep}, f)
    return {"code": code, "expires_in": SHARE_TTL}


@app.get("/api/share/{code}")
def share_get(code: str, x_access_code: str | None = Header(None)):
    # no orchestra code needed: the random share code is the key (and expires after SHARE_TTL),
    # so a link can be sent to someone in another orchestra
    p = _share_path(code)
    try:
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
    except FileNotFoundError:
        raise HTTPException(404, "Ukendt eller udløbet kode")
    if time.time() - d["t"] > SHARE_TTL:
        os.remove(p)
        raise HTTPException(404, "Koden er udløbet")
    return d["song"]


def share_janitor():
    while True:
        time.sleep(3600)
        for fn in os.listdir(SHARE_DIR):
            p = os.path.join(SHARE_DIR, fn)
            try:
                if time.time() - os.path.getmtime(p) > SHARE_TTL:
                    os.remove(p)
            except OSError:
                pass


threading.Thread(target=share_janitor, daemon=True).start()


# ---------------------------------------------------------------- orchestra library
# A shared store: instrument -> part -> songs. Members read it with the orchestra code;
# only the admin can add or remove songs.
os.makedirs(LIB_DIR, exist_ok=True)
lib_lock = threading.Lock()


def _lib_path(sid: str) -> str:
    return os.path.join(LIB_DIR, re.sub(r"[^a-z0-9]", "", sid.lower())[:40] + ".json")


def _check_admin(code):
    if not _is_admin(code):
        raise HTTPException(401, "Forkert admin-kode")


@app.get("/api/library")
def lib_list(x_access_code: str | None = Header(None)):
    check_code(x_access_code)
    out = []
    for fn in sorted(os.listdir(LIB_DIR)):
        if not fn.endswith(".json"):
            continue
        try:
            with open(os.path.join(LIB_DIR, fn), encoding="utf-8") as f:
                d = json.load(f)
            out.append({k: d.get(k) for k in ("id", "title", "instr", "voice", "updated")})
        except (OSError, ValueError):
            pass
    return out


@app.get("/api/library/{sid}")
def lib_get(sid: str, x_access_code: str | None = Header(None)):
    check_code(x_access_code)
    try:
        with open(_lib_path(sid), encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        raise HTTPException(404, "Sangen findes ikke i lageret")


@app.post("/api/library")
def lib_put(song: dict = Body(...), x_admin_code: str | None = Header(None)):
    _check_admin(x_admin_code)
    if not isinstance(song.get("xml"), str) or len(song["xml"]) > 5_000_000:
        raise HTTPException(400, "Ingen eller for stor sang")
    sid = song.get("id") or ("l" + uuid.uuid4().hex[:12])
    rec = {k: song.get(k) for k in ("title", "instr", "voice", "xml", "settings")}
    rec.update(id=re.sub(r"[^a-z0-9]", "", sid.lower())[:40], updated=time.time())
    with lib_lock, open(_lib_path(rec["id"]), "w", encoding="utf-8") as f:
        json.dump(rec, f)
    return {"id": rec["id"], "updated": rec["updated"]}


@app.delete("/api/library/{sid}")
def lib_delete(sid: str, x_admin_code: str | None = Header(None)):
    _check_admin(x_admin_code)
    try:
        os.remove(_lib_path(sid))
    except FileNotFoundError:
        raise HTTPException(404, "Sangen findes ikke i lageret")
    return {"ok": True}


# ---------------------------------------------------------------- user profiles
# Each member has a profile on the server: name, instrument, part and their own songs. A personal
# 6-character code identifies them on any device (no passwords – many members aren't IT people).
# The admin can see and edit every profile and copy songs to a member.
USERS_DIR = os.environ.get("USERS_DIR", "/data/users")
os.makedirs(USERS_DIR, exist_ok=True)
users_lock = threading.Lock()
_UC = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"   # no 0/O, 1/I – easy to read aloud


def _ucode(c: str | None) -> str:
    return re.sub(r"[^A-Z0-9ÆØÅ-]", "", (c or "").strip().upper())[:24]


def _valid_own_code(c: str) -> str:
    """A code the member chose: 6-24 letters/digits/dash, not only letters of a short name, not taken."""
    k = _ucode(c)
    if len(k) < 6 or k != (c or "").strip().upper():  # letters may be typed in either case; codes match case-insensitively
        raise HTTPException(400, "Koden skal være 6–24 tegn: bogstaver, tal eller bindestreg (f.eks. KOCH-TROMPET3)")
    if os.path.exists(_udir(k)):
        raise HTTPException(409, "Den kode er allerede taget – vælg en anden")
    return k


def _udir(code: str) -> str:
    return os.path.join(USERS_DIR, _ucode(code))


def _uload(code: str) -> dict:
    try:
        with open(os.path.join(_udir(code), "user.json"), encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, ValueError):
        raise HTTPException(404, "Ukendt brugerkode")


def _usave(u: dict):
    os.makedirs(os.path.join(_udir(u["code"]), "songs"), exist_ok=True)
    u["updated"] = time.time()
    with users_lock, open(os.path.join(_udir(u["code"]), "user.json"), "w", encoding="utf-8") as f:
        json.dump(u, f, ensure_ascii=False)


def _usongs(code: str) -> list:
    d = os.path.join(_udir(code), "songs"); out = []
    if os.path.isdir(d):
        for fn in sorted(os.listdir(d)):
            try:
                with open(os.path.join(d, fn), encoding="utf-8") as f:
                    x = json.load(f)
                out.append({k: x.get(k) for k in ("id", "title", "instr", "voice", "updated", "src")})
            except (OSError, ValueError):
                pass
    return sorted(out, key=lambda x: (x.get("title") or "").lower())


def _usong_path(code: str, sid: str) -> str:
    return os.path.join(_udir(code), "songs", re.sub(r"[^a-z0-9]", "", sid.lower())[:40] + ".json")


def _usong_put(code: str, song: dict, src: str = "") -> dict:
    if not isinstance(song.get("xml"), str) or len(song["xml"]) > 5_000_000:
        raise HTTPException(400, "Ingen eller for stor sang")
    rec = {k: song.get(k) for k in ("title", "instr", "voice", "xml", "settings")}
    rec.update(id=re.sub(r"[^a-z0-9]", "", (song.get("id") or ("u" + uuid.uuid4().hex[:12])).lower())[:40],
               updated=time.time(), src=src or song.get("src") or "")
    os.makedirs(os.path.join(_udir(code), "songs"), exist_ok=True)
    with users_lock, open(_usong_path(code, rec["id"]), "w", encoding="utf-8") as f:
        json.dump(rec, f, ensure_ascii=False)
    return {"id": rec["id"], "updated": rec["updated"]}


PROFILE_FIELDS = ("first", "last", "email", "phone", "instr", "voice", "note")


def _uprofile(body: dict) -> dict:
    p = {k: str(body.get(k) or "").strip()[:120] for k in PROFILE_FIELDS if k in body}
    if "first" in p or "last" in p:  # display name = first + last
        p["name"] = (p.get("first", "") + " " + p.get("last", "")).strip()
    elif body.get("name"):
        p["name"] = str(body["name"]).strip()[:120]
    return p


@app.post("/api/users")
def user_create(body: dict = Body(...), x_access_code: str | None = Header(None)):
    """A member creates their own profile (needs the orchestra code). Returns their personal code."""
    check_code(x_access_code)
    p = _uprofile(body)
    if not p.get("name"):
        raise HTTPException(400, "Skriv dit fornavn")
    if str(body.get("code") or "").strip():
        code = _valid_own_code(str(body["code"]))
    else:
        for _ in range(50):
            code = "".join(secrets.choice(_UC) for _ in range(6))
            if not os.path.exists(_udir(code)):
                break
    u = dict(p, code=code, shown=(str(body.get("code") or "").strip() or code), created=time.time()); _usave(u)
    return u


@app.get("/api/me")
def me_get(x_user_code: str | None = Header(None)):
    u = _uload(x_user_code or "")
    return dict(u, songs=_usongs(u["code"]))


@app.put("/api/me")
def me_put(body: dict = Body(...), x_user_code: str | None = Header(None)):
    u = _uload(x_user_code or ""); u.update(_uprofile(body)); _usave(u)
    return u


@app.post("/api/me/code")
def me_code(body: dict = Body(...), x_user_code: str | None = Header(None)):
    """The member changes their personal code to one they can remember."""
    u = _uload(x_user_code or ""); new = _valid_own_code(str(body.get("code") or ""))
    with users_lock:
        os.rename(_udir(u["code"]), _udir(new))
    u["code"] = new; u["shown"] = str(body.get("code") or "").strip(); _usave(u)
    return u


@app.get("/api/me/songs/{sid}")
def me_song(sid: str, x_user_code: str | None = Header(None)):
    u = _uload(x_user_code or "")
    try:
        with open(_usong_path(u["code"], sid), encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        raise HTTPException(404, "Sangen findes ikke")


@app.post("/api/me/songs")
def me_song_put(song: dict = Body(...), x_user_code: str | None = Header(None)):
    """Back up a song the member made (e.g. from OMR) to their profile, so the admin can see and share it."""
    u = _uload(x_user_code or "")
    return _usong_put(u["code"], song, "egen")


@app.delete("/api/me/songs/{sid}")
def me_song_del(sid: str, x_user_code: str | None = Header(None)):
    u = _uload(x_user_code or "")
    try:
        os.remove(_usong_path(u["code"], sid))
    except FileNotFoundError:
        pass
    return {"ok": True}


# ---- members sending songs to each other (no codes, e-mails or phone numbers are revealed)
def _mid(code: str) -> str:
    import hashlib
    return hashlib.sha256(("oncue:" + _ucode(code)).encode()).hexdigest()[:12]


@app.get("/api/members")
def members(x_user_code: str | None = Header(None)):
    me = _uload(x_user_code or ""); out = []
    for c in sorted(os.listdir(USERS_DIR)):
        try:
            u = _uload(c)
        except HTTPException:
            continue
        if u["code"] != me["code"]:
            out.append({"id": _mid(u["code"]), "name": u.get("name") or "?", "instr": u.get("instr") or "", "voice": u.get("voice") or ""})
    return sorted(out, key=lambda u: (u["instr"], u["voice"], u["name"].lower()))


@app.post("/api/me/send")
def me_send(body: dict = Body(...), x_user_code: str | None = Header(None)):
    """Put a song straight into another member's profile – they get it next time OnCue opens."""
    me = _uload(x_user_code or ""); to = str(body.get("to") or "")
    for c in os.listdir(USERS_DIR):
        if _mid(c) == to:
            song = body.get("song") or {}
            return _usong_put(c, song, "fra " + (me.get("name") or "en bruger"))
    raise HTTPException(404, "Modtageren findes ikke")


# ---- admin
@app.get("/api/admin/users")
def adm_users(x_admin_code: str | None = Header(None)):
    _check_admin(x_admin_code); out = []
    for c in sorted(os.listdir(USERS_DIR)):
        try:
            u = _uload(c); u["nsongs"] = len(_usongs(c)); out.append(u)
        except HTTPException:
            pass
    return sorted(out, key=lambda u: (u.get("instr") or "", u.get("voice") or "", (u.get("name") or "").lower()))


@app.get("/api/admin/users/{code}")
def adm_user(code: str, x_admin_code: str | None = Header(None)):
    _check_admin(x_admin_code); u = _uload(code)
    return dict(u, songs=_usongs(u["code"]))


@app.post("/api/admin/users")
def adm_user_create(body: dict = Body(...), x_admin_code: str | None = Header(None)):
    """The admin creates a profile on behalf of a member."""
    _check_admin(x_admin_code)
    return user_create(body, x_access_code=ACCESS_CODE)


@app.put("/api/admin/users/{code}")
def adm_user_put(code: str, body: dict = Body(...), x_admin_code: str | None = Header(None)):
    _check_admin(x_admin_code); u = _uload(code)
    u.update(_uprofile(body))
    if "admin" in body:
        u["admin"] = bool(body["admin"])
    _usave(u)
    return u


@app.delete("/api/admin/users/{code}")
def adm_user_del(code: str, x_admin_code: str | None = Header(None)):
    _check_admin(x_admin_code); _uload(code)
    shutil.rmtree(_udir(code), ignore_errors=True)
    return {"ok": True}


@app.get("/api/admin/users/{code}/songs/{sid}")
def adm_song_get(code: str, sid: str, x_admin_code: str | None = Header(None)):
    _check_admin(x_admin_code)
    try:
        with open(_usong_path(code, sid), encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        raise HTTPException(404, "Sangen findes ikke")


@app.post("/api/admin/users/{code}/songs")
def adm_song_add(code: str, body: dict = Body(...), x_admin_code: str | None = Header(None)):
    """Give a member a song: copy from the orchestra library (lib), from another member (from + sid), or a MusicXML (xml)."""
    _check_admin(x_admin_code); _uload(code)
    if body.get("lib"):
        try:
            with open(_lib_path(body["lib"]), encoding="utf-8") as f:
                song = json.load(f)
        except FileNotFoundError:
            raise HTTPException(404, "Sangen findes ikke i lageret")
        song["id"] = "l" + song["id"]; src = "lager"
    elif body.get("from") and body.get("sid"):
        try:
            with open(_usong_path(body["from"], body["sid"]), encoding="utf-8") as f:
                song = json.load(f)
        except FileNotFoundError:
            raise HTTPException(404, "Sangen findes ikke hos den anden bruger")
        song["id"] = None; src = "kopi fra " + _uload(body["from"]).get("name", "")
    else:
        song = {k: body.get(k) for k in ("title", "instr", "voice", "xml")}; src = "admin"
    for k in ("title", "instr", "voice"):   # admin may override the labels
        if body.get("set_" + k):
            song[k] = body["set_" + k]
    return _usong_put(code, song, src)


@app.delete("/api/admin/users/{code}/songs/{sid}")
def adm_song_del(code: str, sid: str, x_admin_code: str | None = Header(None)):
    _check_admin(x_admin_code)
    try:
        os.remove(_usong_path(code, sid))
    except FileNotFoundError:
        raise HTTPException(404, "Sangen findes ikke")
    return {"ok": True}


@app.post("/api/debuglog")
async def debuglog(request: Request):
    """A member pressed 'Fejllog': print it to the container log (Portainer) and keep the last 20 in /data/logs."""
    txt = (await request.body())[:200_000].decode("utf-8", "replace")
    print("----- OnCue fejllog fra en bruger -----\n" + txt + "\n----- slut -----", flush=True)
    d = os.path.join(os.environ.get("DATA_DIR", "/data"), "logs"); os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, time.strftime("%Y%m%d-%H%M%S") + ".txt"), "w", encoding="utf-8") as f:
        f.write(txt)
    for old in sorted(os.listdir(d))[:-20]:
        os.remove(os.path.join(d, old))
    return {"ok": True}



@app.middleware("http")
async def _no_stale_app(request, call_next):
    """The app files must never be served from an old browser cache – otherwise an iPhone keeps running yesterday's
    code while the footer (asked live from the server) shows today's version."""
    resp = await call_next(request)
    pth = request.url.path
    if not pth.startswith("/api/") and (pth.endswith("/") or pth.endswith((".html", ".js", ".json", ".webmanifest", ".css"))):
        resp.headers["Cache-Control"] = "no-cache, must-revalidate"
    return resp

app.mount("/", StaticFiles(directory=STATIC, html=True), name="static")
