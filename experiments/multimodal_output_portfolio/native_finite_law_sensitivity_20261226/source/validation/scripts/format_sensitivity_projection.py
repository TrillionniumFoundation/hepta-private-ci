import importlib.util
import pathlib
import sys
root=pathlib.Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("repo_format",root/"format.py")
module=importlib.util.module_from_spec(spec)
sys.modules[spec.name]=module
spec.loader.exec_module(module)
paths=["codex-rs/sensitivity-check/src/covariance.rs","codex-rs/sensitivity-check/src/finite_law_sensitivity.rs","codex-rs/sensitivity-check/src/finite_law_sensitivity_tests.rs","codex-rs/sensitivity-check/src/lib.rs"]
for group in module.scoped_formatter_groups(paths,check=False):
 result=module.run_formatter_group(group)
 print(result.output,end="")
 if result.returncode: raise SystemExit(result.returncode)
