"""Create the bounded self-contained provider submission with exact study input."""
import base64
import hashlib
import json
from pathlib import Path
import zlib

p=Path(__file__).resolve().parent
env=["PLAN.md","tasks.json","model_study.py","tools_table.py","model-pin.json","source/gapminder-health-income.csv","original-tokenizer-config.json"]
bundle={k:base64.b64encode((p/k).read_bytes()).decode() for k in env}
stream=base64.b64encode(zlib.compress(json.dumps(bundle,sort_keys=True).encode(),9)).decode()
(p/"cloud_source.py").write_text("SOURCE_BUNDLE = "+repr(stream)+"\n"+(p/"cloud_template.py").read_text())
frozen=env+["freeze.py","score_country.py","score_only.json","SENTINEL.json","cloud_template.py","make_campaign.py","cloud_source.py","source/provenance.json"]
checks={k:hashlib.sha256((p/k).read_bytes()).hexdigest() for k in sorted(frozen)}
(p/"FROZEN.json").write_text(json.dumps(checks,indent=2,sort_keys=True)+"\n")
print(json.dumps({k:checks[k] for k in ["PLAN.md","model_study.py","score_country.py","cloud_source.py"]}))
