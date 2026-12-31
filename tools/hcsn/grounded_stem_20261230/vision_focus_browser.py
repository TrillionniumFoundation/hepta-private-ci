"""Local MiniWoB++ harness. Only raw, unlabelled 160 x 160 RGB crops go to the worker."""
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import select
import subprocess
import sys
from time import monotonic

from PIL import Image
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
UPSTREAM = "9817e4c9618092f2db8962e13690ed718d3f4db8"
PINS = {
    "miniwob/visual-addition.html": "42fa2a627721582d2dae15716e59691ac1e87ade875dc2be21db167ccd935b4d",
    "miniwob/count-sides.html": "507646195382fb14bbdc7c18137bc6d16af4b58ee479cbdb5c0aaf371015503e",
    "core/core.css": "795f8e686125b71e89a21ffe9e03406c6498f1e135175ba63321f3051a720042",
    "core/core.js": "db8f489ab947a3194b99e718bce5e59ea9aaf0a3c35410d8c9c79e56e6123d14",
    "core/d3.v3.min.js": "8ca4da6691fb142cd76283014e887e7c3e61e3b63eff9ebb08eeb5c51d56aafb",
    "common/ui_utils.js": "65301ee11f483df7e9114f3fac2e2938e8b56933fecbed36bce310e2d8d90368"
}
WORKER = "d70240605174b6c96788477198493fe27ef509d0bca42783b2b45cfa4c8c1977"
TASKS = ("visual-addition", "count-sides")
ARMS = ("visible", "shuffle", "blank")
VIEW = dict(width=400, height=360)
CROP = dict(x=0, y=50, width=160, height=160)
BLANK = b"\xff"*(160*160*3)
BEGIN = 's=>{Math.seedrandom(String(s));core.setDataMode("test");core.startEpisodeReal()}'
OUTCOME = '[WOB_DONE_GLOBAL,WOB_RAW_REWARD_GLOBAL,WOB_REWARD_REASON==="timed out"]'
# The following runs only in the actuator, after the model has sealed a proposal.
# No data-* attributes, classes, input values, element ids or hidden content.
CONTROLS = """() => {
 const result = [];
 for(const node of document.querySelectorAll("input,button")){
   const r=node.getBoundingClientRect(), x=Math.floor(r.x+r.width/2), y=Math.floor(r.y+r.height/2);
   if(x<0 || x>=160 || y<50 || y>=210 || !node.contains(document.elementFromPoint(x,y))) continue;
   const kind=node.tagName.toLowerCase();
   result.push([kind,kind==="button" ? node.innerText.trim() : "",x,y]);
 }
 return result;
}"""


def need(ok, why):
    if not ok:
        raise ValueError(why)


def digest(b):
    return sha256(b).hexdigest()


def compact(value):
    return json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":")).encode("ascii")


def validate(base):
    paths = []
    for name, value in PINS.items():
        p = base / name
        need(p.resolve() == p and digest(p.read_bytes()) == value, "upstream "+name)
        paths.append(p.as_uri())
    need(digest((HERE/"vision_focus.py").read_bytes()) == WORKER, "pixel source")
    return set(paths)


class Inference:
    def __init__(self):
        env = {k:os.environ[k] for k in ("PATH", "HEPTA_VISION_MODEL")}
        env.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", LC_ALL="C.UTF-8")
        py = os.environ.get("HEPTA_VISION_PYTHON", sys.executable)
        need(Path(py).is_absolute() and Path(env["HEPTA_VISION_MODEL"]).is_absolute(), "absolute inputs")
        self.proc = subprocess.Popen([py, "-IB", str(HERE/"vision_focus.py"), "--serve"],
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, cwd=HERE, env=env)
        self.count = 0

    def receive(self, timeout):
        need(select.select([self.proc.stdout], [], [], timeout)[0], "worker timeout")
        raw = self.proc.stdout.readline(2000001)
        need(raw.endswith(b"\n") and len(raw) <= 2000000, "worker stopped")
        return json.loads(raw)

    def read(self, raw):
        need(len(raw) == len(BLANK), "RGB")
        self.proc.stdin.write(raw)
        self.proc.stdin.flush()
        data = self.receive(60)
        need(set(data) == {"frame", "mask", "evidence", "proposal"} and data["frame"] == digest(raw), "frame")
        need(type(data["evidence"]) is bool and type(data["mask"]) is int and 0 <= data["mask"] < 2**32
             and (data["proposal"] is None or type(data["proposal"]) is int), "proposal")
        self.count += 1
        return data

    def finish(self):
        self.proc.stdin.close()
        report = self.receive(180)
        need(self.proc.wait(timeout=30) == 0 and not self.proc.stdout.read(1), "exit")
        need(report["frames"] == self.count, "frames")
        return report

    def stop(self):
        if self.proc.poll() is None:
            self.proc.kill()
        self.proc.wait()


def assignments(seeds):
    # A fixed permutation with no index left in place. Same task, different instance.
    plans = {}
    for name in TASKS:
        order = sorted(seeds, key=lambda s: digest(compact(["fixed-vision-shuffle-v1", name, s])))
        for s, t in zip(order, order[1:]+order[:1], strict=True):
            need(s != t, "derangement")
            plans[name, s] = t
    return plans


