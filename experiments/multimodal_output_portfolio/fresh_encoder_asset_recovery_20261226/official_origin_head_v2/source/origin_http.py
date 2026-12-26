"""One official HEAD invocation; every redirect is normal HTTPS and HEAD-only."""
import re
from http.client import IncompleteRead
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import (BaseHandler, HTTPRedirectHandler, ProxyHandler,
                            Request, build_opener)
from origin_io import ContractError, digest, encoded, error_projection, require, safe_location

def approved(g, url, *, first=False):
    p = urlsplit(url)
    require(p.scheme == "https" and p.hostname in g.plan["network"]["allowed_hosts"],
            "only frozen HTTPS hosts")
    require(p.port in (None, 443) and p.username is None and p.password is None
            and not p.fragment, "normal HTTPS URL authority")
    if p.hostname == "huggingface.co" or first:
        require(url == g.plan["origin_url"] and not p.query, "exact official fixed revision")
    else:
        require(p.path == g.plan["network"]["allowed_cdn_path"], "exact prior asset CDN path")

def public_headers(g, headers):
    allowed = set(g.plan["privacy"]["public_headers"])
    rows = []
    for key, value in headers:
        key = key.lower()
        if key not in allowed:
            continue
        canonical = ((key == "content-length" and re.fullmatch(r"[0-9]{1,20}", value))
                     or (key == "content-range" and
                         re.fullmatch(r"bytes [0-9]{1,20}-[0-9]{1,20}/[0-9]{1,20}", value))
                     or (key == "accept-ranges" and value == "bytes")
                     or (key == "content-encoding" and value == "identity")
                     or (key == "etag" and value == g.plan["expected_model"]["strong_etag"]))
        rows.append({"name": key, "value": value if canonical else None,
                     "value_redacted": not bool(canonical), "chars": len(value),
                     "value_sha256": digest(value.encode("utf8", "replace"))})
    return rows

class APIRecords(BaseHandler):
    handler_order = 100

    def __init__(self, g):
        self.g = g

    def http_request(self, request):
        g = self.g
        approved(g, request.full_url, first=g.counts["request_intents"] == 0)
        require(request.get_method() == "HEAD", "HEAD only")
        require(g.counts["request_intents"] < 1 + g.plan["network"]["max_normal_redirects"],
                "fixed HTTP request-intent bound")
        g.gate()
        g.counts["request_intents"] += 1
        identity = g.private("request", encoded({
            "api": "urllib.request.Request",
            "method": request.get_method(), "url": request.full_url,
            "headers": list(request.header_items())
        }))
        g.event("HTTP_REQUEST_INTENT", {
            "index": g.counts["request_intents"], "method": "HEAD",
            "location": safe_location(request.full_url), "private_original": identity
        })
        # The preserved intent is not a claim that a response or network write completed.
        g.gate()
        return request

    https_request = http_request

    def http_response(self, request, response):
        g = self.g
        g.counts["responses_observed"] += 1
        try:
            pairs = list(response.headers.raw_items())
            record = {
                "api": "urllib.response",
                "request_method": request.get_method(),
                "request_url": request.full_url,
                "response_url": response.geturl(),
                "status": response.status, "reason": str(response.reason),
                "headers": pairs
            }
            # No deadline or quota assertion occurs before this returned metadata is saved.
            identity = g.private("response", encoded(record))
            g.counts["responses_retained"] += 1
            g.event("HTTP_RESPONSE_RETAINED", {
                "index": g.counts["responses_observed"],
                "status": response.status,
                "location": safe_location(response.geturl()),
                "headers": public_headers(g, pairs),
                "private_original": identity
            })
            return response
        except BaseException:
            response.close()
            raise

    https_response = http_response

