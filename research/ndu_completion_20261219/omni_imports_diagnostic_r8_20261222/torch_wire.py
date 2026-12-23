"""SOURCE ONLY: one complete official Torch wheel stream; four bounded outputs."""
import hashlib
import struct
import time
import urllib.request
import zlib


def require(ok, code):
    if not ok:
        raise ValueError(code)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("torch_wheel_redirect_forbidden")


def fetch_verified(binding, deadline, emit):
    require(binding["schema"] == "hepta.omni.r3.official-torch-wire.v1" and
            binding["wheel_bytes"] == 554620639 and
            binding["wheel_sha256"] == "3a78ea0a4d6605c1e351b33ab8aabe44ddb815239cec00cc6f85555d26c0a5a5",
            "fixed_official_torch_wheel")
    expected = {"torch/__init__.py"} | {"torch-2.14.1+cu130.dist-info/" + x
                                      for x in ("METADATA", "WHEEL", "RECORD")}
    require(set(binding["members"]) == expected, "four_fixed_selected_members")
    segments = {(name, part): bytearray() for name in expected for part in ("header", "body")}
    require(sum(x[part]["bytes"] for x in binding["members"].values()
                for part in ("header", "body")) < 1 << 20, "bounded_selected_compressed_spans")
    url = "https://download-r2.pytorch.org/whl/cu130/torch-2.14.1%2Bcu130-cp313-cp313-manylinux_2_28_x86_64.whl"
    require(binding["url"] == url and time.monotonic() < deadline, "fixed_https_and_deadline")
    opener = urllib.request.build_opener(NoRedirect())
    request = urllib.request.Request(url, headers={"Accept-Encoding": "identity"})
    digest, count, response = hashlib.sha256(), 0, None
    try:
        response = opener.open(request, timeout=min(30, deadline - time.monotonic()))
        require(response.status == 200 and response.geturl() == url and
                response.headers.get("Content-Encoding", "identity") == "identity" and
                int(response.headers["Content-Length"]) == binding["wheel_bytes"],
                "one_complete_torch_wheel_response")
        while count < binding["wheel_bytes"]:
            require(time.monotonic() < deadline, "torch_wheel_absolute_deadline")
            block = response.read(min(1 << 20, binding["wheel_bytes"] - count))
            require(block, "torch_wheel_early_eof")
            digest.update(block)
            end = count + len(block)
            for (name, part), retained in segments.items():
                span = binding["members"][name][part]
                lo, hi = max(count, span["offset"]), min(end, span["offset"] + span["bytes"])
                if hi > lo:
                    retained.extend(block[lo - count:hi - count])
            count = end
        require(response.read(1) == b"" and digest.hexdigest() == binding["wheel_sha256"],
                "complete_official_torch_sha256_before_use")
        outputs = {}
        for name, row in binding["members"].items():
            for part in ("header", "body"):
                raw = bytes(segments[(name, part)])
                require(len(raw) == row[part]["bytes"] and hashlib.sha256(raw).hexdigest() ==
                        row[part]["sha256"], "official_member_span_identity")
            header, body = bytes(segments[(name, "header")]), bytes(segments[(name, "body")])
            fields = struct.unpack("<4s5H3L2H", header)
            require(fields[0] == b"PK\x03\x04" and not fields[2] & 1 and fields[3] == 8,
                    "official_deflated_unencrypted_member")
            nlen, xlen = fields[9], fields[10]
            require(body[:nlen].decode("utf-8") == name and nlen + xlen <= len(body),
                    "official_selected_member_name")
            decoder = zlib.decompressobj(-15)
            value = decoder.decompress(body[nlen + xlen:], row["bytes"] + 1)
            require(decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail and
                    len(value) == row["bytes"] and hashlib.sha256(value).hexdigest() == row["sha256"],
                    "official_selected_plaintext_identity")
            outputs[name] = value
        require(time.monotonic() < deadline, "torch_wheel_completed_before_absolute_deadline")
        emit({"event": "complete_official_torch_wheel_verified", "bytes": count,
              "sha256": digest.hexdigest(), "selected_bytes": sum(map(len, outputs.values())),
              "whole_wheel_file_written": False, "http_requests": 1})
        require(time.monotonic() < deadline, "torch_wheel_return_before_absolute_deadline")
        return outputs
    except BaseException:
        emit({"event": "official_torch_wheel_failed", "received_bytes": count,
              "partial_sha256": digest.hexdigest(), "automatic_retries": 0})
        raise
    finally:
        if response is not None:
            response.close()
