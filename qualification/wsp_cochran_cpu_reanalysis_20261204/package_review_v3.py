"""Arrange immutable evidence by purpose without changing scientific payloads."""
import hashlib
import io
import json
from pathlib import Path
import tarfile
import zipfile


SOURCE = Path(__file__).resolve().parent
OUTPUT = Path('/tmp/root30796_cochran_review_v3')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False)+'\n').encode()


def main():
    original = (SOURCE/'COCHRAN_CPU_REANALYSIS_V2.zip').read_bytes()
    if sha(original) != 'e600c1d23e7c3624453956391e4b7b489f357618ea14009125421b130e6d2036':
        raise ValueError('original aggregate archive identity')
    OUTPUT.mkdir(exist_ok=False)
    assets = OUTPUT/'evidence'
    assets.mkdir()
    with zipfile.ZipFile(io.BytesIO(original)) as archive:
        payloads = {name:archive.read(name) for name in archive.namelist()}
    separate = {
        'wsp-check-prereg-v1.0.zip':'evidence/official_code.zip',
        'cpu_reanalysis_v1/SAMPLE_MARKS.jsonl.gz':'evidence/sample_marks.jsonl.gz',
    }
    entries = []
    for old, new in separate.items():
        raw = payloads[old]
        (OUTPUT/new).write_bytes(raw)
        entries.append({'path':new,'bytes':len(raw),'sha256':sha(raw),'original_path':old})
    with tarfile.open(assets/'audit_records.tar.xz', 'w:xz', preset=9) as archive:
        for name, raw in sorted(payloads.items()):
            if name in separate:
                continue
            info = tarfile.TarInfo(name)
            info.size, info.mode, info.mtime = len(raw), 0o644, 0
            archive.addfile(info, io.BytesIO(raw))
    raw = (assets/'audit_records.tar.xz').read_bytes()
    entries.append({'path':'evidence/audit_records.tar.xz','bytes':len(raw),'sha256':sha(raw),
                    'original_paths':sorted(set(payloads)-set(separate))})
    layout = {
        'schema':'hepta.cochran-evidence-layout.v3', 'assets':entries,
        'original_aggregate_sha256':sha(original),
        'original_aggregate_bytes':len(original),
        'original_manifest_sha256':sha(payloads['BUNDLE_MANIFEST.json']),
        'all_original_payload_bytes_preserved':True,
        'model_or_statistical_execution_repeated':False,
        'layout_reason':'Separate the official source, complete answer marks, and immutable audit records; every asset is below the repository 512000-byte limit.',
    }
    layout_raw = encoded(layout)
    (OUTPUT/'EVIDENCE_LAYOUT.json').write_bytes(layout_raw)
    verifier = (SOURCE/'verify_archive.py').read_text()
    verifier = verifier.replace('import zipfile\n','import tarfile\n')
    begin = verifier.index('    raw = (root/\'COCHRAN_CPU_REANALYSIS_V2.zip\')')
    end = verifier.index('        names = archive.namelist()', begin)
    verifier = verifier[:begin]+'    with FrozenEvidence(root) as archive:\n'+verifier[end:]
    marker = '\ndef main():\n'
    adapter = '''
class FrozenEvidence:
    """Read original named payloads from separately bounded evidence assets."""

    def __init__(self, root):
        layout_raw = (root/'EVIDENCE_LAYOUT.json').read_bytes()
        require(hashlib.sha256(layout_raw).hexdigest() == 'LAYOUT_SHA', 'layout SHA256')
        layout = json.loads(layout_raw)
        self.payloads = {}
        for asset in layout['assets']:
            raw = (root/asset['path']).read_bytes()
            require(len(raw) == asset['bytes'] <= 512000, 'bounded asset')
            require(hashlib.sha256(raw).hexdigest() == asset['sha256'], 'asset SHA256')
            if 'original_path' in asset:
                self.payloads[asset['original_path']] = raw
            else:
                with tarfile.open(fileobj=io.BytesIO(raw), mode='r:xz') as records:
                    names = records.getnames()
                    require(len(names) == len(set(names)), 'unique record paths')
                    require(set(names) == set(asset['original_paths']), 'complete record paths')
                    for member in records.getmembers():
                        require(member.isfile() and member.size <= 512000, 'regular bounded record')
                        require(member.name not in self.payloads, 'unique original payload')
                        self.payloads[member.name] = records.extractfile(member).read()
        require(hashlib.sha256(self.read('BUNDLE_MANIFEST.json')).hexdigest() ==
                layout['original_manifest_sha256'], 'original manifest SHA256')

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def namelist(self):
        return list(self.payloads)

    def read(self, name):
        return self.payloads[name]

'''.replace('LAYOUT_SHA',sha(layout_raw))
    verifier = verifier.replace(marker,'\n'+adapter+marker)
    (OUTPUT/'verify_archive.py').write_text(verifier)
    readme = (SOURCE/'README.md').read_text()
    readme = readme.replace('本目录附有完整小型证据包 `COCHRAN_CPU_REANALYSIS_V2.zip` 与只用 Python\n标准库的 `verify_archive.py`。',
        '本目录按用途保留三个独立证据资产：`evidence/official_code.zip`（官方源码）、\n`evidence/sample_marks.jsonl.gz`（全部判分记录）和 `evidence/audit_records.tar.xz`\n（原始审计、脚本和统计结果）。`EVIDENCE_LAYOUT.json` 记录完整映射与哈希。\n只用 Python 标准库的 `verify_archive.py` 直接读取这些资产。')
    readme = readme.replace('脚本和完整结果保留在 zip 中。','脚本和完整结果原样保留在审计归档中。')
    readme = readme.replace('| 交付包 V2（1,015,191 B） |','| 保留的原始合并包 V2（1,015,191 B；仓库改用上面的三资产布局） |')
    readme += '''

## 发布布局修正

首个发布提交的合并包超过仓库现有的 512,000 B 单文件限制。当前按源码、
评分数据和审计记录拆开独立资产，所有原始 payload 的字节和原始 manifest
保持一致，核对器仍验证全部 29 个 payload。没有修改仓库大小限制或豁免名单。
重复的顶层原始 JSON 已移入审计归档；原始英文术语及字段名完整保留，
没有为拼写检查改写科学结果。此变更没有重新运行判分、统计或模型。

从 `audit_records.tar.xz` 读取 `cpu_reanalysis_v1/RESULT.json` 可取得主结果，
同目录的 `POSTHOC_INTERACTION_TOKENS.json` 是事后统计；根目录的
`AUDIT_PROVENANCE.json` 是完整来源记录。`BUNDLE_MANIFEST.json` 是原始
29 个 payload 的完整清单；两件单列资产通过 `EVIDENCE_LAYOUT.json` 映射回
原路径。再次执行完整判分所需的较大官方回答包仍从已列出的官方 URL 获取。
'''
    (OUTPUT/'README.md').write_text(readme)
    (OUTPUT/'INDEPENDENT_PAIRED_STATISTICS.json').write_bytes((SOURCE/'INDEPENDENT_PAIRED_STATISTICS.json').read_bytes())
    (OUTPUT/'package_review_v3.py').write_bytes(Path(__file__).read_bytes())
    publication = {'schema':'hepta.cochran-reanalysis-publication.v3',
                   'upstream_paper':'https://arxiv.org/html/2612.05890v1',
                   'model_forwards':0,'official_generation_repeated':False,'files':[]}
    for path in sorted(OUTPUT.rglob('*')):
        if path.is_file():
            raw=path.read_bytes()
            if len(raw)>512000:
                raise ValueError('asset exceeds repository limit')
            publication['files'].append({'path':path.relative_to(OUTPUT).as_posix(),
                                          'bytes':len(raw),'sha256':sha(raw)})
    (OUTPUT/'PUBLICATION_MANIFEST.json').write_bytes(encoded(publication))
    print(json.dumps({'output':str(OUTPUT),'assets':entries,'layout_sha256':sha(layout_raw)},sort_keys=True))


if __name__ == '__main__':
    main()
