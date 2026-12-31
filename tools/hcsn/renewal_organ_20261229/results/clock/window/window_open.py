"""Use byte-pinned upstream modules in an isolated import tree."""
from pathlib import Path
import importlib.util as spec,hashlib
FILES={"window_network.py":["free_boundary_renewal_network_20261230_r2/model.py","7abc3efaac89f36c60213bca7476bba758da236fd7b7f0e56c5957ed8772150f"],"first_reset.py":["first_passage_reset_20261230_r2/model.py","1790ab7b763d6b97ac48148719cec9d4676778426faf08633a7da7a736f93715"],"refractory39.py":["first_passage_refractory_20261230_r2/model.py","5a7d3854c794e1d3b4ddfd019d57afd00213c09e14475ece782276a49bd904b8"],"window_kernel.py":["calibrated_operator_r11_20261031/numerics/kernel.py","1a7fb9480bca8fd127241b2488834bc682626f817469f8a69e07097f74adf4b6"]}
def mount(src,d):
    for name,(path,pin)in FILES.items():
        f=d/path
        f.parent.mkdir(parents=True,exist_ok=True)
        b=(src/name).read_bytes()
        if hashlib.sha256(b).hexdigest()!=pin:raise ValueError('corpus')
        f.open('xb').write(b)
    s=spec.spec_from_file_location('actual_window',d/FILES['window_network.py'][0])
    m=spec.module_from_spec(s);s.loader.exec_module(m)
    return m
