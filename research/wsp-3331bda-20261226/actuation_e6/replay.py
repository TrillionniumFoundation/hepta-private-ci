"""Regenerate all five evidence files, keeping the original on-disk versions."""
from pathlib import Path
import json,subprocess,sys

HERE=Path(__file__).resolve().parent


def canonicalize(obj):
    if isinstance(obj,list):
        return [canonicalize(x) for x in obj]
    if isinstance(obj,dict):
        return {k:canonicalize(v) for k,v in obj.items()
                if k not in {"cpu_s","elapsed_s","direct_time_ns","gradient_time_ns"}}
    return obj


if __name__=="__main__":
    for src,out in (("assessment","results"),("dual_limit","dual_limit"),
                    ("transfer","transfer"),("sparse_testset","sparse"),("necessity","necessity")):
        script=HERE/(src+".py")
        actual=json.loads(subprocess.check_output([sys.executable,"-B",str(script)],cwd=HERE))
        expected=json.loads((HERE/(out+".json")).read_bytes())
        assert canonicalize(expected)==canonicalize(actual),out
        print(out,"replay OK",flush=True)
