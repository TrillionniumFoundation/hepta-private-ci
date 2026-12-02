"""Zero-scientific-work source, runtime and synthetic arithmetic qualification."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import sys
import time
import traceback
import execution_io as runio
import inputs as inp
import program_controls
import synthetic_controls


def main():
    root = Path(sys.argv[1]).resolve()
    out = root / "preflight_v1"
    out.mkdir(mode=0o700,exist_ok=False)
    protocol = inp.loads((root / "PROTOCOL.json").read_bytes())
    captured = {}
    results = {}
    error = None
    started = time.monotonic()
    try:
        _,captured = runio.source_capture(root,out)
        runio.runtime_check(protocol)
        for name,module in (("arithmetic",synthetic_controls),("program",program_controls)):
            stream = io.StringIO()
            with redirect_stdout(stream):
                module.main()
            results[name] = json.loads(stream.getvalue())
            assert results[name]["pass"] and results[name]["solver_calls"] == results[name]["model_calls"] == 0
            inp.write_json(out / (name.upper()+"_CONTROLS.json"),results[name])
        runio.runtime_check(protocol)
    except BaseException as exception:
        error = repr(exception)
        inp.write_json(out / "ERROR.json",{"error":error,"traceback":traceback.format_exc()})
    changes = runio.source_changes(root,out,captured)
    receipt = {"schema":"hepta.row11-q147.preflight.v1","pass":error is None and not changes,
        "source_changes":changes,"error":error,"synthetic_controls":results,
        "wall_seconds":time.monotonic()-started,"scientific_solver_calls":0,
        "model_calls":0,"private_world_or_weight_reads":0}
    inp.write_json(out / "RESULT.json",receipt)
    runio.final_manifest(out)
    print(json.dumps(receipt))
    return 0 if receipt["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
