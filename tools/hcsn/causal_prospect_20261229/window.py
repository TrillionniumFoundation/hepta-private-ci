"""Read-only normalization for the 2026-12-29 prospective push panel.

No imports or default invocation issue a request. Call evaluate() for an
offline snapshot or pass an explicit JSON GET adapter to collect(). Keep
only projected metadata. The publication deadline and scoring are external.
"""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlencode

HERE = Path(__file__).resolve().parent
START = "2026-12-29T09:00:00Z"
END = "2026-12-30T09:00:00Z"
CUTOFF = "2026-12-30T15:00:00Z"
CREATED = START + "..2026-12-30T08:59:59Z"  # REST range is inclusive, UTC seconds
PAGE_SIZE = 50
LIMIT = 1000
HISTORY_SHA256 = "1caf7b9f54ba95d4e3218bdb7f0574743c0031b030735b5633f6e2bde6777bdb"
DESIGN_SHA256 = "0edce795d11ddf271f87c48b08743176939a9509984af8ffb2f5c25fdfb69ecc"
NONBINARY = {"action_required", "cancelled", "neutral", "skipped", "stale", "timed_out", "startup_failure"}
BINARY = {"success": 0, "failure": 1}
INCOMPLETE = {"queued", "in_progress", "pending", "requested", "waiting"}


def _load(name, digest):
    b = (HERE / name).read_bytes()
    if hashlib.sha256(b).hexdigest() != digest:
        raise ValueError("changed historical source")
    return json.loads(b)


_ids = {r["repo"]: r["repository_id"] for r in _load("history_design.json", DESIGN_SHA256)["repositories"]}
_sources = {r["repo"]: (r["branch"], r["workflow"]) for r in _load("history.json", HISTORY_SHA256)}


class _Invalid(Exception):
    pass


def _need(condition, reason):
    if not condition:
        raise _Invalid(reason)


def _integer(v):
    return type(v) is int and 0 < v <= (1 << 53) - 1


def _timestamp(s):
    _need(isinstance(s, str) and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", s), "time_uncertain")
    try:
        datetime.fromisoformat(s)
    except ValueError:
        raise _Invalid("time_uncertain")
    return s


def _identity(source):
    repo, branch, workflow = (source[k] for k in ("repo", "branch", "workflow"))
    if _sources.get(repo) != (branch, workflow) or not _integer(workflow):
        raise ValueError("source outside the frozen panel")
    return dict(repo=repo, branch=branch, workflow=workflow)


def page_url(source, page=1):
    s = _identity(source)
    if not _integer(page) or page > LIMIT // PAGE_SIZE:
        raise ValueError("invalid page")
    params = urlencode(dict(branch=s["branch"], event="push", created=CREATED, per_page=PAGE_SIZE, page=page))
    return f"https://api.github.com/repos/{s['repo']}/actions/workflows/{s['workflow']}/runs?{params}"


def attempt_url(source, run_id):
    if not _integer(run_id):
        raise ValueError("invalid run ID")
    return f"https://api.github.com/repos/{_identity(source)['repo']}/actions/runs/{run_id}/attempts/1"


def _row(item, source, asof):
    _need(isinstance(item, dict) and not item.get("error"), "interface_error")
    repository = item.get("repository", {})
    repo = source["repo"]
    _need(isinstance(repository, dict) and str(repository.get("id")) == _ids[repo]
          and repository.get("full_name") == repo and item.get("head_branch") == source["branch"]
          and item.get("event") == "push" and item.get("workflow_id") == source["workflow"], "wrong_source")
    _need(all(_integer(item.get(k)) for k in ("id", "run_number", "run_attempt", "workflow_id"))
          and isinstance(item.get("head_sha"), str) and re.fullmatch("[a-f0-9]{40}", item["head_sha"]), "invalid_identity")
    created, updated = _timestamp(item.get("created_at")), _timestamp(item.get("updated_at"))
    _need(START <= created < END, "outside_window")
    _need(created <= updated <= asof, "time_uncertain")
    return dict(run_id=item["id"], run_number=item["run_number"], sha=item["head_sha"],
                created_at=created, updated_at=updated, attempt=item["run_attempt"])


def _stable_identity(row):
    return {k: row[k] for k in ("run_id", "run_number", "sha", "created_at")}


def _page_count(page):
    _need(isinstance(page, dict) and not page.get("error") and "message" not in page, "interface_error")
    total = page.get("total_count")
    _need(type(total) is int and total >= 0, "missing_count")
    _need(total < LIMIT, "search_cap")
    return max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)


def _ordered(source, pages, asof):
    _need(isinstance(pages, list) and pages, "incomplete_pages")
    expected = _page_count(pages[0])
    _need(len(pages) == expected, "incomplete_pages")
    total = pages[0]["total_count"]
    found, numbers = {}, set()
    for n, page in enumerate(pages, 1):
        _page_count(page)
        _need(page["total_count"] == total, "count_changed")
        _need(_integer(page.get("page")) and page["page"] == n, "incomplete_pages")
        items = page.get("workflow_runs")
        _need(isinstance(items, list) and len(items) == min(PAGE_SIZE, total - (n - 1) * PAGE_SIZE),
              "incomplete_pages")
        for item in items:
            row = _row(item, source, asof)
            _need(row["run_id"] not in found and row["run_number"] not in numbers, "duplicated_run")
            found[row["run_id"]] = (row, item)
            numbers.add(row["run_number"])
    _need(len(found) == total, "incomplete_pages")
    return sorted(found.values(), key=lambda x: (x[0]["created_at"], x[0]["run_id"]))


