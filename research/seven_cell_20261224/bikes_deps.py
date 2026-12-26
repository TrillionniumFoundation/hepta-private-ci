"""Export the five numerical methods from V4 without any study admission or data."""
import io
from pathlib import Path
import sys
import tarfile
from types import SimpleNamespace

from room_data import check,digest,encode
from site_data import HERE,read
from site_native import keep

ARCHIVE = "842152b89dc9393cd3bb448c99d04cea7f9f5c2948981e219c0ca852de1d2cb6"
WHEEL = "b788bae3fa010cbffb4cfb7b8ba2a3f0daa6072a8506da6164c779fe9cf3e05a"


def export(archive,folder):
    buf = archive.read_bytes()
    check(digest(buf)==ARCHIVE,"V4 source")
    folder.mkdir()
    pins = {}
    with tarfile.open(fileobj=io.BytesIO(buf)) as z:
        for name in ["core/exact_learning.py","core/fixed_schedule.py","baseline/baseline_common.py",
                     "baseline/box_lsq.py","baseline/reverse_mode.py"]:
            raw = z.extractfile("references/"+name).read()
            file = folder/Path(name).name
            keep(file,raw)
            pins[file.name] = digest(raw)
    return dict(pins=pins,archive=ARCHIVE,autograd=WHEEL)


def ready(ref,wheel):
    checked = read(HERE/"bikes_deps.json")
    ref,wheel = Path(ref).resolve(),Path(wheel).resolve()
    check(digest(wheel.read_bytes())==WHEEL==checked["autograd"],"AD library")
    for k,v in checked["pins"].items():
        check(digest((ref/k).read_bytes())==v,"V4 reference")
    sys.path[:0] = [str(ref),str(wheel)]
    import numpy
    import scipy
    import autograd
    import autograd.numpy as anp
    import exact_learning
    import fixed_schedule
    import baseline_common
    import reverse_mode
    import box_lsq
    from scipy.optimize import lsq_linear
    check(numpy.__version__=="2.3.5" and scipy.__version__=="1.16.3" and
          str(autograd.__file__).startswith(str(wheel)+"/"),"numerical dependencies")
    for mod in (exact_learning,fixed_schedule,baseline_common,reverse_mode,box_lsq):
        check(Path(mod.__file__).resolve().parent==ref,"source identity")
    return SimpleNamespace(numpy=numpy,lsq_linear=lsq_linear,autograd=autograd,autograd_numpy=anp,
                            schedule=fixed_schedule,exact=exact_learning,baseline=baseline_common,
                            reverse=reverse_mode,box=box_lsq)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(export(*map(Path,sys.argv[1:]))))
