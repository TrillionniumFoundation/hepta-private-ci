from pathlib import Path
import subprocess,json
root=Path("/var/tmp/hepta-rsi-1596-recovery/head-codec-db82")
print(json.dumps({"head":subprocess.check_output(["git","rev-parse","HEAD"],cwd=root,text=True).strip(),"status":subprocess.check_output(["git","status","--porcelain"],cwd=root,text=True),"instructions":subprocess.check_output(["git","ls-files","*AGENTS.md"],cwd=root,text=True),"just_test_recipe":subprocess.check_output(["rg","-n","-A","6","^test","justfile"],cwd=root/"codex-rs",text=True)}))
