"""One bounded official TGZ prefix read; metadata only, no scientific model execution."""
import gzip
import hashlib
import json
from pathlib import Path
import signal
import struct
import tarfile
import time
import urllib.request
import zlib

URL = "https://webshare.cvg.cit.tum.de/g/rgbd/dataset/freiburg1/rgbd_dataset_freiburg1_xyz.tgz"
ETAG = '"1ab70def-4ae2a1dc2ae80"'
TOTAL, PREFIX_CAP, EXPANDED_CAP = 448204271, 4194304, 67108864
OUTPUT = Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/private-inputs/tum-xyz-prefix-20261229-v1")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def timeout(signum, frame):
    raise TimeoutError("absolute 30-second source-prefix deadline")


class BoundedReader:
    def __init__(self, stream):
        self.stream, self.count = stream, 0

    def read(self, size=-1):
        size = min(size if size >= 0 else 10240, EXPANDED_CAP-self.count+1)
        value = self.stream.read(size)
        self.count += len(value)
        if self.count > EXPANDED_CAP:
            raise ValueError("expanded prefix exceeds metadata inspection cap")
        return value


def png_metadata(raw):
    if raw[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("RGB member lacks PNG signature")
    offset, ended, header = 8, False, None
    while offset+12 <= len(raw):
        size = struct.unpack(">I",raw[offset:offset+4])[0]
        kind = raw[offset+4:offset+8]
        end = offset+12+size
        if end > len(raw):
            raise ValueError("incomplete PNG chunk")
        chunk = raw[offset+8:offset+8+size]
        if zlib.crc32(kind+chunk) & 0xffffffff != struct.unpack(">I",raw[offset+8+size:end])[0]:
            raise ValueError("PNG CRC mismatch")
        if kind == b"IHDR":
            if header is not None or size != 13:
                raise ValueError("PNG IHDR mismatch")
            header = list(struct.unpack(">IIBBBBB",chunk))
        offset = end
        if kind == b"IEND":
            ended = size == 0 and offset == len(raw)
            break
    if not ended or header is None:
        raise ValueError("PNG end/header missing")
    return dict(width=header[0],height=header[1],bit_depth=header[2],color_type=header[3],
                compression=header[4],filter_method=header[5],interlace=header[6],all_chunk_crc_valid=True)


def inspect(path, report):
    records, rgb = [], []
    with path.open("rb") as file, gzip.GzipFile(fileobj=file) as compressed:
        reader = BoundedReader(compressed)
        try:
            with tarfile.open(fileobj=reader, mode="r|") as archive:
                for member in archive:
                    if Path(member.name).is_absolute() or ".." in Path(member.name).parts or member.issym() or member.islnk():
                        raise ValueError("unexpected archive member path/type")
                    record = dict(name=member.name,bytes=member.size,directory=member.isdir())
                    if member.isfile():
                        if member.size > 2097152:
                            raise ValueError("metadata inspection member exceeds 2 MiB")
                        raw = archive.extractfile(member).read(member.size+1)
                        if len(raw) != member.size:
                            raise EOFError("incomplete member in retained range")
                        record["sha256"] = sha(raw)
                        if "/rgb/" in member.name and member.name.endswith(".png"):
                            record["png"] = png_metadata(raw); rgb.append(record)
                        if member.name.endswith("/rgb.txt"):
                            if len(raw) > 131072:
                                raise ValueError("RGB timestamp index too large")
                            rows = [line.split() for line in raw.decode().splitlines() if line and not line.startswith("#")]
                            if any(len(row) != 2 for row in rows):
                                raise ValueError("RGB timestamp record shape")
                            (OUTPUT/"rgb.txt").write_bytes(raw)
                            report["rgb_index"] = dict(bytes=len(raw),sha256=sha(raw),rows=len(rows),first=rows[0],last=rows[-1])
                    if len(records) < 128:
                        records.append(record)
        except (EOFError, tarfile.ReadError) as error:
            report["incomplete_archive_expected"] = type(error).__name__+": "+str(error)
        finally:
            report.update(expanded_bytes_read=reader.count,complete_member_records=records,
                          complete_rgb_png_count=len(rgb),complete_rgb_png_metadata=rgb)


def main():
    OUTPUT.mkdir(parents=True,exist_ok=False)
    prefix = OUTPUT/"xyz_bytes_0_4194303.gz.part"
    started, downloaded = time.perf_counter(), 0
    report = dict(schema="hepta.tum-rgb-prefix-inspection.v1",requested_url=URL,expected_etag=ETAG,
        expected_object_bytes=TOTAL,requested_range=[0,PREFIX_CAP-1],max_download_bytes=PREFIX_CAP,
        absolute_seconds=30,network_deadline_seconds=25,max_expanded_bytes=EXPANDED_CAP,full_archive_downloaded=False,
        model_execution=False,source_sha256=sha(Path(__file__).read_bytes()),range_download_complete=False)
    signal.signal(signal.SIGALRM,timeout); signal.alarm(25)
    try:
        request = urllib.request.Request(URL,headers={"Range":f"bytes=0-{PREFIX_CAP-1}","If-Range":ETAG,"Accept-Encoding":"identity"})
        with urllib.request.urlopen(request,timeout=10) as response:
            report.update(http_status=response.status,content_range=response.headers.get("Content-Range"),
                etag=response.headers.get("ETag"),resolved_url=response.url,content_length=response.headers.get("Content-Length"))
            if response.status != 206 or report["content_range"] != f"bytes 0-{PREFIX_CAP-1}/{TOTAL}" or report["etag"] != ETAG:
                raise ValueError("range/version contract failed; body not consumed")
            with prefix.open("xb") as output:
                while downloaded < PREFIX_CAP:
                    chunk = response.read1(min(65536,PREFIX_CAP-downloaded))
                    if not chunk:
                        break
                    output.write(chunk); downloaded += len(chunk)
            if downloaded != PREFIX_CAP:
                raise EOFError("incomplete requested range")
        report["range_download_complete"] = True
    except Exception as error:
        report["error"] = type(error).__name__+": "+str(error)
    finally:
        signal.alarm(0)
        remaining = 30-(time.perf_counter()-started)
        if prefix.exists() and prefix.stat().st_size > 0 and remaining > 0:
            signal.setitimer(signal.ITIMER_REAL,remaining)
            try:
                inspect(prefix,report)
            except Exception as error:
                report["metadata_inspection_error"] = type(error).__name__+": "+str(error)
            finally:
                signal.setitimer(signal.ITIMER_REAL,0)
        report.update(actual_downloaded_bytes=downloaded,elapsed_seconds=time.perf_counter()-started,
            prefix_sha256=sha(prefix.read_bytes()) if prefix.exists() else None,
            prefix_path=str(prefix) if prefix.exists() else None)
        receipt = OUTPUT/"FETCH_AND_MEMBER_RECEIPT.json"
        receipt.write_text(json.dumps(report,sort_keys=True,indent=2,allow_nan=False)+"\n")
        print(json.dumps(dict(receipt_path=str(receipt),receipt_sha256=sha(receipt.read_bytes()),report=report)),flush=True)


if __name__ == "__main__":
    main()
