"""Bounded normal official-origin HTTP; API returns precede admission checks."""
import errno
from http.client import IncompleteRead, RemoteDisconnected
import re
import socket
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import (BaseHandler, HTTPRedirectHandler, ProxyHandler,
                            Request, build_opener)
from origin_io import encoded, error_projection, require, safe_location

class NetworkFault(Exception):
    def __init__(self, error, phase):
        super().__init__("classified network transport failure")
        self.original = error
        self.phase = phase

def transient(error):
    if type(error) is not NetworkFault:
        return False
    x = error.original
    if isinstance(x, HTTPError):
        return False
    if isinstance(x, URLError):
        x = x.reason
    if isinstance(x, HTTPError):
        return False
    if isinstance(x, (TimeoutError, ConnectionResetError, ConnectionAbortedError,
                      BrokenPipeError, IncompleteRead, RemoteDisconnected)):
        return True
    if type(x) is socket.gaierror:
        return type(x.errno) is int and x.errno == socket.EAI_AGAIN
    return isinstance(x, OSError) and x.errno in (
        errno.ETIMEDOUT, errno.ECONNRESET, errno.ECONNABORTED, errno.EPIPE)

def original_error(error):
    return error.original if type(error) is NetworkFault else error

class Context:
    def __init__(self, g, row, method, kind, index, attempt, *,
                 start=None, end=None, etag=None, cdn_path=None):
        self.g, self.row = g, row
        self.method, self.kind, self.index, self.attempt = method, kind, index, attempt
        m = g.plan["model"]
        self.origin = ("https://huggingface.co/" + m["repository"] + "/resolve/" +
                       m["revision"] + "/" + quote(row["rfilename"], safe="/"))
        self.cache_path = ("/api/resolve-cache/models/" + m["repository"] + "/" +
                           m["revision"] + "/" + quote(row["rfilename"], safe="/"))
        self.start, self.end = start, end
        self.etag, self.cdn_path = etag, cdn_path
        self.redirects = 0
        self.requests = 0
        self.local_error = False
        self.headers = {"Accept-Encoding": "identity",
                        "User-Agent": "hepta-fixed-origin-range/1"}
        if kind == "range":
            self.headers["Range"] = "bytes=%d-%d" % (start, end)
            self.headers["If-Range"] = etag

    def public(self):
        return {"asset": self.row["rfilename"], "kind": self.kind,
                "window": self.index, "attempt": self.attempt,
                "start": self.start, "end": self.end, "method": self.method}

def approved(ctx, url, *, initial=False):
    p = urlsplit(url)
    g = ctx.g
    require(type(url) is str and len(url) <= g.plan["network"]["max_URL_chars"],
            "bounded normal URL")
    require(p.scheme == "https" and p.hostname in g.plan["network"]["allowed_hosts"]
            and p.port in (None, 443) and p.username is None
            and p.password is None and not p.fragment, "frozen HTTPS authority")
    if initial:
        require(url == ctx.origin and not p.query, "exact fixed official revision origin")
    elif p.hostname == "huggingface.co":
        require((url == ctx.origin and not p.query) or p.path == ctx.cache_path,
                "same fixed-revision asset cache path")
    else:
        if ctx.cdn_path is not None:
            require(p.path == ctx.cdn_path, "exact admitted asset CDN path")
        else:
            prefix = "/xet-bridge-us/" + g.plan["model"]["repo_object_id"] + "/"
            require(p.path.startswith(prefix)
                    and re.fullmatch("[0-9a-f]{64}", p.path[len(prefix):]) is not None,
                    "same repository normal content CDN path")

def projected_headers(ctx, pairs):
    result = []
    for key, value in pairs:
        key = key.lower()
        if key not in ("content-length", "content-range", "etag",
                       "accept-ranges", "content-encoding"):
            continue
        safe = ((key == "content-length" and re.fullmatch("[0-9]{1,20}", value))
                or (key == "content-range" and re.fullmatch(
                    r"bytes [0-9]{1,20}-[0-9]{1,20}/[0-9]{1,20}", value))
                or (key in ("accept-ranges", "content-encoding")
                    and value in ("bytes", "identity"))
                or (key == "etag" and re.fullmatch('"[0-9a-f]{64}"', value)))
        from origin_io import digest
        result.append({"name": key, "value": value if safe else None,
                       "redacted": not bool(safe), "chars": len(value),
                       "sha256": digest(value.encode("utf8", "replace"))})
    return result

