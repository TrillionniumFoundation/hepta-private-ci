"""Build one source-pinned GPU qualification, preserving the previous budgets."""
import ast
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = HERE/"polynomial_gpu_pool_qualification.py"
BASE_SHA = "404d5d62f5d0962ed49cb9e97e47f733aea8fa93f08b5fb72f90fd713f834e01"
PINNED = {
    "tools/hcsn/native_contact_20261213/tensor_kernel.py": "46299907b5e98541b8763048ef8c10fcb6e50cbe32c8e4f6444c1ba9ddc3b8d3",
    "research/hcsn_free_boundary_20261214/polynomial_contact.py": "954db98baf29a9ff55e0297561a6c0c0f5ec5f875e5f1e224f4fa9f305cc9693",
    "research/hcsn_free_boundary_20261214/vectorized_contact.py": "c8b41ad4c42366e898b40e7bab86765a6d7c9a8a7d1288d4053502d0da0f31b8",
    "research/hcsn_free_boundary_20261214/recall_benchmark.py": "68d92961b63e277afa47e4253e247b6a9ae8ccb4d178eea0f6d0d2a90c49a74c",
    "research/hcsn_free_boundary_20261214/recall_protocol.json": "947a06f919174ee79ceb760f7901fcc4a1b5eb03b8ce8ff14c59762de3078ffc",
    "research/hcsn_free_boundary_20261214/log_margin_transport.py": "cf1a2563d3ccfa6970cf3d3d3fbfe1d3ba3eec104fb40adba6a56e387b3516aa",
    "research/hcsn_free_boundary_20261214/verify_log_margin_transport.py": "6fd113dc6893ab8be13d79612b26b26cfe4647afeba96ee294817f514ab573a1",
    "research/hcsn_free_boundary_20261214/LOG_MARGIN_PROTOCOL_ZH.md": "b71545f1b616abfb093ea3a99c05273f9cfdaa6881b799bdfc0decda509b973a",
}

HELPERS = r'''
def json_safe(value):
    if isinstance(value, float) and not math.isfinite(value):
        return {"nonfinite_float": repr(value)}
    if isinstance(value, dict):
        return {key: json_safe(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [json_safe(item) for item in value]
    return value


def transport_cpu(root, report):
    relative = "research/hcsn_free_boundary_20261214"
    destination = root/relative/"log_margin_transport_v1.json"
    argv = [sys.executable, str(root/relative/"verify_log_margin_transport.py"),
            "--output", str(destination)]
    started = time.monotonic()
    try:
        done = subprocess.run(argv, cwd=root, capture_output=True, timeout=45)
        exit_code, stdout, stderr, timed_out = done.returncode, done.stdout, done.stderr, False
    except subprocess.TimeoutExpired as error:
        exit_code, stdout, stderr, timed_out = None, error.stdout or b"", error.stderr or b"", True
    pathlib.Path("log_margin_transport.stdout.txt").write_bytes(stdout)
    pathlib.Path("log_margin_transport.stderr.txt").write_bytes(stderr)
    record = {"device": "cpu", "script_unmodified": True, "exit_code": exit_code,
              "timed_out": timed_out, "elapsed_seconds": time.monotonic()-started,
              "stdout_bytes": len(stdout), "stdout_sha256": hashlib.sha256(stdout).hexdigest(),
              "stderr_bytes": len(stderr), "stderr_sha256": hashlib.sha256(stderr).hexdigest(),
              "new_gpu_claim": False, "global_trajectory_certificate": False}
    if destination.is_file():
        payload = destination.read_bytes()
        pathlib.Path("log_margin_transport_v1.json").write_bytes(payload)
        record.update(result_bytes=len(payload), result_sha256=hashlib.sha256(payload).hexdigest())
        try:
            value = json.loads(payload)
            record.update(result_status=value.get("status"), runtime=value.get("runtime"))
        except ValueError:
            record["result_parse_error"] = True
    record["passed"] = exit_code == 0 and record.get("result_status") == "pass"
    report["cpu_transport"] = record


def publish_bundle(report):
    output = pathlib.Path(OUTPUT_NAME)
    if output.exists() or pathlib.Path(BUNDLE_NAME).exists():
        raise FileExistsError("fresh artifact names required")
    output.write_text(json.dumps(json_safe(report), sort_keys=True, indent=2, allow_nan=False)+"\n")
    names = [OUTPUT_NAME, "log_margin_transport_v1.json",
             "log_margin_transport.stdout.txt", "log_margin_transport.stderr.txt"]
    with zipfile.ZipFile(BUNDLE_NAME, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in names:
            path = pathlib.Path(name)
            if path.is_file():
                entry = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                entry.compress_type = zipfile.ZIP_DEFLATED
                archive.writestr(entry, path.read_bytes())
    print(json.dumps({"request_id": REQUEST_ID, "passed": report["passed"],
                      "artifact": BUNDLE_NAME,
                      "artifact_sha256": hashlib.sha256(pathlib.Path(BUNDLE_NAME).read_bytes()).hexdigest(),
                      "result_sha256": hashlib.sha256(output.read_bytes()).hexdigest()}))
'''

