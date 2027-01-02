#!/usr/bin/env python3
"""Build or qualify the source-only scalar FP32 candidate. No device access."""
from pathlib import Path
import argparse,hashlib,json,os,shutil,struct,subprocess,sys,re
ROOT=Path(__file__).resolve().parent
PRIVATE=json.loads((ROOT/'private_input_identities.json').read_text())
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('action',choices=['build','qualify'])
parser.add_argument('--out',required=True,type=Path)
parser.add_argument('--qairt',required=True,type=Path)
parser.add_argument('--parameters-c',required=True,type=Path)
parser.add_argument('--llvm-nm',default='llvm-nm')
parser.add_argument('--llvm-objdump',default='llvm-objdump')
for name in ['hexagon-sdk','hexagon-tools','android-clang','android-ld','android-sysroot','android-resource','qnn-native','fixture','phone-reference']:
 parser.add_argument('--'+name,type=Path)
parser.add_argument('--host-cc',default='/usr/bin/cc')
args=parser.parse_args()
out=args.out.resolve()
if out==ROOT or ROOT in out.parents:parser.error('--out must be outside the source-only release tree')
out.mkdir(parents=True,exist_ok=True);tmp=out/'compiler-tmp';tmp.mkdir(exist_ok=True)
report={'action':args.action,'device_access':False,'device_execution':False,'commands':[],'outputs':[]}
def pin(p):
 raw=p.read_bytes();return {'path':str(p),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def verify(p,key):
 rec=pin(p);expected=PRIVATE[key]
 if rec['sha256']!=expected['sha256'] or rec['bytes']!=expected['bytes']:raise RuntimeError('Authorized input identity mismatch: '+key)
 return rec
def require(*names):
 for name in names:
  if getattr(args,name) is None:parser.error('--'+name.replace('_','-')+' is required for '+args.action)
def run(label,argv):
 argv=[str(x)for x in argv];p=subprocess.run(argv,capture_output=True,timeout=240,env={**os.environ,'TMPDIR':str(tmp)})
 (out/(label+'.stdout')).write_bytes(p.stdout);(out/(label+'.stderr')).write_bytes(p.stderr)
 report['commands'].append({'label':label,'argv':argv,'returncode':p.returncode})
 (out/'REPRODUCE.json').write_text(json.dumps(report,indent=2)+'\n')
 if p.returncode:raise RuntimeError(label+' failed; see '+str(out/(label+'.stderr')))
 return p.stdout.decode(errors='replace')
verify(args.parameters_c,'parameters_c')
q=args.qairt.resolve()
sdk_build=(q/'include/QNN/QnnSdkBuildId.h').read_text()
if '2.37.0.250724'not in sdk_build:raise RuntimeError('QNN 2.37.0.250724 headers required')
src=out/'source';src.mkdir(exist_ok=True)
for p in (ROOT/'scalar/adapter').iterdir():
 if p.is_file():shutil.copyfile(p,src/p.name)
shutil.copyfile(args.parameters_c,src/'lsq_parameters.c')
if args.action=='build':
 require('hexagon_sdk','hexagon_tools','android_clang','android_ld','android_sysroot','android_resource','qnn_native')
 sdk=args.hexagon_sdk.resolve();t=args.hexagon_tools.resolve();cc=t/'bin/hexagon-clang++'
 if pin(t/'bin/clang-19')['sha256']!='e9117b76564e0c1d2cff53858201da5f88c47eabc8432f084f88f86c447221be':
  raise RuntimeError('This candidate pins official Hexagon Tools 19.0.04 clang-19; no alternate compiler is silently substituted')
 d=out/'dsp';a=out/'arm';d.mkdir(exist_ok=True);a.mkdir(exist_ok=True)
 for n in ['HeptaFp32Ops.cpp','HeptaFp32Interface.cpp']:shutil.copyfile(ROOT/'scalar/dsp'/n,d/n)
 for n in ['HeptaFp32PrepareOps.cpp','HeptaFp32Interface.cpp']:shutil.copyfile(ROOT/'scalar/prepare'/n,a/n)
 df=['-mv79','-mhvx','-mhvx-length=128B','-mhmx','-O2','-fPIC','-fno-fast-math','-ffp-contract=off','-fno-vectorize','-fno-slp-vectorize','-std=c++17','-stdlib=libc++','-DUSE_OS_QURT','-DPREPARE_DISABLED','-DTHIS_PKG_NAME=hepta.Fp32Probe','-I',q/'include/QNN','-I',sdk/'rtos/qurt/computev79/include/qurt','-I',sdk/'rtos/qurt/computev79/include/posix','-I',sdk/'incs','-I',sdk/'incs/stddef']
 for n in ['HeptaFp32Ops.cpp','HeptaFp32Interface.cpp']:run('dsp-'+n,[cc]+df+['-c',d/n,'-o',d/(n+'.o')])
 dsp=d/'libHeptaFp32Htp.so'
 run('dsp-link',[cc,'-mv79','-fPIC','-std=c++17','-stdlib=libc++','-shared','-Wl,-soname,libHeptaFp32Htp.so','-o',dsp,d/'HeptaFp32Ops.cpp.o',d/'HeptaFp32Interface.cpp.o'])
 ac=args.android_clang.resolve();al=args.android_ld.absolute();sysroot=args.android_sysroot.resolve();res=args.android_resource.resolve()
 af=['--driver-mode=g++','--target=aarch64-none-linux-android21','--sysroot='+str(sysroot),'-resource-dir='+str(res),'-stdlib=libc++','-static-libstdc++','-std=c++17','-fPIC','-O2','-fno-fast-math','-ffp-contract=off','-D__HVXDBL__','-DUSE_OS_LINUX','-DANDROID','-DTHIS_PKG_NAME=hepta.Fp32Probe','-I',q/'include/QNN','-I',t/'libnative/include','-isystem',sysroot/'usr/include/c++/v1']
 for n in ['HeptaFp32PrepareOps.cpp','HeptaFp32Interface.cpp']:run('arm-'+n,[ac]+af+['-c',a/n,'-o',a/(n+'.o')])
 prepare=a/'libHeptaFp32Prepare.so'
 run('arm-link',[ac]+af+['--ld-path='+str(al),'-shared','-Wl,--no-undefined','-Wl,-soname,libHeptaFp32Prepare.so','-o',prepare,a/'HeptaFp32PrepareOps.cpp.o',a/'HeptaFp32Interface.cpp.o','-L',args.qnn_native.resolve(),'-lQnnHtp','-lQnnHtpPrepare'])
 ds=pin(dsp);ps=pin(prepare)
 (src/'custom_package_pins.h').write_text('#define HEPTA_PREPARE_SHA "'+ps['sha256']+'"\n#define HEPTA_DSP_SHA "'+ds['sha256']+'"\n#define HEPTA_PREPARE_BYTES '+str(ps['bytes'])+'\n#define HEPTA_DSP_BYTES '+str(ds['bytes'])+'\n')
 cf=['--target=aarch64-none-linux-android21','--sysroot='+str(sysroot),'-resource-dir='+str(res),'-std=c11','-O2','-fno-fast-math','-ffp-contract=off','-fPIE','-I',src,'-I',q/'include/QNN','-Wall','-Wextra','-Werror','-Wno-misleading-indentation']
 objects=[]
 for n in ['lsq_model.c','lsq_precision.c','lsq_qnn_bank.c','lsq_output_guard.c','lsq_parameters.c','probe_integrity.c','probe_reference.c','probe_runtime.c','leased_qnn_numeric_probe.c']:
  obj=out/(n+'.o');objects.append(obj);run('adapter-'+n,[ac]+cf+['-c',src/n,'-o',obj])
 exe=out/'hepta_custom_scalar_fp32_numeric_probe'
 run('adapter-link',[ac]+cf+['--ld-path='+str(al)]+objects+['-pie','-Wl,--no-undefined','-Wl,-z,relro,-z,now','-ldl','-lm','-pthread','-o',exe])
 for p,cls,machine in [(dsp,1,164),(prepare,2,183),(exe,2,183)]:
  raw=p.read_bytes()
  if raw[4]!=cls or struct.unpack_from('<H',raw,18)[0]!=machine:raise RuntimeError('ELF architecture mismatch')
 if struct.unpack_from('<I',dsp.read_bytes(),36)[0]!=0x79:raise RuntimeError('Hexagon ELF is not V79')
 dsp_nm=run('dsp-nm',[args.llvm_nm,'--dynamic',dsp])
 arm_nm=run('arm-nm',[args.llvm_nm,'--dynamic',prepare])
 sized=run('dsp-symbol-sizes',[args.llvm_nm,'--dynamic','--print-size',dsp])
 bounds={l.split()[-1]:(int(l.split()[0],16),int(l.split()[1],16)) for l in sized.splitlines() if len(l.split())==4 and l.split()[2]in ['T','W']}
 isa={}
 for fn in ['heptaFp32Affine32','heptaDense316Fp32']:
  dsyms=[l.split()[-1]for l in dsp_nm.splitlines()if re.search(r' [TW] _Z',l)and fn in l]
  asyms=[l.split()[-1]for l in arm_nm.splitlines()if re.search(r' [TW] _Z',l)and fn in l]
  if len(dsyms)!=16 or set(dsyms)!=set(asyms):raise RuntimeError('DDR/TCM catalog mismatch: '+fn)
  text=run('dsp-isa-'+fn,[t/'bin/hexagon-llvm-objdump','--disassemble-symbols='+','.join(dsyms),'--mcpu=hexagonv79','--mattr=+hvxv79,+hvx-length128b',dsp])
  valid=[]
  for line in text.splitlines():
   m=re.match(r'\s*([0-9a-fA-F]+):',line)
   if m and any(lo<=int(m.group(1),16)<lo+n for lo,n in [bounds[z]for z in dsyms]):valid.append(line)
  body='\n'.join(valid)
  if any(x in body for x in ['<unknown>','.hf','.qf16','.qf32','sfmpyacc','vmpy(','vadd('])or body.count('sfmpy(')<16 or body.count('sfadd(')<16:
   raise RuntimeError('Scalar FP32 ISA audit failed: '+fn)
  armtext=run('arm-isa-'+fn,[args.llvm_objdump,'--disassemble-symbols='+','.join(asyms),prepare])
  if armtext.count('12800000')!=16 or armtext.count('d65f03c0')!=16:raise RuntimeError('ARM prepare executed arithmetic: '+fn)
  isa[fn]={'variants':16,'dsp_arm_catalog_match':True,'separate_scalar_sfmpy_sfadd':True,'all_arm_bodies_return_fatal':True}
 report['isa']=isa
 report['outputs']=[ds,ps,pin(exe),pin(src/'custom_package_pins.h')]
 report['qualification']='Compilation, ELF architecture, 32 DSP ISA variants and matching nonexecuting ARM catalog checked; device execution remains unqualified'
else:
 require('fixture','phone_reference')
 report['authorized_inputs']=[verify(args.fixture,'sequences_f64'),verify(args.phone_reference,'phone_reference_f64'),verify(args.parameters_c,'parameters_c')]
 flags=['-std=c11','-O2','-fno-fast-math','-ffp-contract=off','-Wall','-Wextra','-Werror','-Wno-misleading-indentation','-I',src,'-I',q/'include/QNN']
 h=out/'host_fixture';g=out/'host_graph_contract'
 run('host-fixture-compile',[args.host_cc]+flags+[ROOT/'tests/host_fixture.c']+[src/n for n in ['lsq_model.c','lsq_precision.c','lsq_parameters.c','probe_reference.c','probe_integrity.c']]+['-lm','-o',h])
 run('host-graph-compile',[args.host_cc]+flags+[ROOT/'tests/host_graph_contract.c']+[src/n for n in ['lsq_precision.c','lsq_parameters.c','lsq_output_guard.c']]+['-lm','-pthread','-o',g])
 fixture=json.loads(run('host-fixture',[h,args.fixture.resolve(),args.phone_reference.resolve()]))
 graph=json.loads(run('host-graph',[g]))
 if not fixture['passed'] or not graph['passed']:raise RuntimeError('HOST qualification failed')
 report['qualification']={'fixture':fixture,'graph':graph,'actual_qnn_runtime_loaded':False,'actual_htp_executed':False}
 report['outputs']=[pin(h),pin(g)]
(out/'REPRODUCE.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'receipt':pin(out/'REPRODUCE.json'),'device_access':False,'outputs':report['outputs'],'qualification':report['qualification']}))
