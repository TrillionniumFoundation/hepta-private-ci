"""One exact-commit source retry: 32 MiB, 240 seconds, no model execution."""
import hashlib
import json
from pathlib import Path
import signal
import time
import urllib.request

URL = "https://codeload.github.com/Jakobovski/free-spoken-digit-dataset/zip/26eb9aaf76e81b692f806f9140c2d2777410d7a1"
ROOT = Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/private-inputs/fsdd-20261229-v3")
CAP = 32*1024*1024


def sha_file(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1048576):
            h.update(chunk)
    return h.hexdigest()


def timeout(signum, frame):
    raise TimeoutError("absolute 240-second FSDD source deadline")


def main():
    ROOT.mkdir(parents=True,exist_ok=False)
    partial = ROOT/"archive.partial"; started = time.perf_counter(); written = 0
    receipt = dict(schema="hepta.fsdd-source-acquisition.v3",url=URL,maximum_bytes=CAP,absolute_deadline_seconds=240,
        original_v1_v2_preserved=True,archive_complete=False,zip_content_verified=False,
        scientific_model_execution=False,source_sha256=sha_file(Path(__file__)))
    receipt["transport_revision_sha256"] = hashlib.sha256(Path(__file__).with_name("FSDD_TRANSPORT_REVISION_V3.json").read_bytes()).hexdigest()
    signal.signal(signal.SIGALRM,timeout); signal.alarm(240)
    try:
        request = urllib.request.Request(URL,headers={"User-Agent":"hepta-source-provenance/1","Accept-Encoding":"identity"})
        with urllib.request.urlopen(request,timeout=15) as response:
            receipt.update(http_status=response.status,resolved_url=response.url,
                headers={k:response.headers.get(k) for k in ("Content-Type","Content-Length","ETag","Last-Modified")})
            length = response.headers.get("Content-Length")
            if response.status != 200 or length is not None and int(length) > CAP:
                raise ValueError("bounded HTTP source contract failed before body")
            ended = False
            with partial.open("xb") as output:
                while written < CAP:
                    chunk = response.read1(min(65536,CAP-written))
                    if not chunk:
                        ended = True; break
                    output.write(chunk); written += len(chunk)
            if not ended or length is not None and written != int(length):
                raise ValueError("body limit or declared-length mismatch")
            final = ROOT/"fsdd_26eb9aaf.zip"; partial.rename(final)
            receipt.update(archive_complete=True,archive_path=str(final))
    except Exception as error:
        receipt["error"] = type(error).__name__+": "+str(error)
    finally:
        signal.alarm(0)
        path = Path(receipt["archive_path"]) if receipt["archive_complete"] else partial
        receipt.update(elapsed_seconds=time.perf_counter()-started,retained_bytes=path.stat().st_size if path.exists() else 0,
            retained_sha256=sha_file(path) if path.exists() else None,retained_path=str(path) if path.exists() else None)
        out = ROOT/"FETCH_RECEIPT.json"; out.write_text(json.dumps(receipt,sort_keys=True,indent=2,allow_nan=False)+"\n")
        print(json.dumps(dict(receipt_path=str(out),receipt_sha256=sha_file(out),receipt=receipt)),flush=True)


if __name__ == "__main__":
    main()