PREFLIGHT = '''        transport_cpu(root, report)
        # Small independent CPU matrix; no tuning, optimizer or altered budgets.
        for degree, cpu_margins in ((16, [-.08, 0., 1e-8, .08]),
                                    (32, [-.1, 0., 1e-8, .3])):
            cp = torch.stack((low, (low+high)/2, high))
            cm = torch.tensor(cpu_margins)
            cq = torch.cat((cp[:, None, :].expand(-1, len(cm), -1),
                            cm[None, :, None].expand(len(cp), -1, -1)), -1).reshape(-1, 9)
            cv0, cj0 = value_jac(old.contact_values, cq)
            cv1, cj1 = value_jac(lambda q: new.contact_values(q, degree), cq)
            ce = (cv1-cv0).abs().amax(0)
            cje = float(((cj1-cj0).abs()/(1+cj0.abs())).max())
            shared = new.channels(new.prepare(cp, degree), cm[:, None].expand(-1, len(cp)))
            scalar = new.channels(new.prepare(cp[1], degree), torch.tensor(0.))
            append("cpu_preflight_degree_"+str(degree),
                   bool(ce[0] <= limits["boundary_absolute"] and
                        (ce[1:] <= limits["other_values_absolute"]).all()) and
                   cje <= limits["jacobian_scaled"] and
                   list(shared.shape) == [len(cm), len(cp), 4] and list(scalar.shape) == [4],
                   device="cpu", rows=len(cq), max_absolute_value_errors=ce.tolist(),
                   max_scaled_jacobian_error=cje, shared_shape=list(shared.shape), scalar_shape=list(scalar.shape))
        try:
            new.contact_values(cq.float(), 32)
            append("cpu_fp32_profile_still_rejected", False)
        except ValueError:
            append("cpu_fp32_profile_still_rejected", True)
'''


