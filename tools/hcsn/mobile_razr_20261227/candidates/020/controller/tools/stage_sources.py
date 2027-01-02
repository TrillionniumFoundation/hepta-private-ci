#!/usr/bin/env python3
"""Materialize complete C19 closure and four frozen C20 consumer inputs.

HOST only. No runtime controller imports, Phone calls, signing, selector, config
writes, or product binding. Pure qualification imports only read-only consumers.
"""
import difflib
import hashlib
import importlib.util
import json
import stat
from pathlib import Path

R=Path('/home/qq/hepta-razr-final-e20-20261229')
D=R/'controller020-integration-r2'
C19=R/'controller568766019-r1/controller'
N=R/'npu020-controller-consumer-r1'
J=R/'jd019-home-label-repair-r1'
PARENT_SHA='cfc26d770f142e1d011d747ab6630170da3067e707a5e4c4c272364e5d802c82'
NPU_FREEZE_SHA='f8fe6dc5235d209c831b228a4a568b62a74ad3bcbb5f5372c520959c35eeb11a'
JD_HANDOFF_SHA='2d7a70eab62760bd57768e692d0781ee3afac13de286f1fee136c6f0e5d17df9'
JD_SHA='79e344d067648437234b3d00613ba513e468eec1aa73193e62af1f966a73a327'
ASSEMBLER_SHA='0437e0f3d453f77fc869650429ce73f8575cee5762a7b3e0203356a160cf627f'


def need(ok,why):
    if not ok:raise ValueError(why)


def sha(raw):return hashlib.sha256(raw).hexdigest()