def acquire(page):
    png = page.screenshot(clip=CROP, scale="css", type="png")
    with Image.open(BytesIO(png)) as image:
        need(image.size == (160, 160), "crop")
        return image.convert("RGB").tobytes()


def command(page, data, controls):
    # Only a mouse and keyboard. The rendered buttons or the input determine the actuator.
    visible = {(kind, label):(x, y) for kind, label, x, y in controls}
    need(len(visible) == len(controls), "duplicate visible controls")
    value = data["proposal"]
    if ("input", "") in visible:
        need(set(visible) == {("input", ""), ("button", "Submit")}, "answer form")
        if not data["evidence"] or value is None or not 2 <= value <= 20:
            return "abstain"
        page.mouse.click(*visible["input", ""])
        page.keyboard.type(str(value))
        page.mouse.click(*visible["button", "Submit"])
        return "type-submit"
    need(set(visible) == {("button", str(i)) for i in range(3, 8)}, "choice form")
    if not data["evidence"] or ("button", str(value)) not in visible:
        return "abstain"
    page.mouse.click(*visible["button", str(value)])
    return "click"


def measure(page, base, key, arm, donor, cache, worker, layouts):
    task, seed = key
    url = (base/"miniwob"/(task+".html")).as_uri()
    page.goto(url, wait_until="load")
    start = monotonic()
    page.evaluate(BEGIN, seed)
    screen = acquire(page)
    actual = digest(screen)
    if arm == "visible":
        cache[key] = screen
        raw = screen
    else:
        need(cache[key] == screen, "nonreproducible initial screenshot")
        raw = cache[task, donor] if arm == "shuffle" else BLANK
    data = worker.read(raw)
    sealed = digest(compact(data))
    # The controller receives nothing back from the page. Observation and action remain distinct.
    controls = page.evaluate(CONTROLS)
    if controls not in layouts:
        layouts.append(controls)
    need(page.url == url, "unexpected page")
    if page.evaluate("WOB_DONE_GLOBAL"):
        action = "expired"
    else:
        action = command(page, data, controls)
    done, reward, timed_out = page.evaluate(OUTCOME)
    elapsed = round(1000*(monotonic()-start))
    need(page.url == url and digest(compact(data)) == sealed, "proposal change")
    ok = bool(action in ("click", "type-submit") and done and reward == 1 and not timed_out)
    return [seed, actual, donor, data["frame"], data["mask"], data["evidence"], data["proposal"],
            layouts.index(controls), action, done, reward if done else None, timed_out, ok, elapsed]


def run(mode, base):
    allowed = validate(base)
    seeds = list(range(11, 15) if mode == "--smoke" else range(8275460, 8275492) if mode == "--replay" else range(9134560, 9134608))
    plans = assignments(seeds)
    cache, results, layouts = {}, {}, []
    worker = Inference()
    try:
        need(worker.receive(600) == {"ready":True}, "model init")
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.environ.get("CHROMIUM") or None, headless=True,
                                        args=["--disable-gpu", "--disable-background-networking"])
            try:
                for arm in ARMS:
                    results[arm] = {}
                    for task in TASKS:
                        rows = []
                        for seed in seeds:
                            donor = plans[task, seed] if arm == "shuffle" else seed if arm == "visible" else None
                            context = browser.new_context(viewport=VIEW, device_scale_factor=1, offline=True,
                                                          accept_downloads=False, service_workers="block")
                            try:
                                context.route("**/*", lambda r: r.continue_() if r.request.url in allowed else r.abort())
                                page = context.new_page()
                                rows.append(measure(page, base, (task, seed), arm, donor, cache, worker, layouts))
                            finally:
                                context.close()
                        results[arm][task] = dict(
                            count=len(rows), ok=sum(r[12] for r in rows),
                            wrong=sum(r[10] == -1 and not r[11] for r in rows),
                            timeout=sum(r[11] for r in rows), abstain=sum(r[8] == "abstain" for r in rows),
                            identical=sum(r[1] == r[3] for r in rows), rows=rows)
            finally:
                browser.close()
        witness = worker.finish()
    finally:
        worker.stop()
    need(worker.count == len(TASKS)*len(ARMS)*len(seeds), "coverage")
    need(validate(base) == allowed, "upstream drift")
    return dict(schema="vision.browser.2", mode=mode, upstream=UPSTREAM, files=PINS, worker=WORKER,
                physical=digest((HERE/"vision_physical.py").read_bytes()), viewport=VIEW, crop=CROP,
                blank=digest(BLANK), layouts=layouts, witness=witness,
                fields="seed screen donor frame mask evidence proposal layout action done raw timeout ok ms".split(),
                results=results)


if __name__ == "__main__":
    need(sys.flags.isolated and sys.dont_write_bytecode and len(sys.argv) == 3
         and sys.argv[1] in ("--smoke", "--trial", "--replay"), "python -IB vision_focus_browser.py MODE HTML")
    sys.stdout.buffer.write(compact(run(sys.argv[1], Path(sys.argv[2]).resolve()))+b"\n")
