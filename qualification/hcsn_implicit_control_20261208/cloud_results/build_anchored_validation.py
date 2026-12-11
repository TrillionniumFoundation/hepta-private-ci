"""Freeze the paired, validation-only anchored SG experiment for Colab CPU."""
import ast
import base64
import gzip
import hashlib
import io
import json
from pathlib import Path
import tarfile

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "repo_audit/training_failure/anchored_model"
qualification = json.loads((SOURCE / "qualification/RESULT.json").read_text())
if qualification["success"] is not True:
    raise RuntimeError("Anchor coordinates must qualify before packaging")
manifest = {}
stream = io.BytesIO()
with tarfile.open(fileobj=stream, mode="w") as archive:
    for name, expected in qualification["source_sha256"].items():
        data = (SOURCE / name).read_bytes()
        actual = hashlib.sha256(data).hexdigest()
        if actual != expected:
            raise RuntimeError("Qualified source identity changed: " + name)
        manifest[name] = dict(bytes=len(data), sha256=actual)
        member = tarfile.TarInfo(name)
        member.size, member.mode, member.mtime = len(data), 0o600, 0
        archive.addfile(member, io.BytesIO(data))

tree = ast.parse((HERE.parent / "math_work/qvi_temporal_network/build_launcher.py").read_text())
template = next(ast.literal_eval(node.value) for node in tree.body
                if isinstance(node, ast.Assign)
                and any(isinstance(target, ast.Name) and target.id == "program"
                        for target in node.targets))
template = template.replace('base=pathlib.Path("/kaggle/working")', 'base=pathlib.Path.cwd()')
template = template.replace('root=base/"hcsn_qvi_temporal_b851_v1"',
                            'root=base/"hcsn_anchored_validation_b851_v1"')
template = template.replace('("qualify.py","train_pilot.py")', '("qualify.py","train_validation.py")')
template = template.replace('3450.', '550.')
template = template.replace('HCSN_QVI_PILOT_B851.tar.gz', 'HCSN_ANCHORED_B851.tar.gz')
template = template.replace('arcname="qvi_temporal/"', 'arcname="anchored_validation/"')
package = base64.b64encode(gzip.compress(stream.getvalue(), compresslevel=9, mtime=0)).decode()
program = template.replace("PACKAGE_TOKEN", repr(package)).replace("MANIFEST_TOKEN", repr(manifest))
target = HERE / "anchored_validation_colab_launcher.py"
target.write_text(program)
record = dict(purpose="Paired original/anchor coordinates x live/frozen fields, train/validation only",
              files=manifest, qualification_sha256=hashlib.sha256((SOURCE / "qualification/RESULT.json").read_bytes()).hexdigest(),
              launcher_bytes=len(program.encode()), launcher_sha256=hashlib.sha256(program.encode()).hexdigest())
(HERE / "ANCHORED_COLAB_SOURCE_MANIFEST.json").write_text(json.dumps(record, indent=2)+"\n")
print(json.dumps(dict(bytes=record["launcher_bytes"],sha256=record["launcher_sha256"],files=len(manifest))))