class APIRecords(BaseHandler):
    handler_order = 100

    def __init__(self, ctx):
        self.ctx = ctx

    def http_request(self, request):
        c, g = self.ctx, self.ctx.g
        try:
            approved(c, request.full_url, initial=c.requests == 0)
            require(request.get_method() == c.method, "fixed HTTP method")
            headers = {k.lower(): v for k, v in request.header_items()}
            require("authorization" not in headers and "cookie" not in headers,
                    "no credential or cookie headers")
            require(headers.get("accept-encoding") == "identity",
                    "identity representation requested")
            if c.kind == "range":
                require(headers.get("range") == c.headers["Range"]
                        and headers.get("if-range") == c.etag,
                        "range and strong If-Range preserved at every hop")
            require(c.requests < 1 + g.plan["network"]["max_redirects_per_open"],
                    "per-opener HTTP intent bound")
            g.reserve_http_intent()
            c.requests += 1
            retained = g.private("request", encoded({
                "api": "urllib.request.Request", "context": c.public(),
                "method": request.get_method(), "url": request.full_url,
                "headers": list(request.header_items())}))
            g.event("HTTP_REQUEST_INTENT", {
                **c.public(), "hop": c.requests,
                "location": safe_location(request.full_url), "private_original": retained})
            g.gate()
            return request
        except BaseException:
            c.local_error = True
            raise

    https_request = http_request

    def http_response(self, request, response):
        c, g = self.ctx, self.ctx.g
        g.increment("responses_observed")
        try:
            pairs = list(response.headers.raw_items())
            retained = g.private("response", encoded({
                "api": "urllib.response", "context": c.public(),
                "request_method": request.get_method(),
                "request_url": request.full_url, "response_url": response.geturl(),
                "status": response.status, "reason": str(response.reason),
                "headers": pairs}))
            g.increment("responses_retained")
            g.event("HTTP_RESPONSE_RETAINED", {
                **c.public(), "status": response.status,
                "location": safe_location(response.geturl()),
                "headers": projected_headers(c, pairs), "private_original": retained})
            # Complete returned API metadata is durable before any identity/status gate.
            approved(c, response.geturl())
            require(request.get_method() == c.method, "response method identity")
            if response.status in (301, 302, 303, 307, 308):
                # Preserve the bounded redirect body before the standard handler drains it.
                raw, body_error = b"", None
                try:
                    raw = response.read(g.plan["network"]["error_body_prefix_bytes"] + 1)
                except IncompleteRead as exc:
                    raw, body_error = exc.partial, exc
                except BaseException as exc:
                    body_error = exc
                require(type(raw) is bytes, "exact available redirect-body bytes")
                body_record = g.private("redirect_body", raw)
                g.event("REDIRECT_BODY_AVAILABLE_PREFIX", {
                    **c.public(), "status": response.status, "bytes": len(raw),
                    "private_original": body_record,
                    "error": error_projection(body_error) if body_error is not None else None,
                    "wire_body_completeness_proved": False})
                if body_error is not None:
                    raise body_error
                require(len(raw) <= g.plan["network"]["error_body_prefix_bytes"],
                        "bounded normal redirect body")
            return response
        except BaseException:
            c.local_error = True
            response.close()
            raise

    https_response = http_response

class NormalRedirects(HTTPRedirectHandler):
    def __init__(self, ctx):
        self.ctx = ctx

    def redirect_request(self, request, response, code, message, headers, newurl):
        c, g = self.ctx, self.ctx.g
        try:
            g.gate()
            require(c.redirects < g.plan["network"]["max_redirects_per_open"],
                    "normal redirect bound")
            approved(c, newurl)
            require(request.get_method() == c.method, "normal redirect source method")
            request.timeout = min(g.plan["network"]["socket_seconds"], g.remaining())
            new = super().redirect_request(request, response, code, message, headers, newurl)
            if new is not None:
                new.method = c.method
            require(new is not None and new.get_method() == c.method,
                    "method fixed before any redirect dispatch")
            c.redirects += 1
            g.increment("redirects_authorized")
            g.event("NORMAL_REDIRECT_ADMITTED", {
                **c.public(), "redirect": c.redirects, "status": code,
                "from": safe_location(request.full_url), "to": safe_location(newurl)})
            return new
        except BaseException:
            c.local_error = True
            raise

def retain_error_body(ctx, error):
    g = ctx.g
    raw = b""
    read_error = None
    returned = False
    try:
        raw = error.read(g.plan["network"]["error_body_prefix_bytes"] + 1)
        returned = True
    except IncompleteRead as exc:
        raw, read_error = exc.partial, error_projection(exc)
    except BaseException as exc:
        read_error = error_projection(exc)
    require(type(raw) is bytes, "exact available HTTP error-body bytes")
    saved = g.private("error_body", raw)
    g.event("HTTP_ERROR_BODY_AVAILABLE_PREFIX", {
        **ctx.public(), "private_original": saved, "read_returned": returned,
        "read_error": read_error, "available_bytes": len(raw),
        "cap_exceeded": len(raw) > g.plan["network"]["error_body_prefix_bytes"],
        "wire_body_completeness_proved": False})

