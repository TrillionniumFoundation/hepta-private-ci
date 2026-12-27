import hashlib, json, sys, time
_started = time.monotonic()
_code = 1
try:
    _raw = sys.stdin.buffer.read(1048577)
    if len(_raw) > 1048576 or hashlib.sha256(_raw).hexdigest() != "ae780809e78c81f2aaed8de473beec9ba5a434f4e0fba57825d498e8e6d61e7e":
        raise RuntimeError("exact_stdin_payload_pin")
    _payload = json.loads(_raw.decode("utf-8"))
    _row = next(x for x in _payload["sources"] if x["path"] == "materialize_native.py")
    _source = _row["content"].encode("utf-8")
    if len(_source) != _row["bytes"] or hashlib.sha256(_source).hexdigest() != _row["sha256"]:
        raise RuntimeError("materializer_source_pin")
    _namespace = {"__name__": "__verified_stdin_materializer__"}
    exec(compile(_source, "<verified-stdin:materialize_native.py>", "exec", dont_inherit=True), _namespace)
    _code = _namespace["materialize"](_payload, _started, hashlib.sha256(_raw).hexdigest())
except BaseException as _error:
    print(json.dumps({"schema":"hepta.hia.k256-native-bootstrap-failure.v1","passed":False,
                      "first_error":{"type":type(_error).__name__,"message":str(_error)[:2000]},
                      "elapsed_seconds":time.monotonic()-_started,
                      "preserved_prefix_root":"/home/qian/.cache/ndu-hia-k256-native-readout-282018-v1"},
                     sort_keys=True), flush=True)
raise SystemExit(_code)
