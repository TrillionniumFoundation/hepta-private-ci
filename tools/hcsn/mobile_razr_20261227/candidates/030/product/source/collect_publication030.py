#!/usr/bin/env python3
"""Collect exact030 source and HOST evidence, with actual-install reference only."""
import hashlib,io,json,tarfile
from pathlib import Path
ROOT=Path('/home/qq/hepta-razr-daf91a-20261231/release022')
TASK=ROOT/'product030-monitor-completion-r1'
RELEASE=ROOT/'release568766030-r1'
OUT=TASK/'publication-host-r1'
SOURCES={
 'source-r1':['product030_contract.py','package030.py','SOURCE-PINS.json','derive_packager030.py','PACKAGER-DERIVATION.json'],
 'source-verifier-r1':['verify_package030.py','MonitorBytecodeAudit030.java','derive_verifier030.py','inspect_methods030.py.inc','VERIFIER-DERIVATION.json'],
 'source-signing-r1':['sign_hcsn_candidate030.py','prepare_signing030.py','derive_signing030.py','SIGNING-DERIVATION.json'],
 'source-gate-r1':['controller_factory_functional_gate030.py','derive_gate030.py','GATE-DERIVATION.json'],
 'installer-source-r1':['install_hcsn_candidate030_functional_r1.py','prepare_install_binding030.py','accessibility_binding030.py','qualify_installer030.py','INSTALLER-TRANSFORM.json','install030.patch','derive_installer030.py','derive_prepare_install030.py','derive_qualifier030.py','installer030_release.py.inc','qualify_accessibility030.py.inc']}
FIXED={
 'evidence/build/BUILD-RESULT.json':(TASK/'build-r1/BUILD-RESULT.json',214360,'89bf7757fd5004321f5de1e4f8054c13325bce2172abea6bd69398f355b2ff8c'),
 'evidence/verify/METHOD-DELTA.json':(TASK/'verify-r1/METHOD-DELTA.json',3529,'203ffe5a2e3a6500059c6fe48ac11da72d39d441996996b440a5b71193106bd6'),
 'evidence/verify/VERIFICATION.json':(TASK/'verify-r1/VERIFICATION.json',224986,'cebf639e35b27247b5b53eb5c16dbd1c3e39cbab7100874de03cfd315ae425e7'),
 'evidence/sign/SIGNING-INPUT.json':(RELEASE/'SIGNING-INPUT.json',10045,'fc8015741ec9296d040788e3444e77a0361915693db2e8ecd4e1f8a3540a6df2'),
 'evidence/sign/RESULT.json':(RELEASE/'sign-r1/RESULT.json',4169,'b66fe9a547fc51b7033285825748aff71a164588ac24363695ac57064421e487'),
 'evidence/gate/REQUEST.json':(TASK/'source-gate-r1/REQUEST.json',968,'e58a0e0b6254e474b919d5f3bed96668027f627d7d874d5400e50049bb17ae91'),
 'evidence/gate/GATE-RESULT.json':(TASK/'source-gate-r1/GATE-RESULT.json',16390,'c2264179c385ac2bd6df4cf8039e881b8912fdfb79ec024d2eef62dbaa0ed7b8'),
 'evidence/install/INSTALL-BINDING.json':(RELEASE/'INSTALL-BINDING.json',12998,'50e3f05dbd5b9ccda71695afc6395b2506811bf1e68cab064a1fb8407bd5f760'),
 'evidence/install/INSTALL-PREPARATION-RESULT.json':(RELEASE/'INSTALL-PREPARATION-RESULT.json',26410,'10ed1294bc888f77f44196d9c5354b90b6cf98fd9dc6685c6807cbdaf921e4ae'),
 'evidence/install/QUALIFICATION.json':(TASK/'installer-source-r1/QUALIFICATION.json',16741,'c97b1c0e30a517c75c56393aef59d1765d47e6a32ff82d03c8124a2aacffe505'),
 'evidence/install/HOST-CHECK-RESULT.json':(RELEASE/'check-functional030-r1/RESULT.json',25223,'3dce158e8b857442a96fff72c0ac3c59ec6334518fe9e7e9eef1a104e10c4bd4')}
