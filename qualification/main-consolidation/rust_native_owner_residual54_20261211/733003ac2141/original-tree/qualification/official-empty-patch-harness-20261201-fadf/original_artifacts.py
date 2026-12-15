"""One bounded read of each fixed original artifact, without forwarding tokens."""
import hashlib
import json
import os
from pathlib import Path
import signal
import time
import urllib.error
import urllib.parse
import urllib.request

from host_commands import failure, require, save_json

API = "https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/actions/artifacts/"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        return None


class OriginalArtifacts:
    def __init__(self, directory, deadline):
        self.directory = Path(directory)
        self.directory.mkdir(mode=0o700)
        self.deadline = deadline
        self.charged = 0
        self.records = []
        self.opener = urllib.request.build_opener(NoRedirect)

    def request(self, url, name, maximum, authenticated=False):
        remaining = self.deadline-time.monotonic()
        require(remaining > 0 and self.charged+maximum+1 <= 115*1024**2, "fixed artifact network budget")
        require(urllib.parse.urlsplit(url).scheme == "https", "HTTPS original artifact only")
        headers = {"Accept-Encoding":"identity", "User-Agent":"hepta-fixed-empty-baseline"}
        if authenticated:
            require(url.startswith(API), "token only to fixed repository API")
            headers.update(Authorization="Bearer "+os.environ["GITHUB_TOKEN"], Accept="application/vnd.github+json")
        index = len(self.records)
        record = {"name":name,"host":urllib.parse.urlsplit(url).hostname,"authenticated":authenticated,
                  "attempt":1,"network_started":False,"reserved_body_bytes":maximum+1,"state":"INTENT"}
        save_json(self.directory/f"{index:02d}.intent.json",record)
        self.records.append(record)
        self.charged += maximum+1
        total = 0
        digest = hashlib.sha256()
        began = time.monotonic_ns()
        response = None
        path = self.directory/(name+".body")
        previous = signal.getsignal(signal.SIGALRM)
        timer_owned = False
        def timed_out(signum, frame):
            raise TimeoutError("original artifact whole-stage deadline")
        def describe(error):
            diagnostic = failure(error)
            query = urllib.parse.urlsplit(url).query
            for key in ["error","traceback_prefix"]:
                for secret in [url,query] if query else []:
                    diagnostic[key] = diagnostic[key].replace(secret,"[redacted temporary download URL]")
            diagnostic["diagnostic_url_redaction"] = bool(query)
            return diagnostic
        try:
            require(signal.getitimer(signal.ITIMER_REAL)==(0.0,0.0),
                    "artifact reader requires an unoccupied timer; supervisor alarm is in a separate process")
            signal.signal(signal.SIGALRM,timed_out)
            timer_owned = True
            signal.setitimer(signal.ITIMER_REAL,remaining)
            record["caller_timer_inactive_verified"] = True
            request = urllib.request.Request(url,headers=headers)
            record["network_started"] = True
            try:
                response = self.opener.open(request,timeout=min(30,remaining))
            except urllib.error.HTTPError as error:
                response = error
            record["status"] = response.status
            # Redirect bodies have their own small bound; their destination is never logged.
            allowance = min(maximum,16384) if response.status != 200 else maximum
            with path.open("xb") as handle:
                while total <= allowance:
                    require(time.monotonic() < self.deadline,"original artifact deadline")
                    block = response.read(min(65536,allowance+1-total))
                    if not block:
                        break
                    handle.write(block)
                    handle.flush()
                    digest.update(block)
                    total += len(block)
            require(total <= allowance,"original artifact response bound")
            self.charged -= maximum+1-total
            record["state"] = "COMPLETE_RESPONSE"
            return response.status, response.headers.get("Location"), path
        except BaseException as error:
            record.update(state="FAILED_OR_UNKNOWN",**describe(error))
            raise
        finally:
            if timer_owned:
                signal.setitimer(signal.ITIMER_REAL,0)
                signal.signal(signal.SIGALRM,previous)
            close_error = None
            if response is not None:
                try:
                    response.close()
                except BaseException as error:
                    close_error = error
                    record.update(state="CLOSE_FAILED_OR_UNKNOWN",close_error=describe(error))
            record.update(bytes=total,sha256=digest.hexdigest(),wall_ns=time.monotonic_ns()-began,
                          global_charged_bytes=self.charged)
            save_json(self.directory/f"{index:02d}.receipt.json",record)
            if close_error is not None:
                raise RuntimeError("original response close failed") from close_error

    def read(self, name, pin):
        status, _, meta_path = self.request(API+str(pin["id"]),name+"-metadata",16384,True)
        require(status == 200,"actual original artifact metadata response")
        metadata = json.loads(meta_path.read_bytes())
        require(metadata["id"] == pin["id"] and metadata["size_in_bytes"] == pin["bytes"]
                and metadata.get("digest") == "sha256:"+pin["sha256"]
                and metadata["expired"] is False,"fixed original artifact metadata")
        status, location, _ = self.request(API+str(pin["id"])+"/zip",name+"-redirect",16384,True)
        require(status in (301,302,303,307,308) and location,"normal original artifact redirect")
        for index in range(3):
            status, next_location, path = self.request(location,name+"-download-"+str(index),pin["bytes"])
            if status == 200:
                record = self.records[-1]
                require(record["bytes"] == pin["bytes"] and record["sha256"] == pin["sha256"],
                        "complete original artifact bytes")
                return path
            require(status in (301,302,303,307,308) and next_location,"original artifact read failed; no retry")
            location = urllib.parse.urljoin(location,next_location)
        raise RuntimeError("original artifact redirect bound")
