"""Build the small comparison driver against the unmodified, locked workspace libraries."""
import json
from pathlib import Path
import subprocess
import sys

from sense_prepare import HERE,check,digest


def compile_driver(root,target):
    for name,sha in (("recursive.rs","8f5b71cbbc217d4b07a0d4797944eedf5d3c3bd3884cd6fbcb304a48318102fb"),
                     ("fixed.rs","f400db811f757422339f5800de2451a7250bc582726c70c617138461ea52ead2")):
        check(digest(root/"hepta-ndu"/"src"/name)==sha,"workspace source")
    check(not target.exists(),"new driver required")
    output = subprocess.check_output(["cargo","build","--locked","--offline","-p","codex-hepta-ndu",
                "--lib","--message-format=json-render-diagnostics","-j","2"],cwd=root)
    selected = {}
    libraries = ("codex_hepta_types","codex_hepta_ndu")
    for line in output.splitlines():
        entry = json.loads(line)
        name = entry.get("target",{}).get("name")
        if entry["reason"]=="compiler-artifact" and name in libraries:
            paths = [Path(f) for f in entry["filenames"] if f.endswith(".rlib")]
            check(len(paths)==1 and paths[0].is_file() and name not in selected,"library")
            selected[name] = paths[0]
    check(set(selected)==set(libraries),"crate linkage")
    command = ["rustc","--edition=2024","-Dwarnings","-C","overflow-checks=on",
               "-L","dependency="+str(selected[libraries[0]].parent)]
    for name in libraries:
        command.extend(["--extern",name+"="+str(selected[name])])
    subprocess.run([*command,HERE/"recursive_compare.rs","-o",target],cwd=root,check=True)


if __name__=="__main__":
    compile_driver(*[Path(x).resolve() for x in sys.argv[1:]])
