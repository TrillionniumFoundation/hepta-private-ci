"""SOURCE ONLY: four full original HTTPS streams; no checkpoint-file cache."""
from contextlib import contextmanager
import time
from urllib.parse import urljoin, urlsplit

REPOSITORY = "lijiang/Omni-Diffusion"
REVISION = "2233ee1ae2aa2b63e00466197afdeea0ca9e0901"
SHARDS = (
    ("model-00001-of-00004.safetensors", 4992396112,
     "8b35dfdb5e496fd487d09b57b993bfd42726f8883d8b248c72a9c3e4aa623089"),
    ("model-00002-of-00004.safetensors", 4991481280,
     "87ad192520ebda1eb404f566dea689c95d2e3aa52ea7d1bef508419f2a829e18"),
    ("model-00003-of-00004.safetensors", 4828352366,
     "cf26b729c709cfe7d4937b9f8361c079708e8a1bfe8ffa71e85e34e814382b49"),
    ("model-00004-of-00004.safetensors", 1263460480,
     "c1110575f31d68d39ddd890f3935971a2c76d8add5e112b2aad9098d34090d43"),
)


def require(ok, code):
    if not ok:
        raise ValueError(code)


def allowed_url(url):
    p = urlsplit(url)
    host = p.hostname or ""
    require(p.scheme == "https" and p.port in (None, 443) and
            p.username is None and p.password is None and not p.fragment,
            "https_public_download_only")
    require(host == "huggingface.co" or host.endswith(".huggingface.co") or
            host.endswith(".hf.co"), "unapproved_download_redirect")
    return host


class CountedRaw:
    def __init__(self, raw, expected, deadline):
        self.raw, self.expected, self.deadline = raw, expected, deadline
        self.bytes = 0

    def read(self, count):
        require(type(count) is int and 0 <= count <= 4 * 1024 * 1024,
                "bounded_stream_read")
        require(time.monotonic() < self.deadline, "absolute_download_deadline")
        chunk = self.raw.read(count, decode_content=False)
        require(isinstance(chunk, bytes) and len(chunk) <= count, "raw_bytes_contract")
        self.bytes += len(chunk)
        require(self.bytes <= self.expected, "unexpected_extra_body")
        require(time.monotonic() < self.deadline, "absolute_download_deadline")
        return chunk


class FullShardHTTP:
    """A reviewed worker supplies an already-verified requests module and small logger."""
    def __init__(self, requests_module, deadline, record):
        self.session = requests_module.Session()
        self.session.trust_env = False
        self.session.verify = True
        adapter = requests_module.adapters.HTTPAdapter(max_retries=0)
        self.session.mount("https://", adapter)
        self.deadline, self.record = deadline, record
        self.opened, self.actual_body_bytes, self.http_requests = [], 0, 0

    @contextmanager
    def open_response(self, shard):
        expected = SHARDS[len(self.opened)] if len(self.opened) < len(SHARDS) else None
        require(expected == (shard["name"], shard["size"], shard["sha256"]),
                "fixed_four_shards_once_in_order")
        self.opened.append(shard["name"])
        url = f"https://huggingface.co/{REPOSITORY}/resolve/{REVISION}/{shard['name']}"
        response, counted, error = None, None, None
        start = time.monotonic()
        try:
            for hop in range(6):
                host = allowed_url(url)
                remaining = self.deadline - time.monotonic()
                require(remaining > 0, "absolute_download_deadline")
                self.http_requests += 1
                self.record({"event": "checkpoint_http_request", "shard": shard["name"],
                             "hop": hop, "host": host, "method": "GET", "range": None})
                response = self.session.get(url, stream=True, allow_redirects=False,
                    timeout=(min(10.0, remaining), min(30.0, remaining)),
                    headers={"Accept-Encoding": "identity", "User-Agent": "Hepta-NDU-FullCheckpoint/1"})
                if response.status_code not in (301, 302, 303, 307, 308):
                    break
                require(hop < 5 and "Location" in response.headers, "redirect_bound")
                url = urljoin(url, response.headers["Location"])
                allowed_url(url)  # Validate before contacting the next host.
                response.close()
                response = None
            require(response is not None and response.status_code == 200, "whole_shard_status")
            require(response.headers.get("Content-Encoding", "identity").lower() == "identity",
                    "identity_body_encoding")
            length = response.headers.get("Content-Length")
            require(length is None or int(length) == shard["size"], "whole_shard_length")
            counted = CountedRaw(response.raw, shard["size"], self.deadline)
            view = type("ResponseView", (), {})()
            view.status_code, view.headers, view.raw = response.status_code, response.headers, counted
            yield view  # stream_reader verifies the entire original SHA before commit.
        except BaseException as exc:
            error = type(exc).__name__
            raise
        finally:
            if response is not None:
                response.close()
            received = 0 if counted is None else counted.bytes
            self.actual_body_bytes += received
            self.record({"event": "checkpoint_http_closed", "shard": shard["name"],
                         "body_bytes_returned_to_reader": received,
                         "wire_bytes_including_redirects_and_failed_reads": None,
                         "elapsed_seconds": time.monotonic() - start,
                         "error_type": error, "weight_files_written": 0})

    def close(self):
        self.session.close()