INSTALL={'path':str(RELEASE/'install-functional030-r1/RESULT.json'),'bytes':206750,'sha256':'64657450b554ce69fee8a67bcd48552b4ea8f0b279d90e182c6534b009e3037e'}
def digest(b):return hashlib.sha256(b).hexdigest()
def main():
    if OUT.exists():raise RuntimeError('new immutable publication directory required')
    OUT.mkdir(mode=0o700);data={};rows=[]
    def add(name,path,n=None,h=None):
        p=Path(path)
        if p.resolve(strict=True)!=p or not p.is_file() or p.suffix.lower() in {'.apk','.jar','.so','.key','.pem','.pk8','.jks','.p12'}:
            raise RuntimeError('only exact source/evidence files permitted: '+str(p))
        b=p.read_bytes()
        if n is not None and (len(b)!=n or digest(b)!=h):raise RuntimeError('actual pin differs: '+str(p))
        if name in data:raise RuntimeError('duplicate publication path')
        data[name]=b;rows.append({'relative_path':name,'source':{'path':str(p),'bytes':len(b),'sha256':digest(b)}})
        return b
    for group,names in SOURCES.items():
        for name in names:add('source/'+group+'/'+name,TASK/group/name)
    for name,(path,n,h) in FIXED.items():add(name,path,n,h)
    build=json.loads(data['evidence/build/BUILD-RESULT.json'])
    for key in ('class_delta','apk_payload_delta','manifest_source'):
        row=build[key];add('evidence/build/'+Path(row['path']).name,row['path'],row['bytes'],row['sha256'])
    for row in build['commands']:
        for stream in ('stdout','stderr'):
            r=row.get(stream)
            if isinstance(r,dict) and {'path','bytes','sha256'}<=set(r):
                p=Path(r['path'])
                if not p.is_relative_to(TASK/'build-r1'):raise RuntimeError('unexpected build log root')
                name='evidence/build/logs/'+p.name
                if name not in data:add(name,p,r['bytes'],r['sha256'])
    installed_raw=Path(INSTALL['path']).read_bytes()
    if len(installed_raw)!=INSTALL['bytes'] or digest(installed_raw)!=INSTALL['sha256']:raise RuntimeError('actual install changed')
    installed=json.loads(installed_raw)
    if not(installed['passed'] is True and installed['installed'] is True and installed['runtime_migrated'] is False and installed['accessibility_binding_verified'] is True):
        raise RuntimeError('actual030 installation completion differs')
    source_self=Path(__file__).resolve();add('source/collect_publication030.py',source_self)
    manifest={'schema':'hepta.030.exact-host-product-source-publication.v1','files':rows,
      'phone_operations':0,'git_operations':0,'private_key_files_read':False,'apk_or_jar_copied':False,
      'actual030_installed':True,'actual_install_result_reference_only':INSTALL,
      'accessibility_binding_verified':True,'runtime_migrated':False,
      'production_reproducibility_bundle_separate':True,
      'production_reproducibility_manifest_sha256':'967168f7de84e08ebe4c25c5af1efa998516a4dacc88c4253a7da3967f1f5686',
      'foundation_or_all_apps_completion_claimed':False}
    b=(json.dumps(manifest,indent=2)+'\n').encode();data['PUBLICATION-MANIFEST.json']=b
    (OUT/'PUBLICATION-MANIFEST.json').write_bytes(b)
    with tarfile.open(OUT/'hepta030-host-product-source-and-evidence.tar.gz','w:gz') as t:
        for name,b in sorted(data.items()):
            item=tarfile.TarInfo(name);item.size=len(b);item.mode=0o600;item.mtime=0;t.addfile(item,io.BytesIO(b))
    report={'passed':True,'file_count':len(data),'phone_operations':0,'git_operations':0}
    for key,name in [('manifest','PUBLICATION-MANIFEST.json'),('archive','hepta030-host-product-source-and-evidence.tar.gz')]:
        p=OUT/name;b=p.read_bytes();report[key]={'path':str(p),'bytes':len(b),'sha256':digest(b)}
    (OUT/'RESULT.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
if __name__=='__main__':main()
