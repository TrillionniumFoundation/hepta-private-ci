"""One HEAD plus one exact GET per frozen capture; never retry or redirect."""
import http.client
import ssl
import time
import urllib.error
import urllib.request
from b07_contract import (URL, ARCHIVE_BYTES, ETAG, LAST_MODIFIED, LIMITS, check)
from b07_io import error_record

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, file, code, message, headers, new_url):
        return None

class BoundedFetcher:
    def __init__(self, store, deadline):
        self.store, self.deadline = store, deadline
        self.opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}), NoRedirect(),
            urllib.request.HTTPSHandler(context=ssl.create_default_context()))
        self.records = []
        self.open_attempts = self.get_attempts = 0
        self.body_bytes = self.header_text_bytes = 0

    def remaining(self):
        value = self.deadline - time.monotonic()
        check(value > 0, "internal acquisition wall deadline")
        return value

    def _headers(self, response, row, prefix):
        pairs = list(response.headers.raw_items())
        rendered = "".join(str(k) + ": " + str(v) + "\r\n" for k, v in pairs).encode("latin-1")
        self.header_text_bytes += len(rendered)
        row["rendered_response_header_bytes"] = len(rendered)
        # A rejected oversize header is represented by its size and bounded prefix.
        record = {"status": response.code, "resolved_url": response.geturl(),
                  "rendered_bytes": len(rendered),
                  "rendered_prefix": rendered[:LIMITS["header_text_bytes_per_response"]].decode("latin-1"),
                  "complete": len(rendered) <= LIMITS["header_text_bytes_per_response"]}
        self.store.json(prefix + ".response_headers.json", record)
        check(len(rendered) <= LIMITS["header_text_bytes_per_response"], "response header-text cap")
        check(self.body_bytes + self.header_text_bytes <= LIMITS["all_response_body_and_header_bytes"],
              "aggregate application response cap")
        check(response.geturl() == URL, "redirect or changed archive URL")
        return response.headers

    def _one(self, headers, name, optional=False):
        values = headers.get_all(name, [])
        check(len(values) == (0 if optional and not values else 1), "unique header: " + name)
        return None if not values else values[0].strip()

    def _validate(self, response, row, headers, group):
        method = row["method"]
        check(response.code == (200 if method == "HEAD" else 206), "required HTTP status")
        check(self._one(headers, "ETag") == ETAG, "archive ETag changed")
        check(self._one(headers, "Last-Modified") == LAST_MODIFIED, "archive modification identity changed")
        encoding = self._one(headers, "Content-Encoding", optional=True)
        check(encoding in (None, "identity"), "response content encoding")
        check(self._one(headers, "Transfer-Encoding", optional=True) is None,
              "fixed Content-Length response required")
        length = self._one(headers, "Content-Length")
        check(length is not None and length.isascii() and length.isdigit(), "decimal Content-Length")
        if method == "HEAD":
            check(int(length) == ARCHIVE_BYTES, "archive length changed")
            check(self._one(headers, "Accept-Ranges").lower() == "bytes", "byte Range support")
            check(self._one(headers, "Content-Range", optional=True) is None, "HEAD has no partial body")
        else:
            expected = "bytes %d-%d/%d" % (group["start"], group["end"], ARCHIVE_BYTES)
            check(self._one(headers, "Content-Range") == expected, "exact Content-Range")
            check(int(length) == group["body_bytes"], "Range Content-Length")
        row["headers_verified"] = True

    def _append(self, output, chunk, row):
        check(type(chunk) is bytes, "HTTP read returned bytes")
        self.body_bytes += len(chunk)
        row["application_body_bytes_read"] += len(chunk)
        check(row["application_body_bytes_read"] + row["rendered_response_header_bytes"]
              <= LIMITS["response_body_and_header_bytes"], "single response cap")
        check(self.body_bytes + self.header_text_bytes <= LIMITS["all_response_body_and_header_bytes"],
              "aggregate application response cap")
        output.write(chunk)

    def fetch(self, group=None):
        method = "HEAD" if group is None else "GET"
        index = len(self.records)
        check((method == "HEAD" and index == 0) or
              (method == "GET" and 1 <= index <= 30), "fixed request order")
        prefix = "http/%02d" % index
        headers = {"Accept-Encoding": "identity", "User-Agent": "hepta-b07-fixed-acquisition-v1",
                   "If-Match": ETAG}
        if group is not None:
            headers["Range"] = "bytes=%d-%d" % (group["start"], group["end"])
        row = {"index": index, "method": method, "url": URL,
               "capture_id": None if group is None else group["capture_id"],
               "request_headers": headers, "open_attempted": False, "status": None,
               "headers_verified": False, "application_body_bytes_read": 0,
               "rendered_response_header_bytes": 0, "response_body_complete": False,
               "raw_file": None, "primary_error": None, "secondary_errors": []}
        self.records.append(row)
        response, output_record, primary, primary_tb = None, None, None, None
        secondary = []
        started = time.monotonic()
        try:
            self.store.json(prefix + ".request.json", dict(row))
            check(self.open_attempts < LIMITS["http_attempts"], "logical HTTP attempt cap")
            if group is not None:
                check(self.get_attempts < LIMITS["get_attempts"], "GET attempt cap")
                self.get_attempts += 1
            timeout = min(LIMITS["socket_timeout_seconds"], self.remaining())
            request = urllib.request.Request(URL, headers=headers, method=method)
            self.open_attempts += 1
            row["open_attempted"] = True
            try:
                response = self.opener.open(request, timeout=timeout)
            except urllib.error.HTTPError as error:
                # Retain status/headers, but never consume an error or redirect body.
                response = error
            row["status"] = response.code
            received_headers = self._headers(response, row, prefix)
            self._validate(response, row, received_headers, group)
            if group is None:
                row["response_body_complete"] = True  # HEAD intentionally has no body read.
            else:
                relative = "raw_transport/%02d_%s.range" % (index, group["capture_id"])
                row["raw_file"] = relative
                with self.store.open(relative, LIMITS["response_body_and_header_bytes"]) as output:
                    output_record = output.record
                    while row["application_body_bytes_read"] <= group["body_bytes"]:
                        self.remaining()
                        maximum = min(65536, group["body_bytes"] + 1 - row["application_body_bytes_read"])
                        try:
                            chunk = response.read(maximum)
                        except http.client.IncompleteRead as error:
                            original_tb = error.__traceback__
                            if error.partial:
                                try:
                                    self._append(output, error.partial, row)
                                except BaseException as retention_error:
                                    secondary.append(retention_error)
                            raise error.with_traceback(original_tb)
                        if not chunk:
                            break
                        self._append(output, chunk, row)
                    check(row["application_body_bytes_read"] == group["body_bytes"],
                          "truncated or overlong Range body")
                    row["response_body_complete"] = True
        except BaseException as error:
            primary, primary_tb = error, error.__traceback__
            row["primary_error"] = error_record(error)
        finally:
            if response is not None:
                try:
                    response.close()
                except BaseException as error:
                    secondary.append(error)
            if output_record is not None:
                row["raw_identity"] = dict(output_record)
            row["elapsed_seconds"] = time.monotonic() - started
            for error in secondary:
                row["secondary_errors"].append(error_record(error))
            row["passed"] = primary is None and not secondary and row["response_body_complete"]
            try:
                self.store.json(prefix + ".outcome.json", row)
            except BaseException as error:
                secondary.append(error)
                row["secondary_errors"].append(error_record(error))
                row["passed"] = False
        if primary is not None:
            raise primary.with_traceback(primary_tb)
        if secondary:
            raise secondary[0]
        return row

    def summary(self):
        return {"logical_open_attempts": self.open_attempts, "get_attempts": self.get_attempts,
                "application_body_bytes_read": self.body_bytes,
                "rendered_response_header_bytes": self.header_text_bytes,
                "application_body_plus_rendered_headers": self.body_bytes + self.header_text_bytes,
                "wire_bytes_including_TLS_unknown": True, "automatic_retries": 0,
                "automatic_redirect_followups": 0, "error_response_body_read": False}
