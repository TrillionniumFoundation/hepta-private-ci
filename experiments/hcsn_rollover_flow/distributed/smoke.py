"""Compare shifted propagation to unshifted binary128 without task data."""
import json
from pathlib import Path
import subprocess
import tempfile

from implicit.cell import TABLE


def check():
    with tempfile.TemporaryDirectory() as tmp:
        exe=Path(tmp)/"stable"
        subprocess.run(["g++","-std=c++17","-O3","-ffp-contract=off","-fopenmp",
                        str(Path(__file__).with_name("stable.cpp")),"-o",str(exe)],check=True)
        result=json.loads(subprocess.run([exe,"--smoke"],input=TABLE.tobytes(),
                                         stdout=subprocess.PIPE,check=True).stdout)
    assert result["ok"] and result["chains"]==3 and result["stations_per_branch"]==13
    assert result["fallback_count"]==0 and result["zero_output"]==0
    print(json.dumps(result))


if __name__=="__main__":
    assert __debug__
    check()
