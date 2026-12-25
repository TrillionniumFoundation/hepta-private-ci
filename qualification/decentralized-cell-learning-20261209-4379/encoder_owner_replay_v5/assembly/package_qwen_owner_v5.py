from pathlib import Path
import base64, difflib, hashlib, json, shutil, subprocess, tempfile

work=Path(__file__).resolve().parent
repo=work.parent/'hepta_episode_work'
prefix=Path('qualification/decentralized-cell-learning-20261209-4379')
out=repo/prefix/'encoder_owner_replay_v5'
receipts=work/'qwen_owner_v5/qwen-owner-v5'
prior='2c9fd80025f77794e09eee812998171a7d85ac58'
base='3ffe1e370c2759322f6598b1221e11e7521f4c8e'
sha=lambda b:hashlib.sha256(b).hexdigest()
git=lambda *args:subprocess.check_output(['git',*args],cwd=repo)
read=lambda n:json.loads((receipts/n).read_bytes())
source=read('SOURCE_INPUT.json')
result=read('RESULT.json')
assert result['ok'] and result['guarded_sources_match'] and len(source['qualified_source_guards'])==41
assert [s['returncode'] for s in result['stages']]==[0,0,0]
assert b'3 tests run: 3 passed, 286 skipped' in (receipts/'qwen-test.log').read_bytes()
assert sha((receipts/'FIXED_AUTHBUS_INPUT.json').read_bytes())=='22cb3010f5dd52d4a91ae12fc41286aa7edc101c5767dbf70c1bbeeb3596eb67'
assert sha(read('FIXED_AUTHBUS_INPUT.json')['body'].encode())=='8b3e8c8228263c0281cfdd2b76b0dac2e4234c776ed747c83c14e394d2be2159'
def files(rows,key):
    out={}
    for row in rows:
        blob=base64.b64decode(row['content_base64'],validate=True)
        assert sha(blob)==row[key]
        out[row['path']]=blob
    return out
pre=files(source['files'],'source_sha256')
post=files(read('POST_FIX_SOURCE.json')['files'],'sha256')
final=files(read('FINAL_SOURCE.json')['files'],'sha256')
assert pre==post and len(pre)==3 and pre.keys()==final.keys()
parents={}
for row in source['files']:
    if row['prior_sha256']:
        path=row['path']
        b=git('show',prior+':'+str(prefix/'objective_json_feature_producer/source'/path))
        assert sha(b)==row['prior_sha256']
        parents[path]=b
assert len(parents)==1
def patch(target):
    sections=[]
    for name,data in sorted(target.items()):
        sections.append('diff --git a/'+name+' b/'+name+'\n')
        if name not in parents:
            sections.append('new file mode 100644\n')
        sections.extend(difflib.unified_diff(parents.get(name,b'').decode().splitlines(keepends=True),data.decode().splitlines(keepends=True),fromfile='a/'+name if name in parents else '/dev/null',tofile='b/'+name))
    b=''.join(sections).encode()
    with tempfile.TemporaryDirectory() as tmp:
        for name,body in parents.items():
            path=Path(tmp)/name
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(body)
        subprocess.run(['git','apply','--check','-'],input=b,cwd=tmp,check=True)
        subprocess.run(['git','apply','-'],input=b,cwd=tmp,check=True)
        for name,body in target.items():
            assert (Path(tmp)/name).read_bytes()==body
    return b
prepatch=patch(pre)
finalpatch=patch(final)
assert sha((receipts.parent/'qwen-owner-v5-originals.tar.xz').read_bytes())=='c249f3f091904aa912bafe598da3010217474f3734c56c4103be418ce1feb307'
out.mkdir(exist_ok=False)
shutil.copytree(receipts.parent/'formatted_source',out/'source')
for name in ['codex-rs/Cargo.toml','codex-rs/hepta-agentd/Cargo.toml']:
    (out/'source'/name).write_bytes(git('show',base+':'+name))
shutil.copytree(receipts,out/'evidence')
shutil.copyfile(receipts.parent/'qwen-owner-v5-originals.tar.xz',out/'qwen-owner-v5-originals.tar.xz')
(out/'PRETEST.patch').write_bytes(prepatch)
(out/'FORMATTED.patch').write_bytes(finalpatch)
(out/'runtime_receipts').mkdir()
for n in ['QWEN_OWNER_V5_START.json','QWEN_OWNER_V5_STATUS.json','QWEN_OWNER_V5_READ.json','QWEN_OWNER_V5_INTERIM_READ_FAILURES.json']:
    shutil.copyfile(work/n,out/'runtime_receipts'/n)
(out/'assembly').mkdir()
for n in ['freeze_qwen_owner_v5.py','build_qwen_owner_v5.py','package_qwen_owner_v5.py']:
    shutil.copyfile(work/n,out/'assembly'/n)
pinned={'base':base,'parent_qualification':str(prefix/'objective_json_feature_producer/source'),
        'prerequisite':'Full integrated workspace as pinned by evidence/SOURCE_INPUT.json; the two patches are alternatives.',
        'guarded_prior_files':41,'original_ledger_or_user_effects_reproduced':0,'new_learned_encoder_calls':0,'tests_passed':3,'tests_skipped':286,
        'pretest_patch_sha256':sha(prepatch),'formatted_patch_sha256':sha(finalpatch),'clippy_changed_owned_sources':False,
        'formatter_changed':[name for name in pre if pre[name]!=final[name]],
        'formatted_sources':{name:sha(data) for name,data in final.items()}}
(out/'SOURCE_AND_RESULT_PINS.json').write_text(json.dumps(pinned,indent=2)+'\n')
print(json.dumps(pinned))
