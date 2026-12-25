"""Bound and record real HTTP reads used by the unchanged official functions."""
import hashlib
import json
from pathlib import Path
import sys
import time


class PinnedHttp:
    def __init__(self, pins, output):
        self.pins = {item["url"]: item for item in pins}
        self.output = Path(output)
        self.output.mkdir()
        self.active_instance = None
        self.network_open = False
        self.calls = []
        self.stream = (self.output / "calls.jsonl").open("x")
        sys.addaudithook(self.audit)
        import requests.sessions

        original = requests.sessions.Session.request
        owner = self

        def request(session, method, url, **kwargs):
            item = {"index": len(owner.calls), "instance_id": owner.active_instance,
                    "method": method, "url": url, "started_unix_ns": time.time_ns()}
            owner.calls.append(item)
            owner.record({"phase": "start", **item})
            start = time.monotonic_ns()
            response = None
            body = bytearray()
            body_saved = False
            old_trust = session.trust_env
            try:
                if owner.active_instance is None or method.upper() != "GET" or url not in owner.pins:
                    raise ValueError("resource request is outside the frozen panel")
                if len(owner.calls) > 8:
                    raise ValueError("resource request budget")
                pin = owner.pins[url]
                kwargs.update(timeout=(10, 20), allow_redirects=False, stream=True)
                session.trust_env = False
                owner.network_open = True
                response = original(session, method, url, **kwargs)
                while len(body) <= 65536:
                    chunk = response.raw.read(min(16384, 65537 - len(body)), decode_content=True)
                    if not chunk:
                        break
                    body.extend(chunk)
                    if len(body) > 65536:
                        raise ValueError("resource response byte bound; one-byte excess probe retained")
                raw = bytes(body)
                with (owner.output / f"body-{item['index']:02d}.bin").open("xb") as handle:
                    handle.write(raw)
                body_saved = True
                item.update(status=response.status_code, final_url=response.url,
                            content_type=response.headers.get("Content-Type"),
                            bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
                expected = {key: pin[key] for key in ["status", "content_type", "bytes", "sha256"]}
                actual = {key: item[key] for key in expected}
                if response.url != url or actual != expected:
                    raise ValueError("resource response differs from its frozen identity")
                # This is the real HTTP response with its actual verified entity
                # bytes. No recorded response or generated substitute is returned.
                response._content = raw
                response._content_consumed = True
                item["verified"] = True
                return response
            except Exception as error:
                item.update(verified=False, error_type=type(error).__name__, error=str(error))
                raise
            finally:
                if not body_saved and body:
                    with (owner.output / f"partial-body-{item['index']:02d}.bin").open("xb") as handle:
                        handle.write(body)
                    item["partial_body_bytes"] = len(body)
                item["decoded_entity_bytes_observed"] = len(body)
                item["maximum_decoded_entity_read_bytes"] = 65537
                if response is not None:
                    response.close()
                session.trust_env = old_trust
                owner.network_open = False
                item["wall_ns"] = time.monotonic_ns() - start
                owner.record({"phase": "finish", **item})

        requests.sessions.Session.request = request

    def record(self, event):
        self.stream.write(json.dumps(event) + "\n")
        self.stream.flush()

    def audit(self, event, args):
        if event in {"subprocess.Popen", "os.system", "os.exec", "os.posix_spawn", "os.fork", "os.forkpty"}:
            raise RuntimeError("generator scope does not permit process execution")
        if event in {"socket.connect", "socket.getaddrinfo"} and not self.network_open:
            raise RuntimeError("network activity outside a pinned resource request")