def open_response(ctx):
    g = ctx.g
    approved(ctx, ctx.origin, initial=True)
    require(g.prefix_verified and g.prior_verified and g.pure_verified,
            "pure gate and all original asset bytes verified before any new network")
    g.gate()
    g.event("OPENER_CALL_INTENT", {**ctx.public(), "origin": safe_location(ctx.origin)})
    client = build_opener(ProxyHandler({}), APIRecords(ctx), NormalRedirects(ctx))
    request = Request(ctx.origin, method=ctx.method, headers=ctx.headers)
    timeout = min(g.plan["network"]["socket_seconds"], g.remaining())
    g.reserve_open(ctx.kind)
    try:
        response = client.open(request, timeout=timeout)
    except HTTPError as exc:
        # Authorization/HTTP failure is globally terminal. No new logical request follows.
        g.stop_new_requests("HTTP error", error_projection(exc))
        try:
            retain_error_body(ctx, exc)
        finally:
            exc.close()
        raise
    except (OSError, URLError, IncompleteRead, RemoteDisconnected) as exc:
        if ctx.local_error:
            raise
        raise NetworkFault(exc, "open") from exc
    g.increment("opener_normal_returns")
    return response

def validate_response(ctx, response):
    approved(ctx, response.geturl())
    lengths = response.headers.get_all("Content-Length", [])
    encodings = response.headers.get_all("Content-Encoding", [])
    require(encodings in ([], ["identity"]), "identity response encoding")
    if ctx.kind == "range":
        require(response.status == 206, "exact partial response status")
        require(lengths == [str(ctx.end - ctx.start + 1)],
                "exact requested range length")
        require(response.headers.get_all("Content-Range", []) ==
                ["bytes %d-%d/%d" % (ctx.start, ctx.end, ctx.row["size"])],
                "exact requested Content-Range and total")
        require(response.headers.get_all("ETag", []) == [ctx.etag],
                "unchanged strong ETag for every byte range")
    else:
        require(response.status == 200 and lengths == [str(ctx.row["size"])],
                "exact whole-asset status and extent")
    return response

def read_response(response, size):
    try:
        return response.read(size), None
    except IncompleteRead as exc:
        require(type(exc.partial) is bytes, "exact available network partial")
        return exc.partial, NetworkFault(exc, "read")
    except (OSError, URLError, RemoteDisconnected) as exc:
        raise NetworkFault(exc, "read") from exc

def head_asset(g, row):
    ctx = Context(g, row, "HEAD", "head", -1, 1)
    response = open_response(ctx)
    try:
        validate_response(ctx, response)
        etags = response.headers.get_all("ETag", [])
        require(len(etags) == 1 and re.fullmatch('"[0-9a-f]{64}"', etags[0]) is not None,
                "strong normal tokenizer ETag")
        require(response.headers.get_all("Accept-Ranges", []) == ["bytes"],
                "range capability advertised")
        path = urlsplit(response.geturl()).path
        require(urlsplit(response.geturl()).hostname == "us.aws.cdn.hf.co",
                "normal same-repository range CDN endpoint")
        answer = {"asset": row["rfilename"], "bytes": row["size"],
                  "etag": etags[0], "cdn_path": path,
                  "expected_sha256": row["lfs"]["sha256"]}
        g.put("TOKENIZER_HEAD_%s.json" % row["rfilename"].replace(".", "_"), answer)
        return answer
    finally:
        response.close()

def retry_decision(g, error, attempt):
    allowed = transient(error)
    with g.lock:
        permitted = (allowed and attempt < g.plan["network"]["max_attempts_per_window"]
                     and g.counts["transient_retry_decisions"] <
                         g.plan["network"]["max_transient_retry_decisions"]
                     and not g.stop_event.is_set() and time.monotonic() < g.deadline)
        g.event("TRANSIENT_RETRY_DECISION", {
            "attempt": attempt, "classified_transient": allowed,
            "authorized": permitted, "used_before": g.counts["transient_retry_decisions"],
            "error": error_projection(original_error(error))})
        if permitted:
            g.counts["transient_retry_decisions"] += 1
    if not permitted:
        return False
    delay = g.plan["network"]["backoff_seconds"][attempt - 1]
    g.gate()
    require(time.monotonic() + delay < g.deadline, "retry fits remaining deadline")
    # Wake immediately on any global fatal error; no replacement request is dispatched.
    g.stop_event.wait(delay)
    g.gate()
    return True
