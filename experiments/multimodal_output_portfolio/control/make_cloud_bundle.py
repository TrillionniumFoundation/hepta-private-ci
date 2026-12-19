"""Package plain reference sources for an isolated CPU cloud job."""

import argparse
import base64
from hashlib import sha256
import json
from pathlib import Path


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    names = ["finite_benchmark.py", "finite_control.py", "portfolio_qp.py",
             "test_finite_control.py", "test_portfolio_qp.py"]
    files = {name: (root / name).read_text() for name in names}
    payload = base64.b64encode(json.dumps(files, sort_keys=True).encode()).decode()
    source = (
        "import base64,json,runpy,tempfile,sys,unittest\n"
        "from pathlib import Path\n"
        f"FILES=json.loads(base64.b64decode({payload!r}))\n"
        'with tempfile.TemporaryDirectory(prefix="hepta-output-control-") as directory:\n'
        " root=Path(directory)\n"
        " for name,content in FILES.items(): (root/name).write_text(content)\n"
        " sys.path.insert(0,str(root))\n"
        ' suite=unittest.defaultTestLoader.discover(str(root),pattern="test_*.py")\n'
        " checked=unittest.TextTestRunner(verbosity=2).run(suite)\n"
        ' if not checked.wasSuccessful(): raise RuntimeError("reference checks failed")\n'
        ' runpy.run_path(str(root/"finite_benchmark.py"),run_name="__main__")\n'
    ).encode()
    Path(args.output).write_bytes(source)
    print(json.dumps({"bytes": len(source), "sha256": sha256(source).hexdigest(),
                      "artifact": "finite_results.json", "accelerator": "cpu",
                      "source_files": names}))