def main():
    original = BASE.read_text()
    assert hashlib.sha256(original.encode()).hexdigest() == BASE_SHA
    tree = ast.parse(original)
    assignments = {ast.unparse(n.targets[0]): ast.literal_eval(n.value)
                   for n in tree.body if isinstance(n, ast.Assign)}
    body = ast.get_source_segment(original, next(n for n in tree.body
                                                if isinstance(n, ast.FunctionDef) and n.name == "main"))

    def replace(old, new):
        nonlocal body
        assert body.count(old) == 1, old[:100]
        body = body.replace(old, new)

    replace('"schema": "hcsn-polynomial-cuda-qualification-v1"',
            '"schema": "hcsn-vectorized-cuda-qualification-v1"')
    replace('        new = module("polynomial_contact", "research/hcsn_free_boundary_20261214/polynomial_contact.py")',
            '        polynomial = module("polynomial_contact", "research/hcsn_free_boundary_20261214/polynomial_contact.py")\n'
            '        new = module("vectorized_contact", "research/hcsn_free_boundary_20261214/vectorized_contact.py")')
    replace('        limits = PROTOCOL["thresholds"]\n', '        limits = PROTOCOL["thresholds"]\n'+PREFLIGHT)
    replace('        # Benchmark helper: balanced cyclic variant order; no cached preparation.',
            '        # Same deterministic cyclic interleaving; no cached preparation.\n'
            '        # Six rounds are not complete counterbalancing for four/five variants.')
    replace('        def setup_call(parameters, degree):\n            with torch.no_grad():\n                return old._model(parameters) if degree is None else new.prepare(parameters, degree)',
            '        def setup_call(parameters, degree, variant="vectorized"):\n'
            '            implementation = polynomial if variant == "polynomial" else new\n'
            '            with torch.no_grad():\n'
            '                return old._model(parameters) if degree is None else implementation.prepare(parameters, degree)')
    replace('            variants = {"original":lambda p=p:setup_call(p,None),\n                        "polynomial_16":lambda p=p:setup_call(p,16),\n                        "polynomial_32":lambda p=p:setup_call(p,32)}',
            '            variants = {"original":lambda p=p:setup_call(p,None),\n'
            '                        "polynomial_16":lambda p=p:setup_call(p,16,"polynomial"),\n'
            '                        "polynomial_32":lambda p=p:setup_call(p,32,"polynomial"),\n'
            '                        "vectorized_16":lambda p=p:setup_call(p,16),\n'
            '                        "vectorized_32":lambda p=p:setup_call(p,32)}')
    replace('        def contact_call(points, degree, backward):\n            fn = old.contact_values if degree is None else lambda q:new.contact_values(q,degree)',
            '        def contact_call(points, degree, backward, variant="vectorized"):\n'
            '            implementation = polynomial if variant == "polynomial" else new\n'
            '            fn = old.contact_values if degree is None else lambda q:implementation.contact_values(q,degree)')
    replace('                    variants={"original":lambda q=q,b=backward:contact_call(q,None,b),\n                              "polynomial_"+str(degree):lambda q=q,d=degree,b=backward:contact_call(q,d,b)}',
            '                    variants={"original":lambda q=q,b=backward:contact_call(q,None,b),\n'
            '                              "polynomial_"+str(degree):lambda q=q,d=degree,b=backward:contact_call(q,d,b,"polynomial"),\n'
            '                              "vectorized_"+str(degree):lambda q=q,d=degree,b=backward:contact_call(q,d,b)}\n'
            '                    if degree == 16:\n'
            '                        variants["vectorized_32"] = lambda q=q,b=backward:contact_call(q,32,b)')
    replace('        def recurrent_call(degree, backward):\n            recall.contact = old if degree is None else SimpleNamespace(LOWER=old.LOWER,UPPER=old.UPPER,\n                _model=lambda p:new.prepare(p,degree),_channels=new.channels)',
            '        def recurrent_call(degree, backward, variant="vectorized"):\n'
            '            implementation = polynomial if variant == "polynomial" else new\n'
            '            recall.contact = old if degree is None else SimpleNamespace(LOWER=old.LOWER,UPPER=old.UPPER,\n'
            '                _model=lambda p:implementation.prepare(p,degree),_channels=implementation.channels)')
    replace('            variants={"original":lambda b=backward:recurrent_call(None,b),\n                      "polynomial_16":lambda b=backward:recurrent_call(16,b),\n                      "polynomial_32":lambda b=backward:recurrent_call(32,b)}',
            '            variants={"original":lambda b=backward:recurrent_call(None,b),\n'
            '                      "polynomial_16":lambda b=backward:recurrent_call(16,b,"polynomial"),\n'
            '                      "polynomial_32":lambda b=backward:recurrent_call(32,b,"polynomial"),\n'
            '                      "vectorized_16":lambda b=backward:recurrent_call(16,b),\n'
            '                      "vectorized_32":lambda b=backward:recurrent_call(32,b)}')
    replace('        report["passed"] = all(c["passed"] for c in report["checks"])',
            '        report["gpu_qualification_passed"] = all(c["passed"] for c in report["checks"] if not c["name"].startswith("cpu_"))\n'
            '        report["passed"] = all(c["passed"] for c in report["checks"]) and report["cpu_transport"]["passed"]')
    replace('    output = pathlib.Path(OUTPUT_NAME)\n    output.write_text(json.dumps(report,sort_keys=True,indent=2,allow_nan=False)+"\\n",encoding="utf-8")\n    print(json.dumps({"request_id":REQUEST_ID,"passed":report["passed"],"artifact":OUTPUT_NAME,\n                      "artifact_sha256":hashlib.sha256(output.read_bytes()).hexdigest()}))',
            '    publish_bundle(report)')
    protocol = dict(assignments["PROTOCOL"])
    protocol.update(version="hcsn-vectorized-cuda-v1", baseline_harness_sha256=BASE_SHA,
                    candidate_frozen_sha256=PINNED["research/hcsn_free_boundary_20261214/vectorized_contact.py"],
                    cpu_preflight="12 points per degree plus scalar/shared broadcasting and FP32 rejection; same thresholds",
                    cpu_transport="unmodified frozen verifier, 45 second subprocess cap; separate CPU receipt",
                    wider_domain_baseline="degree16 is never evaluated outside [-.08,.08]; polynomial32 is used on the wider degree32 domain",
                    variant_order="cyclic rotation, same three warmups and six timed repetitions; not complete counterbalancing for four/five variants")
    sources = {}
    for name, expected in PINNED.items():
        payload = (ROOT/name).read_bytes()
        assert hashlib.sha256(payload).hexdigest() == expected, name
        sources[name] = {"sha256": expected, "text": payload.decode()}
    imports = "\n".join(ast.get_source_segment(original, n) for n in tree.body
                        if isinstance(n, (ast.Import, ast.ImportFrom)))
    header = imports+"\nimport math\nimport subprocess\nimport zipfile\n"
    header += 'REQUEST_ID = "hcsn-vectorized-contact-gpu-20261214-v1"\n'
    header += 'OUTPUT_NAME = "vectorized_gpu_result.json"\nBUNDLE_NAME = "vectorized_gpu_bundle.zip"\n'
    header += "SOURCES = "+repr(sources)+"\nPROTOCOL = "+repr(protocol)+"\n"
    result = header+HELPERS+"\n"+body+'\n\nif __name__ == "__main__":\n    main()\n'
    ast.parse(result)
    path = HERE/"vectorized_gpu_qualification.py"
    if path.exists():
        assert path.read_text() == result, "frozen harness already differs"
    else:
        path.write_text(result)
    frozen = {"schema": "hcsn-vectorized-gpu-frozen-source-v1", "request_id": "hcsn-vectorized-contact-gpu-20261214-v1",
              "harness_sha256": hashlib.sha256(result.encode()).hexdigest(), "harness_bytes": len(result.encode()),
              "sources": PINNED, "protocol": protocol, "science_executed_at_freeze": False}
    freeze_path = HERE/"vectorized_gpu_protocol_v1.json"
    encoded = json.dumps(frozen, indent=2, allow_nan=False)+"\n"
    if freeze_path.exists():
        assert freeze_path.read_text() == encoded
    else:
        freeze_path.write_text(encoded)
    print(json.dumps({"path": str(path), "bytes": len(result.encode()),
                      "sha256": frozen["harness_sha256"], "dependencies": len(sources)}, indent=2))


if __name__ == "__main__":
    main()
