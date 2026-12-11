"""Package the sealed FIFO optimization for a distinct synthetic GPU task."""
import ast
import base64
import gzip
import hashlib
import io
import json
from pathlib import Path
import tarfile

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "math_work/fast_age_queue"
sealed = json.loads((SOURCE / "UPLOAD_MANIFEST.json").read_text())
contents = {}
for name, expected in sealed["files"].items():
    data = (SOURCE / name).read_bytes()
    assert len(data) == expected["bytes"]
    assert hashlib.sha256(data).hexdigest() == expected["sha256"], name
    contents[name] = data
contents["qualify.py"] = (
    "import runpy,sys\n"
    "sys.argv=['qualify_cloud.py','--device','cuda','--profile']\n"
    "runpy.run_path('qualify_cloud.py',run_name='__main__')\n"
).encode()
stream = io.BytesIO()
manifest = {}
with tarfile.open(fileobj=stream, mode="w") as archive:
    for name, data in contents.items():
        manifest[name] = dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
        member = tarfile.TarInfo(name)
        member.size, member.mode, member.mtime = len(data), 0o600, 0
        archive.addfile(member, io.BytesIO(data))
tree = ast.parse((HERE.parent / "math_work/qvi_temporal_network/build_launcher.py").read_text())
template = next(ast.literal_eval(node.value) for node in tree.body if isinstance(node, ast.Assign)
                and any(isinstance(target, ast.Name) and target.id == "program" for target in node.targets))
replacements = {
    'base=pathlib.Path("/kaggle/working")': 'base=pathlib.Path.cwd()',
    'root=base/"hcsn_qvi_temporal_b851_v1"': 'root=base/"hcsn_fast_age_b851_v1"',
    '("qualify.py","train_pilot.py")': '("qualify.py",)',
    '3450.': '550.',
    'len(stages)==2': 'len(stages)==1',
    'HCSN_QVI_PILOT_B851.tar.gz': 'HCSN_FAST_AGE_B851.tar.gz',
    'arcname="qvi_temporal/"': 'arcname="fast_age/"',
}
for old, new in replacements.items():
    assert old in template, old
    template = template.replace(old, new)
package = base64.b64encode(gzip.compress(stream.getvalue(), compresslevel=9, mtime=0)).decode()
program = template.replace("PACKAGE_TOKEN", repr(package)).replace("MANIFEST_TOKEN", repr(manifest))
ast.parse(program)
(HERE / "fast_age_colab_launcher.py").write_text(program)
record = dict(files=manifest, launcher_bytes=len(program.encode()),
              launcher_sha256=hashlib.sha256(program.encode()).hexdigest(),
              scope="Independent synthetic-only finite-age optimization qualification and profile")
(HERE / "FAST_AGE_COLAB_SOURCE_MANIFEST.json").write_text(json.dumps(record, indent=2) + "\n")
print(json.dumps(record))