def evaluate(source, pages, observed_at, attempts=None, prior=None):
    """Consume ordered {page,total_count,workflow_runs} pages, optional {id:attempt1}.

    Supply the last snapshot as prior to detect disappearing or changed records.
    The only status with a binary label is observed. Never score interim results
    as a completed prospective evaluation.
    """
    src = _identity(source)
    out = dict(**src, observed_at=None, interim=True, status="unknown", reason=None,
               y=None, run=None, skipped=[], seen=[], need_attempt=None)
    try:
        asof = _timestamp(observed_at)
        out.update(observed_at=asof, interim=asof < CUTOFF)
        _need(asof >= START, "not_started")
        if prior is not None:
            _need(all(prior.get(k) == v for k, v in src.items()) and
                  _timestamp(prior.get("observed_at")) <= asof, "invalid_prior")
            out["seen"] = [_stable_identity(r) for r in prior["seen"]]
        ordered = _ordered(src, pages, asof)
        seen = [_stable_identity(row) for row, _ in ordered]
        by_id = {r["run_id"]: r for r in seen}
        for previous in out["seen"]:
            _need(previous["run_id"] in by_id, "previous_run_missing")
            _need(previous == by_id[previous["run_id"]], "previous_identity_changed")
        out["seen"] = seen
        old_facts = {}
        if prior:
            old_facts = {r["run_id"]: r for r in prior["skipped"]}
            if prior.get("status") == "observed":
                old_facts[prior["run"]["run_id"]] = prior["run"]
        for row, item in ordered:
            rid = row["run_id"]
            if row["attempt"] != 1:
                initial = (attempts or {}).get(rid, (attempts or {}).get(str(rid)))
                if initial is None:
                    out["need_attempt"] = rid
                    raise _Invalid("attempt_unavailable")
                _need(isinstance(initial, dict) and not initial.get("error"), "attempt_unavailable")
                first = _row(initial, src, asof)
                _need(first["attempt"] == 1 and _stable_identity(first) == _stable_identity(row)
                      and first["updated_at"] <= row["updated_at"], "attempt_mismatch")
                row, item = first, initial
            _need(row["updated_at"] < CUTOFF, "late_or_uncertain_completion")
            status, conclusion = item.get("status"), item.get("conclusion")
            if status in INCOMPLETE and conclusion is None:
                _need(rid not in old_facts, "previous_fact_changed")
                out.update(run=dict(**row, status=status, conclusion=None))
                if asof >= CUTOFF:
                    raise _Invalid("incomplete_at_cutoff")
                out.update(status="pending", reason="earlier_run_incomplete")
                return out
            _need(status == "completed" and (conclusion in BINARY or conclusion in NONBINARY),
                  "indeterminate_conclusion")
            fact = dict(**row, status=status, conclusion=conclusion)
            _need(rid not in old_facts or old_facts[rid] == fact, "previous_fact_changed")
            if conclusion in NONBINARY:
                out["skipped"].append(fact)
                continue
            if prior and prior.get("status") == "observed":
                _need(prior.get("run") == fact, "first_result_changed")
            out.update(status="observed", reason="first_binary", y=BINARY[conclusion], run=fact)
            return out
        out.update(status="pending" if asof < END else "empty",
                   reason="only_nonbinary" if ordered else "no_visible_runs")
    except _Invalid as err:
        out["reason"] = str(err)
    except (TypeError, KeyError, AttributeError, ValueError):
        out["reason"] = "malformed_response"
    return out


def _utc():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def collect(source, get_json, prior=None):
    """Explicit GET adapter. No requests before START. Return only audited facts."""
    src = _identity(source)
    if _utc() < START:
        return evaluate(src, [], _utc(), prior=prior)
    pages, attempts = [], {}
    try:
        count = 1
        while len(pages) < count:
            page = len(pages) + 1
            data = get_json(page_url(src, page))
            if page == 1:
                count = _page_count(data)
            pages.append(dict(page=page, total_count=data["total_count"], workflow_runs=data["workflow_runs"]))
    except _Invalid as err:
        out = evaluate(src, [], _utc(), prior=prior)
        out["reason"] = str(err)
        return out
    except Exception:
        out = evaluate(src, [], _utc(), prior=prior)
        out["reason"] = "interface_error"
        return out
    while True:
        result = evaluate(src, pages, _utc(), attempts=attempts, prior=prior)
        run_id = result.get("need_attempt")
        if run_id is None or run_id in attempts:
            return result
        try:
            attempts[run_id] = get_json(attempt_url(src, run_id))
        except Exception:
            return result
