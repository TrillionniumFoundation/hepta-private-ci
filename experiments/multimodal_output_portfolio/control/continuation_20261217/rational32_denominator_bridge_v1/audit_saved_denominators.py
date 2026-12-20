import hashlib,lzma,zipfile,io,json,math
from fractions import Fraction as F
floor=json.loads(r'''{"accepted_functional_identity":"6d982f3218a6da6edd5dc5d185b3fd4f2d3aa05f74a6b5d64e25d139dca6c664","checkpoint_sha256":"95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2","checks":7041,"floor_measure":"each original training context conditional actual behaviour/chance law","new_model_result":null,"new_protocol_candidate_only":true,"old_strict_B_unchanged":true,"outer_manifest_sha256":"5154238070f4d852691fb9976aed8045073f94b9ba2ea6314a66c92d8dd0bdca","rows":[{"all_canonical_leaf_count":73,"law_denominator":1024,"policy_law_quality_floor":[["1","1"],["49133810081","51137740800"],["17591544487489603","17591649177600000"],["427921927","445644800"]],"positive_count_leaves":73,"tree_identity":{"bytes":100251,"sha256":"89e2e143181080de10668ccbe45e0a60df271aceea6cac4da1b74c18d1fa8a9b"},"tree_name":"calculation/candidate_train/tree_00.json","uniform_canonical_quality_reference":[["1","1"],["14010797011","14582246400"],["250816834507301","250818435540000"],["11201852531","11665797120"]],"video_id":"P06_02"},{"all_canonical_leaf_count":73,"law_denominator":1024,"policy_law_quality_floor":[["1","1"],["11977540861","12784435200"],["3518071737874553","3518329835520000"],["63710889173","68183654400"]],"positive_count_leaves":73,"tree_identity":{"bytes":100313,"sha256":"c6fd898fbafc75cd8366e26e94a629df3187f0ec59df1378407844bc82031281"},"tree_name":"calculation/candidate_train/tree_01.json","uniform_canonical_quality_reference":[["1","1"],["1707726631","1822780800"],["5015998366405807","5016368710800000"],["9083781349","9721497600"]],"video_id":"P09_01"},{"all_canonical_leaf_count":73,"law_denominator":1024,"policy_law_quality_floor":[["1","1"],["15149128709","17045913600"],["703650792276311","703665967104000"],["364460199049","409101926400"]],"positive_count_leaves":73,"tree_identity":{"bytes":100339,"sha256":"090358efcf791b763929c7bdf09c42b4d0c2c5ea7d15dbd153171d1843ffa2f8"},"tree_name":"calculation/candidate_train/tree_02.json","uniform_canonical_quality_reference":[["1","1"],["6479786411","7291123200"],["5016258346990847","5016368710800000"],["25982079587","29164492800"]],"video_id":"P14_03"},{"all_canonical_leaf_count":73,"law_denominator":1024,"policy_law_quality_floor":[["1","1"],["49006426757","51137740800"],["3518076626048963","3518329835520000"],["48593110903","51137740800"]],"positive_count_leaves":73,"tree_identity":{"bytes":100318,"sha256":"638fc2bf9bfa83c107222f4650340c42cd947a82a3570f4aa0510712a1b11635"},"tree_name":"calculation/candidate_train/tree_03.json","uniform_canonical_quality_reference":[["1","1"],["6987265559","7291123200"],["1254001514743571","1254092177700000"],["2309431883","2430374400"]],"video_id":"P08_25"},{"all_canonical_leaf_count":73,"law_denominator":1024,"policy_law_quality_floor":[["1","1"],["229089619","250675200"],["8793701310704423","8795824588800000"],["6240228737","6818365440"]],"positive_count_leaves":73,"tree_identity":{"bytes":100449,"sha256":"07ebc5576279100793bd3eb40af5a8ef758220349426bca0f88b22b2fb922604"},"tree_name":"calculation/candidate_train/tree_04.json","uniform_canonical_quality_reference":[["1","1"],["1332649069","1458224640"],["104482404769499","104507681475000"],["17794360193","19442995200"]],"video_id":"P15_11"},{"all_canonical_leaf_count":73,"law_denominator":1024,"policy_law_quality_floor":[["1","1"],["6114976757","6392217600"],["4395935148481523","4397912294400000"],["389593268447","409101926400"]],"positive_count_leaves":73,"tree_identity":{"bytes":100451,"sha256":"e657fc7e8436a0162cfb1b2259d2616bbf6a4a4d623f8e07d1dc90abbb7ebda8"},"tree_name":"calculation/candidate_train/tree_05.json","uniform_canonical_quality_reference":[["1","1"],["6974895199","7291123200"],["501411138649489","501636871080000"],["1542985019","1620249600"]],"video_id":"P16_02"},{"all_canonical_leaf_count":73,"law_denominator":1024,"policy_law_quality_floor":[["1","1"],["48724696877","51137740800"],["1171657245837541","1172776611840000"],["194430406271","204550963200"]],"positive_count_leaves":73,"tree_identity":{"bytes":100491,"sha256":"79e66788f5549442ea6036a0c1fd0989956a34eb35094d5953dfeb274e34e560"},"tree_name":"calculation/candidate_train/tree_06.json","uniform_canonical_quality_reference":[["1","1"],["1736761733","1822780800"],["5011578423445301","5016368710800000"],["27721512737","29164492800"]],"video_id":"P12_05"},{"all_canonical_leaf_count":73,"law_denominator":1024,"policy_law_quality_floor":[["1","1"],["47743294969","51137740800"],["1099361160423007","1099478073600000"],["127137945157","136367308800"]],"positive_count_leaves":73,"tree_identity":{"bytes":100211,"sha256":"d1b38450a14cab60452f8dab9b4473ae9c32ce631bcbba4e35123d2a6680eaa8"},"tree_name":"calculation/candidate_train/tree_07.json","uniform_canonical_quality_reference":[["1","1"],["425445467","455695200"],["50158330348283","50163687108000"],["9063539101","9721497600"]],"video_id":"P22_105"}],"schema":"hepta.memory-consistent-next-training.fixed-law-floors.v1","scope":"Pure saved quality/count arithmetic; no codec, actor, interval or model executed"}
''')
x=open('.audit_tmp/originals_59_failed_prefix.zip.xz','rb').read()
assert hashlib.sha256(x).hexdigest()=='27a5632dddea320ed38e48bc64d1fa57162f48482e750319930e97e25a82b130'
z=lzma.decompress(x)
assert len(z)==23360175 and hashlib.sha256(z).hexdigest()=='ea21a3415ab3f1cc78d07f63101a8b8bb55ff1d90848827b5dfaca737b10dc67'
def frac(v): return F(int(v[0]),int(v[1]))
def lc(vs): return math.lcm(*(v.denominator for v in vs))
def qp(v): return [str(v.numerator),str(v.denominator)]
report={'schema':'hepta.rational32.saved-tree-denominator-audit.v1','kind':'saved JSON/Fraction only','floor_git':'9f25a11a0e0d1a8afb095de0cc92a9ab815aa225','xz_sha256':hashlib.sha256(x).hexdigest(),'zip_sha256':hashlib.sha256(z).hexdigest(),'model_codec_solver_calls':0,'sources':[],'rows':[],'root_means':[]}
direct=[[] for _ in range(32)]; signed=[[] for _ in range(32)]; terminals=[[] for _ in range(32)]; aliases_checked=0; ties=0; positives=0
with zipfile.ZipFile(io.BytesIO(z)) as a:
 mr=a.read('ARTIFACT_MANIFEST.json')
 assert hashlib.sha1(b'blob '+str(len(mr)).encode()+b'\0'+mr).hexdigest()=='517e156e99424ebc154893fcdf105968db73d5c2'
 manifest=json.loads(mr);pins={p['name']:p for p in manifest['files']}
 assert manifest['complete'] is False and len(a.namelist())==59
 for variant in ('train_baseline','train_candidate'):
  root_keys=[]
  for c,frow in enumerate(floor['rows']):
   name=f'{variant}/tree_{c:02d}.json';raw=a.read(name);pin=pins[name]
   assert len(raw)==pin['bytes'] and hashlib.sha256(raw).hexdigest()==pin['sha256']
   t=json.loads(raw);assert t['video_id']==frow['video_id'] and len(t['leaves'])==73 and len(t['policy_nodes'])==9 and len(t['first_branches'])==8
   assert sum(v['count'] for v in t['leaves'])==1024 and all(v['structural_complete'] for v in t['leaves'])
   root_keys.append(t['policy_nodes'][0]['public_history_sha256'])
   copy=json.loads(raw);copy['payload_storage']['bundle']['name']=f'candidate_train/tree_{c:02d}.payloads.bin'
   rebuilt=(json.dumps(copy,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
   eq=len(rebuilt)==frow['tree_identity']['bytes'] and hashlib.sha256(rebuilt).hexdigest()==frow['tree_identity']['sha256']
   if variant=='train_baseline': assert eq,'original Q3 raw equality'
   report['sources'].append({'variant':variant,'video_id':t['video_id'],'member':name,'bytes':len(raw),'sha256':pin['sha256'],'original_Q3_equal_after_only_bundle_name_change':eq})
   qs=[frac(p['quality']) for p in t['payloads']]
   assert len(qs)==76 and all(0<=q<=1 for q in qs)
   for m in range(4):
    idx=c*4+m;kap=frac(frow['policy_law_quality_floor'][m]);vs=[qs[l['payload_ids'][m]] for l in t['leaves']]
    terminals[idx].extend(vs+[kap])
    root=sum((F(l['count'],1024)*q for l,q in zip(t['leaves'],vs)),F())
    suffix=[];acts=[];seen={}
    for j,branch in enumerate(t['first_branches']):
     ell=t['policy_nodes'][j+1]['integer_counts'];assert sum(ell)==16 and all(n>0 for n in ell)
     av=[sum((vs[k] for k in pair),F())/2 for pair in branch['refine_leaves']]+[vs[branch['stop_leaf']]]
     mean=sum((F(n,16)*q for n,q in zip(ell,av)),F());suffix.append(mean);acts.extend(av)
     key=t['policy_nodes'][j+1]['public_history_sha256'];assert seen.setdefault(key,mean)==mean;aliases_checked+=1
    rav=[(suffix[2*b]+suffix[2*b+1])/2 for b in range(4)]+[vs[0]]
    k=t['policy_nodes'][0]['integer_counts'];assert sum(k)==16 and all(n>0 for n in k)
    assert sum((F(n,16)*q for n,q in zip(k,rav)),F())==root
    if variant=='train_baseline': assert root==kap
    else:
     assert root>=kap
     ties+=root==kap;positives+=root>kap
    allv=vs+[root]+suffix+rav+acts;assert len(allv)==127 and all(0<=q<=1 for q in allv)
    direct[idx].extend(allv+[kap]);signed[idx].extend([q-kap for q in allv]+[F(),(root-kap)/8])
    report['root_means'].append({'variant':variant,'video_id':t['video_id'],'modality':m,'root_quality':qp(root),'kappa':qp(kap),'slack':qp(root-kap)})
  assert len(set(root_keys))==8
  report[variant+'_distinct_public_roots']=8
for idx in range(32):
 c,m=divmod(idx,4);kap=frac(floor['rows'][c]['policy_law_quality_floor'][m]);D=lc(direct[idx]);Ds=lc(signed[idx]);B=lc(terminals[idx]);safe=B*1024;pop=safe*8
 assert all((q*D).denominator==1 for q in direct[idx]) and all((q*Ds).denominator==1 for q in signed[idx])
 assert max(D,Ds,safe,pop)<=2**96
 report['rows'].append({'video_id':floor['rows'][c]['video_id'],'modality':m,'kappa':qp(kap),'kappa_Q32_exact':(kap*2**32).denominator==1,'saved_direct_min_D':str(D),'saved_signed_min_D':str(Ds),'terminal_and_kappa_min_D':str(B),'fixed_H2_all_D16_catalog_sufficient_D':str(safe),'extra_uniform_root_sufficient_D':str(pop),'largest_bit_length':max(D,Ds,safe,pop).bit_length()})
report['alias_checks']=aliases_checked;report['current_exact_ties']=ties;report['current_positive_slacks']=positives
report['global_saved_direct_min_D']=str(math.lcm(*(int(r['saved_direct_min_D']) for r in report['rows'])))
report['global_saved_signed_min_D']=str(math.lcm(*(int(r['saved_signed_min_D']) for r in report['rows'])))
report['global_catalog_sufficient_D']=str(math.lcm(*(int(r['extra_uniform_root_sufficient_D']) for r in report['rows'])))
report['max_row_bit_length']=max(r['largest_bit_length'] for r in report['rows'])
report['Q32_exact_kappa_rows']=sum(r['kappa_Q32_exact'] for r in report['rows'])
report['scope']='127 terminal/node/pre-innovation-action suffix means per row and checkpoint; original95899 and current677d saved complete trees, signed row includes virtual pre-root 1/8 mean; no codec rescoring.'
report['catalog_scope']='Sufficient, not minimal: same fixed terminal quality catalog, independent half-chance, positive D16 actions, depth2; plus optional1/8 initial mixture. No changed generator, arbitrary posterior or infinite horizon.'
report['reader_negative_history']=[{'kind':'reader path-prefix assumption','actual':'Earlier reconstruction inserted parent artifact prefix calculation/ into bundle.name; assert rejected before numerical audit. Actual bundle.name is child-relative candidate_train/...; corrected from saved W format, all8 whole-tree hashes rechecked. No original modified.'}]
print(json.dumps(report,sort_keys=True,separators=(',',':')))