def read(path,expected=None,size=None):
    p=Path(path);before=p.lstat()
    need(p.is_absolute() and p.resolve()==p and stat.S_ISREG(before.st_mode)
         and before.st_nlink==1 and before.st_size<=4194304,'canonical bounded source required')
    raw=p.read_bytes();after=p.lstat()
    need(len(raw)==before.st_size and (size is None or len(raw)==size)
         and all(getattr(before,k)==getattr(after,k) for k in
                 ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')),'source changed during read')
    need(expected is None or sha(raw)==expected,'source SHA differs: '+str(p))
    return raw


def ref(path,raw):return dict(path=str(path),bytes=len(raw),sha256=sha(raw))


def encoded(value):return (json.dumps(value,ensure_ascii=False,indent=2)+'\n').encode()


def write(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as stream:stream.write(raw)
    need(read(path)==raw,'create-only write differs')


def module(path,name):
    spec=importlib.util.spec_from_file_location(name,path)
    result=importlib.util.module_from_spec(spec);spec.loader.exec_module(result)
    return result


def main():
    need(Path(__file__).resolve().parent==D and D.resolve()==D,'fixed independent HOST directory required')
    need(not (D/'PARENT-BINDING.json').exists() and not (D/'PREPARATION-QUALIFICATION.json').exists(),
         'new staging only; partial or completed staging is never replayed')
    assembler_raw=read(D/'assemble_controller020.py',ASSEMBLER_SHA)
    qualifier_raw=read(D/'qualify_preparation.py')
    binding_raw=read(C19/'BINDING.json',PARENT_SHA,21244);parent=json.loads(binding_raw)
    need(parent['root']==str(C19) and len(parent['sources'])==parent['source_count']==39
         and parent['product']['version_code']==568766019 and parent['product_bound'] is True,
         'complete actual C19 parent required')
    frozen_raw=read(N/'FREEZE-C20-NPU-CONSUMER.json',NPU_FREEZE_SHA,9048);frozen=json.loads(frozen_raw)
    need(frozen['version_code']==568766020 and frozen['version_name']=='0.568766020.0-hcsn-local-bg'
         and set(frozen['production_source_files'])=={'ordinary_task_driver.py','hcsn_npu_business_receipts.py',
             'ordinary_hcsn_npu_note_workflow.py'},'exact frozen NPU source closure required')
    handoff_raw=read(J/'HANDOFF.json',JD_HANDOFF_SHA,3318)
    jd=read(J/'consumer/source/ordinary_hcsn_jd_workflow.py',JD_SHA,86937)
    app_freeze=read(R/'npu020-business-candidate-r1/FREEZE-NPU020-APP-R4.json',
        '0db908297136de6b7afe1bc637da8b4c06646d69cb5e0b92f753a53ac44c3ac1',18499)
    app=json.loads(app_freeze)
    profile_pin=next(x for x in app['source_files'] if x['path'].endswith('/ModelProfile.java'))
    config_pin=next(x for x in app['source_files'] if x['path'].endswith('/LocalRuntimeConfig.java'))
    profile_raw=read(profile_pin['path'],profile_pin['sha256'],profile_pin['bytes'])
    config_raw=read(config_pin['path'],config_pin['sha256'],config_pin['bytes'])
    need(b'"hepta.razr.hcsn-renewal.v1",false,256L*1024*1024);' in profile_raw,
         'actual NPU memory admission floor differs')
    need(b'profile==ModelProfile.HCSN_RAZR_EDIT1_NPU' in config_raw
         and b'!"npu".equals(compute)||contextTokens!=0||threads!=1||visualObservationOnly' in config_raw,
         'actual NPU StartAttempt metadata contract differs')
    overlay_sources={}
    for name,pin in frozen['production_source_files'].items():
        need(pin['path']==str(N/'source'/name),'frozen production source path differs')
        raw=read(pin['path'],pin['sha256'],pin['bytes']);compile(raw,name,'exec')
        overlay_sources['source/'+name]=raw
    overlay_sources['source/ordinary_hcsn_jd_workflow.py']=jd
    for name,pin in parent['sources'].items():
        rel=Path(name)
        need(not rel.is_absolute() and '..' not in rel.parts and str(rel)==name
             and pin['path']==str(C19/name),'exact parent source path required')
        raw=read(pin['path'],pin['sha256'],pin['bytes']);compile(raw,name,'exec')
        write(D/'parent-source'/name,raw)
    write(D/'PARENT-BINDING.json',binding_raw)
    for name,raw in overlay_sources.items():write(D/'overlays'/name,raw)
    write(D/'deps/probe.dex',read(parent['helper']['path'],parent['helper']['sha256'],parent['helper']['bytes']))
    need(parent['additional_runtime_dependencies'],'inherited dependency closure is empty')
    for pin in parent['additional_runtime_dependencies']:
        path=Path(pin['path']);rel=path.relative_to(C19)
        write(D/'parent-deps'/rel,read(path,pin['sha256'],pin['bytes']))
    for name,raw in [('FREEZE-C20-NPU-CONSUMER.json',frozen_raw),('JD-HANDOFF.json',handoff_raw),
            ('FREEZE-NPU020-APP-R4.json',app_freeze),('ModelProfile.java',profile_raw),('LocalRuntimeConfig.java',config_raw)]:
        write(D/'provenance'/name,raw)
    overlay=dict(schema='hepta.controller020.dual-backend-consumer.v1',
        sources={name:{'bytes':len(raw),'sha256':sha(raw)} for name,raw in overlay_sources.items()},
        frozen_NPU_consumer=ref(N/'FREEZE-C20-NPU-CONSUMER.json',frozen_raw),
        frozen_JD_handoff=ref(J/'HANDOFF.json',handoff_raw),
        required_NPU_App=ref(R/'npu020-business-candidate-r1/FREEZE-NPU020-APP-R4.json',app_freeze),
        metadata_producer_sources=[profile_pin,config_pin],
        additional_derived_runtime_source='ordinary_start_refusal.py exact NPU metadata mapping; old GPU and all joins retained',
        phone_operations=0,actual_NPU_business_device_qualified=False)
    overlay_raw=encoded(overlay);write(D/'OVERLAY-PINS.json',overlay_raw)
    assembler=module(D/'assemble_controller020.py','reviewed_c20_assembler')
    sources=assembler.prepare_sources(parent,assembler.PREVIEW_SHA,sha(overlay_raw))
    # Explicit all-zero placeholder APK. Never publish BINDING/DELIVERY here.
    for name,raw in sources.items():write(D/'unbound-source-preview'/name,raw)
    for name,dest in [('source/ordinary_start_refusal.py','START-METADATA-DERIVATION.diff'),
                      ('CREATE_AND_REVIEW.py','CREATE-WRAPPER-DERIVATION.diff')]:
        old=read(D/'parent-source'/name).decode();new=sources[name].decode()
        write(D/dest,''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),
            fromfile='C19/'+name,tofile='C20/'+name)).encode())
    qualifier=module(D/'qualify_preparation.py','pure_host_c20_qualification')
    result=qualifier.run(assembler,parent,sources,overlay)
    result.update(schema='hepta.controller020.preparation-qualification.v1',passed=True,
        assembler=ref(D/'assemble_controller020.py',assembler_raw),qualifier=ref(D/'qualify_preparation.py',qualifier_raw),
        parent_binding=ref(C19/'BINDING.json',binding_raw),overlay_manifest=ref(D/'OVERLAY-PINS.json',overlay_raw),
        source_count=len(sources),preview_sources={n:ref(assembler.TARGET/n,raw) for n,raw in sources.items()},
        preview_APK_SHA_is_zero_placeholder_only=True,actual_signed020_identity_bound=False,
        actual_installed020_identity_bound=False,product_controller_created=False,
        all_original_sources_and_dependencies_retained=True,phone_operations=0,signing_operations=0,
        old_sessions_copied=False,original_runtime_configuration_bytes_not_normalized=True,
        default_compute='gpu',new_NPU_notes_only=True)
    write(D/'PREPARATION-QUALIFICATION.json',encoded(result))
    print(json.dumps({'passed':True,'result':ref(D/'PREPARATION-QUALIFICATION.json',encoded(result)),
        'check_count':result['check_count'],'preserved_definitions':len(result['preserved_runtime_definitions']),
        'source_count':len(sources),'overlay_manifest':result['overlay_manifest'],
        'product_controller_created':False,'phone_operations':0},indent=2))


if __name__=='__main__':main()
