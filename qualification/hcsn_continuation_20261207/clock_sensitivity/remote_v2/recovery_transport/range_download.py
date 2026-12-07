"""Anonymous fixed-file range transport; used only after provider identity checks."""
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import re
import urllib.error
import urllib.parse
import urllib.request


def ranged_transport(module):
    class RangeTransport(module.KaggleTransport):
        def download(self, url, path, *, expected_size, max_bytes, require_content_length=False):
            if expected_size is None or expected_size <= 2*1024*1024:
                return super().download(url, path, expected_size=expected_size,
                                        max_bytes=max_bytes, require_content_length=require_content_length)
            if type(expected_size) is not int or not 0 < expected_size <= max_bytes:
                raise module.AdapterError("RANGE_BUDGET", "Manifest size exceeds the selected byte budget.")
            self._download_url(url)
            path = Path(path)
            parts = path.parent/(path.name+".parts")
            parts.mkdir(mode=0o700, exist_ok=False)
            ranges = [(start, min(start+1024*1024, expected_size)-1)
                      for start in range(0, expected_size, 1024*1024)]

            def once(index, etag, attempt):
                start, end = ranges[index]
                current, response = url, None
                opener = urllib.request.build_opener(module.NoRedirect())
                headers = {"User-Agent":"HeptaRuntime-Kaggle/0.1.7", "Accept-Encoding":"identity",
                           "Range":f"bytes={start}-{end}"}
                if etag is not None and not etag.startswith("W/"):
                    headers["If-Range"] = etag
                for redirect in range(6):
                    self._download_url(current)
                    try:
                        response = opener.open(urllib.request.Request(current, headers=headers), timeout=60)
                        break
                    except urllib.error.HTTPError as error:
                        if error.code in (301,302,303,307,308) and error.headers.get("Location"):
                            current = urllib.parse.urljoin(current, error.headers["Location"])
                            self._download_url(current)
                            error.close()
                            continue
                        code = error.code
                        error.close()
                        raise module.RemoteError("RANGE_HTTP_ERROR", "Range request failed.", status=code) from None
                if response is None:
                    raise module.AdapterError("RANGE_REDIRECT_LIMIT", "Range request exceeded its redirect limit.")
                local = parts/f"part_{index:04d}_attempt_{attempt}.bin"
                try:
                    if response.status != 206:
                        raise module.AdapterError("RANGE_UNSUPPORTED", "Only a strict partial-content response is admitted.")
                    if response.headers.get("Content-Encoding") not in (None, "identity"):
                        raise module.AdapterError("RANGE_ENCODING", "Range response must use identity encoding.")
                    content_range = response.headers.get("Content-Range", "")
                    match = re.fullmatch(r"bytes ([0-9]+)-([0-9]+)/([0-9]+)", content_range)
                    if match is None or tuple(map(int, match.groups())) != (start, end, expected_size):
                        raise module.AdapterError("RANGE_IDENTITY", "Content-Range differs from the exact requested interval.")
                    length = response.headers.get("Content-Length", "")
                    if not length.isdigit() or int(length) != end-start+1:
                        raise module.AdapterError("RANGE_LENGTH_HEADER", "Content-Length differs from the requested interval.")
                    actual_etag = response.headers.get("ETag")
                    if etag is not None and actual_etag != etag:
                        raise module.AdapterError("RANGE_ETAG", "Partial responses do not share the observed entity tag.")
                    fd = os.open(local, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW, 0o600)
                    size, digest = 0, hashlib.sha256()
                    with os.fdopen(fd, "wb") as stream:
                        while True:
                            value = response.read(min(65536, end-start+2-size))
                            if not value:
                                break
                            size += len(value)
                            if size > end-start+1:
                                raise module.AdapterError("RANGE_OVERSIZE", "Partial response exceeds its exact interval.")
                            stream.write(value)
                            digest.update(value)
                        stream.flush()
                        os.fsync(stream.fileno())
                    if size != end-start+1:
                        raise module.RemoteError("RANGE_SHORT_BODY", "Partial response terminated before its declared length.")
                    return dict(index=index, start=start, end=end, total=expected_size, bytes=size,
                                sha256=digest.hexdigest(), file=local.name, attempt=attempt,
                                etag=actual_etag, http_content_length=int(length), content_range=content_range,
                                redirect_count=redirect, final_host=urllib.parse.urlsplit(current).hostname)
                finally:
                    response.close()

            def retrieve(index, etag):
                failures = []
                for attempt in (1, 2):
                    try:
                        record = once(index, etag, attempt)
                        record["prior_failures"] = failures
                        return record
                    except (urllib.error.URLError, TimeoutError, OSError) as error:
                        code = type(error).__name__
                    except module.RemoteError as error:
                        if error.code != "RANGE_SHORT_BODY":
                            raise
                        code = error.code
                    failure = {"index":index, "attempt":attempt, "error_code":code}
                    (parts/f"failure_{index:04d}_{attempt}.json").write_text(json.dumps(failure)+"\n")
                    failures.append(failure)
                raise module.RemoteError("RANGE_TRANSPORT_ERROR", "Two bounded attempts did not produce the complete range.")

            first = retrieve(0, None)
            records = [first]
            with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
                futures = {pool.submit(retrieve, index, first["etag"]):index for index in range(1,len(ranges))}
                for future in concurrent.futures.as_completed(futures):
                    record = future.result()
                    records.append(record)
                    print(json.dumps({"stage":"verified_range", "file":path.name, "index":record["index"],
                                      "bytes":record["bytes"], "attempt":record["attempt"]}), flush=True)
            records.sort(key=lambda value:value["index"])
            digest, cursor = hashlib.sha256(), 0
            fd = os.open(path, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, "wb") as output:
                for record in records:
                    body = (parts/record["file"]).read_bytes()
                    if record["start"] != cursor or len(body) != record["bytes"] or hashlib.sha256(body).hexdigest() != record["sha256"]:
                        raise module.AdapterError("RANGE_ASSEMBLY", "Retained interval bytes or contiguous coverage changed.")
                    output.write(body)
                    digest.update(body)
                    cursor += len(body)
                output.flush()
                os.fsync(output.fileno())
            if cursor != expected_size:
                raise module.AdapterError("RANGE_COVERAGE", "Assembled ranges do not cover the declared file.")
            receipt = {"schema":"hepta.fixed-artifact-ranges.v1", "file":path.name,
                       "bytes":cursor, "sha256":digest.hexdigest(), "all_ranges_206":True,
                       "max_concurrent_requests":3, "max_attempts_per_range":2,
                       "exact_content_ranges_and_lengths_verified":True, "chunks":records}
            (path.parent/(path.name+".RANGES.json")).write_text(json.dumps(receipt, indent=2)+"\n")
            # The retained complete-byte manifest check remains in the caller.
            return {"bytes":cursor, "sha256":digest.hexdigest(), "http_content_length":cursor,
                    "http_content_length_verified":True, "http_length_evidence":"complete_exact_range_partition"}
    return RangeTransport