class NormalRedirects(HTTPRedirectHandler):
    def __init__(self, g):
        self.g = g

    def redirect_request(self, request, response, code, message, headers, newurl):
        g = self.g
        # APIRecords saved the full returned redirect headers before this admission gate.
        g.gate()
        require(g.counts["redirects_authorized"] < g.plan["network"]["max_normal_redirects"],
                "fixed normal redirect bound")
        approved(g, newurl)
        require(request.get_method() == "HEAD", "redirect preserves HEAD")
        request.timeout = min(g.plan["network"]["socket_seconds"], g.remaining())
        redirected = super().redirect_request(request, response, code, message, headers, newurl)
        if redirected is not None:
            redirected.method = "HEAD"
        require(redirected is not None and redirected.get_method() == "HEAD",
                "normal HEAD redirect only")
        g.counts["redirects_authorized"] += 1
        g.event("NORMAL_REDIRECT_ADMITTED", {
            "index": g.counts["redirects_authorized"], "status": code,
            "from": safe_location(request.full_url), "to": safe_location(newurl)
        })
        return redirected

def retain_available_error_body(g, error):
    cap = g.plan["network"]["body_error_prefix_cap"]
    raw = b""
    read_error = None
    complete_return = False
    try:
        g.gate()
        raw = error.read(cap + 1)
        require(type(raw) is bytes, "exact HTTP error-body bytes")
        complete_return = True
    except IncompleteRead as exc:
        raw = exc.partial
        require(type(raw) is bytes, "exact HTTP error-body partial bytes")
        read_error = error_projection(exc)
    except BaseException as exc:
        read_error = error_projection(exc)
    # A returned prefix is retained before its bound/status is interpreted.
    identity = g.private("error_body", raw)
    g.event("HTTP_ERROR_BODY_AVAILABLE_PREFIX", {
        "private_original": identity, "read_returned": complete_return,
        "read_error": read_error, "requested_bytes": cap + 1,
        "prefix_bytes": len(raw), "cap_exceeded": len(raw) > cap,
        "HEAD_response_body_may_be_unavailable_in_urllib": True,
        "full_wire_body_proved": False
    })

def run(g):
    approved(g, g.plan["origin_url"], first=True)
    require(g.counts["opener_calls_started"] == 0, "one official HEAD invocation")
    client = build_opener(ProxyHandler({}), APIRecords(g), NormalRedirects(g))
    request = Request(g.plan["origin_url"], method="HEAD", headers={
        "Accept-Encoding": "identity",
        "User-Agent": "hepta-official-origin-admission/1"
    })
    g.gate()
    g.event("OFFICIAL_HEAD_CALL_INTENT", {
        "origin": safe_location(g.plan["origin_url"]),
        "expected_bytes": g.plan["expected_model"]["bytes"],
        "automatic_retry": False, "GET_requests": 0
    })
    g.gate()
    g.counts["opener_calls_started"] += 1
    try:
        response = client.open(request, timeout=min(
            g.plan["network"]["socket_seconds"], g.remaining()))
    except HTTPError as exc:
        # Header API return was already captured by APIRecords. Never retry any HTTP error.
        try:
            retain_available_error_body(g, exc)
        finally:
            exc.close()
        raise
    try:
        # Complete HEAD API metadata is durable before status/identity assertions.
        g.counts["opener_normal_returns"] += 1
        approved(g, response.geturl())
        expected = g.plan["expected_model"]
        require(response.status == 200, "official HEAD status 200")
        lengths = response.headers.get_all("Content-Length", [])
        etags = response.headers.get_all("ETag", [])
        encodings = response.headers.get_all("Content-Encoding", [])
        ranges = response.headers.get_all("Accept-Ranges", [])
        require(lengths == [str(expected["bytes"])], "exact model extent")
        require(etags == [expected["strong_etag"]]
                and not etags[0].startswith("W/"), "exact strong model ETag")
        require(encodings in ([], ["identity"]), "identity content encoding")
        require(ranges == ["bytes"], "byte-range capability advertised")
        g.gate()
        return {
            "official_HEAD_authorized_and_identity_matched": True,
            "origin": safe_location(g.plan["origin_url"]),
            "endpoint": safe_location(response.geturl()),
            "expected_model": expected,
            "model_SHA_verified_by_HEAD": False,
            "download_authorized": False,
            "old_prefix_rehashed": False,
            "HEAD_api_response_originals_retained_privately": True,
            "GET_requests": 0, "automatic_retries": 0,
            "counts": dict(g.counts)
        }
    finally:
        response.close()
