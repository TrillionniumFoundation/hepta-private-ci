"""Narrow network-only retry classification and normal HEAD endpoint reuse."""
import errno
import time
from http.client import IncompleteRead,RemoteDisconnected
from urllib.error import HTTPError,URLError
from urllib.parse import urlsplit
from urllib.request import Request,ProxyHandler,build_opener
from recovery_common import Redirects,public_location,error_record

class NetworkFault(Exception):
    def __init__(self,original,phase):
        super().__init__("classified network operation failed")
        self.original=original
        self.phase=phase

def original_error(error):
    return error.original if type(error) is NetworkFault else error

def transient(g,error):
    if (type(error) is not NetworkFault or getattr(g,"termination_requested",False)
        or time.monotonic()>=g.deadline):return False
    exc=error.original
    if isinstance(exc,HTTPError):return False
    if isinstance(exc,URLError):exc=exc.reason
    if isinstance(exc,HTTPError):return False
    if isinstance(exc,(TimeoutError,ConnectionResetError,ConnectionAbortedError,BrokenPipeError,
                       IncompleteRead,RemoteDisconnected)):return True
    return isinstance(exc,OSError) and exc.errno in (errno.ETIMEDOUT,errno.ECONNRESET,errno.ECONNABORTED,errno.EPIPE)

def endpoint_identity(url,g,canonical_origin=False):
    u=urlsplit(url)
    if (u.scheme!="https" or u.hostname not in g.plan["network"]["normal_redirect_hosts"]
        or u.port not in (None,443) or u.username is not None or u.password is not None or u.fragment):
        raise ValueError("approved exact HTTPS endpoint")
    if canonical_origin and (u.query or u.hostname not in g.plan["network"]["initial_hosts"]):
        raise ValueError("exact root-bound public origin")
    return public_location(url)

def open_response(g,url,method,headers,tag,retain_headers,*,canonical_origin=False):
    endpoint_identity(url,g,canonical_origin)
    g.gate()
    client=build_opener(ProxyHandler({}),Redirects(g))
    request=Request(url,method=method,headers={"Accept-Encoding":"identity",
        "User-Agent":"hepta-fixed-assets-range/3",**headers})
    attr="range_head_requests" if method=="HEAD" else "range_get_requests"
    cap=g.plan["range"]["max_head_requests" if method=="HEAD" else "max_get_requests"][g.role]
    count=getattr(g,attr,0)
    if count>=cap:raise ValueError("fixed range request attempt cap")
    g.gate()
    setattr(g,attr,count+1)
    try:
        return client.open(request,timeout=max(.001,min(g.plan["range"]["socket_seconds"],
            g.deadline-time.monotonic())))
    except HTTPError as exc:
        # HTTP errors never become a retryable NetworkFault.
        try:retain_headers(g,exc,tag+"_HTTP_ERROR")
        finally:exc.close()
        raise
    except (OSError,URLError,IncompleteRead,RemoteDisconnected) as exc:
        raise NetworkFault(exc,"open") from exc

def read_response(response,n):
    try:return response.read(n),None
    except IncompleteRead as exc:
        # Expose and retain the actual partial returned by the standard library.
        if type(exc.partial) is not bytes:raise
        return exc.partial,NetworkFault(exc,"read")
    except (OSError,URLError,RemoteDisconnected) as exc:
        raise NetworkFault(exc,"read") from exc

def permit_retry(g,error,attempt,kind):
    allowed=transient(g,error)
    used=getattr(g,"range_transient_retries",0)
    cap=g.plan["range"]["max_transient_retries"][g.role]
    limit=g.plan["range"]["max_attempts_per_head" if kind=="head" else "max_attempts_per_window"]
    decision=allowed and attempt<limit and used<cap
    g.event("range_retry_decision",{"kind":kind,"attempt":attempt,"allowed_class":allowed,
        "retry_authorized":decision,"retries_before":used,"retry_cap":cap,
        "error":error_record(original_error(error))})
    if not decision:return False
    # This increment is an authorized retry decision, not an asserted HTTP dispatch.
    g.range_transient_retries=used+1
    delay=g.plan["range"]["retry_backoff_seconds"][attempt-1]
    g.gate()
    if time.monotonic()+delay>=g.deadline:return False
    time.sleep(delay)
    g.gate()
    return True
