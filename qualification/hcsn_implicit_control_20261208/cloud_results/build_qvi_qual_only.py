"""Package an independent cloud arithmetic qualification, with no training data.

The original Kaggle training request is reconciliation-required. This distinct
CPU Colab task performs only sealed operator/adjoint qualification and does not
resubmit or replace that training request.
"""
import ast
import base64
import gzip
import hashlib
import io
import json
from pathlib import Path
import tarfile

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "math_work/qvi_temporal_network"
FILES = ("neuron.py", "numpy_oracle.py", "qualify.py", "upstream/qvi_model.py")
manifest = {}
stream = io.BytesIO()
with tarfile.open(fileobj=stream, mode="w") as archive:
    for name in FILES:
        data = (SOURCE / name).read_bytes()
        manifest[name] = dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
        member = tarfile.TarInfo(name)
        member.size, member.mode, member.mtime = len(data), 0o600, 0
        archive.addfile(member, io.BytesIO(data))

tree = ast.parse((SOURCE / "build_launcher.py").read_text())
template = next(ast.literal_eval(node.value) for node in tree.body
                if isinstance(node, ast.Assign)
                and any(isinstance(target, ast.Name) and target.id == "program"
                        for target in node.targets))
template = template.replace('base=pathlib.Path("/kaggle/working")', 'base=pathlib.Path.cwd()')
template = template.replace('root=base/"hcsn_qvi_temporal_b851_v1"',
                            'root=base/"hcsn_qvi_cpu_qualification_b851_v1"')
template = template.replace('("qualify.py","train_pilot.py")', '("qualify.py",)')
template = template.replace('3450.', '450.')
template = template.replace('len(stages)==2', 'len(stages)==1')
template = template.replace('HCSN_QVI_PILOT_B851.tar.gz', 'HCSN_QVI_QUAL_B851.tar.gz')
package = base64.b64encode(gzip.compress(stream.getvalue(), compresslevel=9, mtime=0)).decode()
program = template.replace("PACKAGE_TOKEN", repr(package)).replace("MANIFEST_TOKEN", repr(manifest))
target = HERE / "qvi_qualification_colab_launcher.py"
target.write_text(program)
record = dict(purpose="Independent CPU operator/adjoint qualification only; no task training or data",
              files=manifest, launcher_bytes=len(program.encode()),
              launcher_sha256=hashlib.sha256(program.encode()).hexdigest())
(HERE / "QVI_QUAL_COLAB_SOURCE_MANIFEST.json").write_text(json.dumps(record, indent=2)+"\n")
print(json.dumps(record))
