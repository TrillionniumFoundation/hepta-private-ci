"""On the original ROG, block on the registered run's terminal rename and validate the result."""
import base64
import ctypes
import datetime
import fcntl
import hashlib
import io
import json
import math
import os
from pathlib import Path
import select
import struct
import sys
import subprocess
import tempfile
import zipfile

ROOT=Path.home()/'.local/state/hcsn-byte-time-roghold-20261201-e6f75'
SEEDS=(38071,38113,38287)
STEPS=(256,1024,3121,6242,12483,24966)
TARGETS=(2.75,2.50,2.35)
SOURCE='4db893278b0e9612ad0bd7e83871e3b3c8b679429977ba2e5cb9988ada18d3f1'
ORIGINAL='8e4d62ecd15313553eef7d3505c65deeb4f462e2256f47b0fd36226e03072ad2'
PROTOCOL='232c5456c34ebdf68b04efa7cb45bd847f8ac7aef64e58a128123aa8cf998748'

def hashfile(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        while block:=f.read(1<<20):h.update(block)
    return h.hexdigest()

def read(path):return json.loads(path.read_bytes())
def encoded(o):return (json.dumps(o,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode()

def wait_for(path):
    if path.exists():return
    libc=ctypes.CDLL(None,use_errno=True);fd=libc.inotify_init1(os.O_CLOEXEC);assert fd>=0
    wd=libc.inotify_add_watch(fd,bytes(path.parent),0x80|0x8|0x100|0x4000);assert wd>=0
    try:
        if path.parent == ROOT and path.name == 'COMPLETE.json':
            ready = {'pid':os.getpid(),'armed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'watch':'inotify IN_MOVED_TO|IN_CLOSE_WRITE in original run directory','source_sha256':hashfile(Path(__file__))}
            mark=ROOT/f'observer-{os.getpid()}.writing';mark.write_bytes(encoded(ready));mark.replace(ROOT/'terminal-observer.json')
        while not path.exists():
            while not select.select([fd],[],[])[0]:pass
            data=os.read(fd,65536);offset=0
            while offset<len(data):
                _,mask,_,size=struct.unpack_from('iIII',data,offset);offset+=16
                label=data[offset:offset+size].rstrip(b'\0');offset+=size
                if label==os.fsencode(path.name) or mask&0x4000:break
    finally:os.close(fd)

def validate(root):
    files={};terminal=read(root/'COMPLETE.json');machine=read(root/'machine.json');data=read(root/'data-receipt.json');original=read(root/'original.json')
    assert set(terminal['seeds'])==set(SEEDS) and list(terminal['registered_thresholds'])==list(TARGETS)
    assert terminal['cpu']==machine['cpu'] and machine['protocol_sha256']==PROTOCOL and hashfile(root/'PROTOCOL.md')==PROTOCOL
    assert hashfile(root/'source.zip')==SOURCE and data['original_sha256']==ORIGINAL and hashfile(root/'original.json')==ORIGINAL
    with zipfile.ZipFile(root/'source.zip') as z:
        manifest=json.loads(z.read('source-hashes.json'))
        for path,h in manifest.items():assert hashfile(root/path)==h, path
    calls=[json.loads(l) for l in (root/'calls.jsonl').read_text().splitlines()]
    assert all(q['code']==0 for q in calls), 'nonzero subprocess requires individual clock reconciliation'
    compiler=next(q['cold_process_seconds'] for q in calls if q['label']=='compile')
    paired={}; artifacts={};endpoint={};stdout_arrays={}
    files['source-checks.json']=encoded({'source_zip_sha256':SOURCE,'source_files_sha256':manifest,'data':data,'machine':machine,'original_t4_json_sha256':ORIGINAL})
    files['run-complete.json']=encoded(terminal);files['process-clocks.jsonl']=(root/'calls.jsonl').read_bytes()
    for seed in SEEDS:
        arm=original['arms'][f'transformer-{seed}'];physical=read(root/f'direct/{seed}/curve-{seed}.json');neural=read(root/f'transformer/{seed}/cpu-transformer-{seed}.json');wallpath=root/f'direct/{seed}/deployment'
        assert list(map(int,physical['points']))==list(STEPS) and neural['terminal'] and neural['parameters']==9897024 and neural['threads']==1
        assert neural['same_initial_as_t4'] and neural['initial_sha256']==arm['training_metadata']['initial_sha256']
        assert neural['device'].startswith(machine['model']);last=neural['step']; assert last in STEPS
        npnts=neural['points']; dpnts=physical['points']; assert sorted(map(int,npnts))==[n for n in STEPS if n<=last]
        for n in STEPS:
            k=str(n);ref=arm['points'][k]['index_sha256']; assert dpnts[k]['stream_sha256']==ref and dpnts[k]['exposures']==n*32*21
            assert math.isfinite(dpnts[k]['original_validation_bpb']) and dpnts[k]['materialized_bytes']==8*dpnts[k]['compiled_wall_count']
            if k in npnts: assert npnts[k]['stream_sha256']==ref and npnts[k]['exposures']==n*32*21 and math.isfinite(npnts[k]['validation_bpb'])
        stop=next((n for n in STEPS if str(n) in npnts and npnts[str(n)]['validation_bpb']<=2.35),STEPS[-1]); assert last==stop
        deploy=read(wallpath/'manifest.json'); original_step=next((n for n in STEPS if dpnts[str(n)]['original_validation_bpb']<=2.35),STEPS[-1]); assert deploy['rung']==original_step
        assert set(deploy['files'])=={'prices.json','walls.bin','keys.tsv'}
        for n,h in deploy['files'].items():assert hashfile(wallpath/n)==h
        assert (wallpath/'walls.bin').stat().st_size==deploy['row_count']*255*8
        pt=root/f'transformer/{seed}/deployment-{seed}.pt';ptsha=hashfile(pt);assert ptsha==npnts[str(last)]['deployment_sha256']
        tclock=[v['cold_process_seconds'] for v in calls if v['label']==f'transformer-{seed}']; dclock=[v['cold_process_seconds'] for v in calls if v['label']==f'direct-{seed}'];assert len(tclock)==math.ceil(last/384) and len(dclock)==1
        extra=max(0.,dclock[0]-dpnts[str(STEPS[-1])]['elapsed_if_repeated_from_scratch_s']);pairs={}
        for target in TARGETS:
            rd=next((n for n in STEPS if dpnts[str(n)]['original_validation_bpb']<=target),None)
            rb=next((n for n in STEPS if str(n) in npnts and npnts[str(n)]['validation_bpb']<=target),None)
            d={'step':rd};t={'step':rb}
            if rd:
                fast=dpnts[str(rd)]['elapsed_if_repeated_from_scratch_s'];d.update(validation_bpb=dpnts[str(rd)]['original_validation_bpb'],inner_elapsed_s=fast,cold_time_bounds_including_compiler_s=[compiler+fast,compiler+fast+extra])
            if rb:
                ncall=math.ceil(rb/384); score=npnts[str(rb)];lo=max(score['elapsed_to_scored_s'],sum(tclock[:ncall-1]));hi=sum(tclock[:ncall]);assert hi>=lo
                t.update(validation_bpb=score['validation_bpb'],inner_elapsed_s=score['elapsed_to_scored_s'],cold_time_bounds_s=[lo,hi])
            else:t['censored_at_final_s']=sum(tclock)
            row={'direct':d,'transformer':t}
            if rd and rb:row['conservative_transformer_over_direct_time_ratio']=t['cold_time_bounds_s'][0]/d['cold_time_bounds_including_compiler_s'][1]
            pairs[str(target)]=row
        paired[str(seed)]=pairs; artifacts[str(seed)]={'direct':deploy,'transformer':{'step':last,'state_dict_sha256':ptsha,'bytes':pt.stat().st_size,'reloaded_validation_array_sha256':npnts[str(last)]['array_sha256']}}
        files[f'curve-{seed}.json']=encoded(physical);files[f'transformer-{seed}.json']=encoded(neural)
    summary=dict(terminal=terminal,source_sha256=SOURCE,protocol_sha256=PROTOCOL,model=machine['model'],cpu=machine['cpu'],compiler_seconds=compiler,common_provisioning_seconds=data['source_seconds'],shared_scoring_panel_bytes=10752,registered_first_observed_thresholds=paired,verified_native_deployments=artifacts)
    files['comparison.json']=encoded(summary)
    intro=['# 同一 ROG 单核达到语言验证质量的实测时间','','原三颗种子、9,897,024 参数、原起始权重和训练窗口摘要全部核对。两个方法在同一逻辑 CPU 上串行执行，使用原 512 个验证窗口。时间按各个训练过程自身的执行累计。直接法的区间含独立编译成本。Transformer 下界包含已记录的有效流水时间，上界取首次包含达标分数的冷进程完整退出时刻。冷进程测量包含导入、恢复、验证和写盘。','', '| 种子 | 目标 b/B | 直接树首达步 | 直接树冷时间范围（秒） | Transformer 首达步 | Transformer 冷时间范围（秒） |','|---:|---:|---:|---:|---:|---:|']
    def fmt(d,k):return '–'.join(f'{x:.2f}' for x in d[k]) if k in d else '预算内未达标'
    for seed,row in paired.items():
        for threshold in TARGETS:
            v=row[str(threshold)];d=v['direct'];t=v['transformer'];intro.append(f"| {seed} | {threshold:.2f} | {d['step'] or '未达'} | {fmt(d,'cold_time_bounds_including_compiler_s')} | {t['step'] or '未达'} | {fmt(t,'cold_time_bounds_s')} |")
    intro+=['','直接树使用原有独立验证窗口选择平滑强度。终点只按预先规定的六档观察；训练时钟排除其他种子的排队时间。各部署权重和物理壁文件经远端二次读取，指纹和尺寸见 `comparison.json`。这比较了实测阈值的完整训练方案，统计树的概率表达与普通后缀模型相同。']
    holdout=root/'terminal_holdout.py';assert hashfile(holdout)=="a36b0e478758e9c06a3a7c50cc8e54d3f4e795d21b43873833810c7122ec040f"
    cp=subprocess.run([str(Path.home()/'.venvs/rocm10/bin/python'),'-B',str(holdout)],capture_output=True,timeout=7200)
    if cp.returncode==0:
        score=json.loads(cp.stdout);assert score['status']=='verified' and score['test_windows']*21==1289106
        intro+=['','三种子分别从已保存且验真的终点模型冷恢复，另按完整 1,289,106 个测试字节计分。','', '| 种子 | 直接树测试 b/B | Transformer 测试 b/B |','|---:|---:|---:|']
        for seed in SEEDS:
            m=score['seeds'][str(seed)];intro.append(f"| {seed} | {m['direct_full_test']['bpb']:.5f} | {m['transformer_full_test']['bpb']:.5f} |")
    else:
        score={'status':'secondary_full_test_unavailable','exit_code':cp.returncode,'error':cp.stderr.decode(errors='replace')[-1400:]}; intro.append('完整测试集的附加冷复验未通过，具体原因见 full-test.json。')
    files['full-test.json']=encoded(score)
    files['README.zh.md']=('\n'.join(intro)+'\n').encode();return files

def emit(files):
    print(json.dumps({k:{'sha256':hashlib.sha256(v).hexdigest(),'base64':base64.b64encode(v).decode()} for k,v in files.items()},sort_keys=True),flush=True)

if __name__=='__main__':
    if '--selftest' in sys.argv:
        import threading,time
        with tempfile.TemporaryDirectory() as d:
            marker=Path(d)/'done';tmp=Path(d)/'w';tmp.write_text('ok');threading.Timer(.1,tmp.rename,args=(marker,)).start();wait_for(marker);assert marker.read_text()=='ok'
        print('inotify verified');sys.exit(0)
    wait_for(ROOT/'COMPLETE.json');emit(validate(ROOT))
