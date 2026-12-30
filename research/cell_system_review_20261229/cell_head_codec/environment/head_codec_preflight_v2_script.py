from pathlib import Path
import subprocess,json
root=Path("/var/tmp/hepta-rsi-1596-recovery/head-codec-db82")
def out(args):
 return subprocess.check_output(args,cwd=root,text=True)
data={"head":out(["git","rev-parse","HEAD"]).strip(),"status":out(["git","status","--porcelain"]),"instructions":out(["git","ls-files","*AGENTS.md"]),"justfiles":out(["git","ls-files","*justfile","*Justfile"])}
data["root_test_recipe"]=subprocess.run(["rg","-n","-A","6","^test",str(root/"justfile")],capture_output=True,text=True).stdout
print(json.dumps(data))
