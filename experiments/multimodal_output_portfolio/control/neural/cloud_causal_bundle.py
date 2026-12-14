import concurrent.futures, hashlib, json, runpy, sys, tempfile, time, urllib.request, zipfile
from pathlib import Path
expected = [{'name': 'result.json', 'bytes': 802287, 'sha256': '4b2f011a81c2ce97ea4d1166ef5abd73a5bca0abe3f6ecde8d2358051c5f2138', 'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/940ecfcb618c3d57f5a4bd9b3e4123d378221d0c/experiments/multimodal_output_portfolio/control/neural/results/original/result.json'}, {'name': 'artifact-manifest.json', 'bytes': 2155, 'sha256': '520ddcf4982d881eb9daa7b4fe6543830904ceb999d02b050e004acf12536c1d', 'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/940ecfcb618c3d57f5a4bd9b3e4123d378221d0c/experiments/multimodal_output_portfolio/control/neural/results/original/artifact-manifest.json'}, {'name': 'frozen_source.py', 'bytes': 19981, 'sha256': '9ba7ff07db3a3666290b8911b6668cfae8aa93f387ed11ffc2ae860af7ec7804', 'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/940ecfcb618c3d57f5a4bd9b3e4123d378221d0c/experiments/multimodal_output_portfolio/control/neural/run_neural_portfolio.py'}, {'name': 'refit_causal_controller.py', 'bytes': 21152, 'sha256': '3dd126ff60f7c09fc305081667a3afda51970f18ae490c99935729e4f64c05e7', 'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/940ecfcb618c3d57f5a4bd9b3e4123d378221d0c/experiments/multimodal_output_portfolio/control/neural/refit_causal_controller.py'}, {'name': 'checkpoint_11_hepta.pt', 'bytes': 70618, 'sha256': 'daeaba3919a1938c0be07641df658f9683d93100925991538b9a310681aa5874', 'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/940ecfcb618c3d57f5a4bd9b3e4123d378221d0c/experiments/multimodal_output_portfolio/control/neural/results/original/checkpoint_11_hepta.pt'}, {'name': 'checkpoint_11_ordinary.pt', 'bytes': 70865, 'sha256': 'c192c92ac13c5605736159a2b8619f96837c1c9b3f43b6b026cb404d03d3cdd0', 'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/940ecfcb618c3d57f5a4bd9b3e4123d378221d0c/experiments/multimodal_output_portfolio/control/neural/results/original/checkpoint_11_ordinary.pt'}, {'name': 'checkpoint_23_hepta.pt', 'bytes': 70618, 'sha256': 'aa68846b518e702014c1855fa423fc081e2a6868a356826dfe6f3972d17ce0b6', 'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/940ecfcb618c3d57f5a4bd9b3e4123d378221d0c/experiments/multimodal_output_portfolio/control/neural/results/original/checkpoint_23_hepta.pt'}, {'name': 'checkpoint_23_ordinary.pt', 'bytes': 70865, 'sha256': '0405ba053efaa62e0d6ab21bea0c17a8e1a6609af5c35f6f30525e24023d9fc7', 'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/940ecfcb618c3d57f5a4bd9b3e4123d378221d0c/experiments/multimodal_output_portfolio/control/neural/results/original/checkpoint_23_ordinary.pt'}, {'name': 'checkpoint_37_hepta.pt', 'bytes': 70618, 'sha256': '381519c922678d522da27b6da4dc7931ce7a66dc7246395b6a9869f694978706', 'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/940ecfcb618c3d57f5a4bd9b3e4123d378221d0c/experiments/multimodal_output_portfolio/control/neural/results/original/checkpoint_37_hepta.pt'}, {'name': 'checkpoint_37_ordinary.pt', 'bytes': 70865, 'sha256': '286155be9a79c5eb907631de7fdbb853b91146d1a90e1734ef7e8d66235b65f7', 'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/940ecfcb618c3d57f5a4bd9b3e4123d378221d0c/experiments/multimodal_output_portfolio/control/neural/results/original/checkpoint_37_ordinary.pt'}]
transport = {"schema":"hepta-public-pinned-input-v1", "commit":"940ecfcb618c3d57f5a4bd9b3e4123d378221d0c", "authenticated":False, "inputs":expected, "all_file_bytes_verified":False}
started = time.monotonic()
with tempfile.TemporaryDirectory(prefix="hepta-causal-pinned-") as temporary:
    root = Path(temporary)
    try:
        def fetch(row):
            request = urllib.request.Request(row["url"], headers={"User-Agent":"Hepta-frozen-research-input/1.0"})
            with urllib.request.urlopen(request, timeout=20) as response:
                data = response.read(row["bytes"]+1)
                assert response.status == 200
            assert len(data) == row["bytes"]
            assert hashlib.sha256(data).hexdigest() == row["sha256"]
            (root / row["name"]).write_bytes(data)
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(fetch, expected))
        transport["all_file_bytes_verified"] = True
        transport["download_seconds"] = time.monotonic()-started
        base_source = root / "frozen_source.py"
        frozen_refit = root / "refit_causal_controller.py"
        sys.argv = [str(frozen_refit), "--base-source", str(base_source), "--base-results", str(root), "--output", "causal-results", "--request-id", "ndu-neural-portfolio-causal-20261213-v4", "--device", "cuda", "--max-seconds", "540"]
        runpy.run_path(str(frozen_refit), run_name="__main__")
    except BaseException as error:
        transport["termination_type"] = type(error).__name__
        if isinstance(error, SystemExit): transport["source_exit_code"] = error.code
        else: transport["error"] = str(error)
        raise
    finally:
        transport["wrapper_elapsed_seconds"] = time.monotonic()-started
        with zipfile.ZipFile("causal_artifacts.zip", "w", zipfile.ZIP_DEFLATED) as z:
            output = Path("causal-results")
            if output.exists():
                for p in sorted(output.rglob("*")):
                    if p.is_file(): z.write(p, p.relative_to(output))
            for original, frozen in (("frozen_source.py","frozen_base_source.py"),("refit_causal_controller.py","frozen_refit_source.py")):
                if (root/original).exists(): z.write(root/original, frozen)
            z.writestr("input_provenance.json", json.dumps(transport,sort_keys=True,indent=2)+"\n")
