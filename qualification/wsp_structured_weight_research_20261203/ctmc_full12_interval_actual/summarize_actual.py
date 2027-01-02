"""Read stored complete12 certificates and prepare aggregate-only publication.
No physical formula, interval propagation, matrix product, model or DP replay.
"""
from pathlib import Path
from fractions import Fraction
import hashlib
import json
import shutil
import zipfile

ROOT=Path(__file__).parent
OUT=ROOT/'safe_publication'


def pin(path):
    raw=path.read_bytes()
    return {'path':str(path),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def frac(record):
    return Fraction(int(record['numerator']),int(record['denominator']))


def decimal_upper(x,digits=6):
    if x==0:return '0'
    assert x>0
    n,d=x.numerator,x.denominator
    e=len(str(n))-len(str(d))
    def at_least_power(exponent):
        return n>=d*10**exponent if exponent>=0 else n*10**(-exponent)>=d
    while not at_least_power(e):e-=1
    while at_least_power(e+1):e+=1
    quantum=e-digits+1
    a,b=(n,d*10**quantum) if quantum>=0 else (n*10**(-quantum),d)
    coefficient=-((-a)//b)
    s=str(coefficient)
    return s[0]+('.'+s[1:] if len(s)>1 else '')+'e'+str(quantum+len(s)-1)


def dyadic_upper(x):
    if x==0:return {'exact_zero':True}
    assert x>0
    n,d=x.numerator,x.denominator
    e=n.bit_length()-d.bit_length()
    if (n>d*(1<<e) if e>=0 else n*(1<<(-e))>d):e+=1
    return {'exact_zero':False,'upper_bound':'2^'+str(e),'exponent':e}


def main():
    assert not OUT.exists()
    result_path=ROOT/'actual_v1/scientific/RESULT.json'
    assert pin(result_path)['sha256']=='1e7c13a0cd7ea04a32c409c62469490d0384ad37b679f294f9e2270de6799cd5'
    result=json.loads(result_path.read_bytes())
    owner=json.loads((ROOT/'OWNER_STDOUT.actual_v1.raw').read_bytes())
    outer=json.loads((ROOT/'OUTER_TOOL_RECEIPTS.actual_v1.json').read_bytes())
    assert result['all_gates_pass'] and owner['qualification_pass'] and owner['complete_evidence']
    assert owner['output_directory_fsync_after_receipt_passed'] and owner['receipt_write_success']
    assert outer['completion']['exit_code']==owner['child_exit_code']==0
    assert owner['stdout_complete_CPU_including_first_receipt_write']<=60
    assert owner['stdout_wall_including_first_receipt_write']<=90
    assert result['source']==pin(ROOT/'interval_table_gate.py')
    assert owner['owner_source']==pin(ROOT/'run_interval_once.py')
    max_physical=max(frac(g['value']) for g in result['physical_gates'] if g['name'].startswith('physical_error_'))
    max_physical_width=max(frac(g['value']) for g in result['physical_gates'] if g['name'].startswith('physical_width_'))
    max_q=max(frac(g['epsilon_Q_norm_inf_upper']) for g in result['generators'])
    max_q_mass=max(frac(g['exact_stored_row_sum_max_abs']) for g in result['generators'])
    max_q_width=max(frac(g['value']) for q in result['generators'] for g in q['gates'] if g['name']=='Qstar_row_width')
    def table_bound(table,name):return frac(next(g['value'] for g in table['gates'] if g['name']==name))
    columns=('stored_table_row_mass_defect','stored_table_to_exp_stored_Q','stored_table_to_exp_raw_ideal_Q','exp_reference_row_width')
    maxima={name:max(table_bound(t,name) for t in result['tables']) for name in columns}
    rows=[]
    for table in result['tables']:
        assert table['all_gates_pass'] and all(g['pass'] for g in table['gates'])
        rows.append({'drive':table['drive'],'duration':table['duration'],
            'all_gates_pass':True,'stored_entries_strictly_positive':frac(next(g['minimum'] for g in table['gates'] if g['name']=='stored_entries_nonnegative'))>0,
            **{name+'_decimal_upper':decimal_upper(table_bound(table,name)) for name in columns}})
    summary={'schema':'ctmc-original-full12-safe-aggregate-v1','status':'COMPLETE_ALL12_WITHIN_FIXED_INTERVAL_GATES',
        'source_result':pin(result_path),'source_program':pin(ROOT/'interval_table_gate.py'),
        'owner_source':pin(ROOT/'run_interval_once.py'),'frozen_protocol':pin(ROOT/'PROTOCOL_FROZEN.json'),
        'actual_original_model_sha256':'84c4386d0c8725959da10862cdfaad73b654b80e908f3de8d2383530767a38ac',
        'actual_cce6_model_sha256':'cce6d9e9a1b9a2f17c2fbe3668fedccdaba6de3499d32bb3bd737c656efd9c1b',
        'all_core_typed_words_equal_between_models':True,'only_Q147_changed_between_models':True,
        'table_count':12,'shape':[33,33],'all_stored_table_entries_strictly_positive':all(t['stored_entries_strictly_positive'] for t in rows),
        'decimal_bound_format':'Each reported positive bound is rounded UP by exact rational arithmetic to at least six significant decimal digits; no float approximate field used for a proof.',
        'max_physical_error_decimal_upper':decimal_upper(max_physical),'physical_width':dyadic_upper(max_physical_width),
        'max_Qstored_to_Qstar_norm_inf_decimal_upper':decimal_upper(max_q),
        'max_exact_Qstored_row_sum_defect_decimal_upper':decimal_upper(max_q_mass),'Qstar_width':dyadic_upper(max_q_width),
        'maxima_decimal_upper':{k:decimal_upper(v) for k,v in maxima.items()},'tables':rows,'work':result['work'],
        'cost':{'waited_child_CPU_seconds':owner['waited_child_CPU_seconds'],
            'owner_CPU_through_first_receipt_write':owner['stdout_owner_CPU_including_first_receipt_write'],
            'combined_CPU_through_first_receipt_write':owner['stdout_complete_CPU_including_first_receipt_write'],
            'wall_through_first_receipt_write':owner['stdout_wall_including_first_receipt_write'],
            'final_print_exit_tail':'Not in self snapshot; original outer exit0 retained. No false zero assigned to the tail.'},
        'complete_artifact_count':22,'crc_and_sha_verified_archive_members':owner['archive']['verified_member_count'],
        'archive':{k:v for k,v in owner['archive'].items() if k!='members'},
        'scope':result['scope'],'qualified_target':'Original learned raw8 finite CTMC mathematical implementation, not environmental truth identification or continuous Brownian first passage.',
        'full_actual_library_file_id':'libfile_fde3_f-4f5fb63c56288191beb358f8caa9eb64_2a707b49f4e88191b36ca8a6f555e3a2',
        'final_owner_receipts_library_file_id':'libfile_fde3_f-2f82cfc5a9a48191a6458952ce193bbf_2a707b49f4e88191b36ca8a6f555e3a2',
        'publication_contains_model_or_matrix_arrays':False}
    OUT.mkdir()
    (OUT/'SUMMARY.json').write_text(json.dumps(summary,sort_keys=True,indent=2)+'\n')
    lines=['# cce6 原物理核到全部 12 张转移表：严格区间验证通过','',
        '**12/12 张表完整通过预先固定的误差门。** 这一次验证覆盖三个 drive、四个 duration、全部 13,068 个表元素，实际完整计费为 7.701932 CPU 秒、7.694069 wall 秒。没有神经前向、训练、策略价值 DP、新世界或参数修改。','',
        '本次验证闭合的是“当前模型 raw 参数 → 理想有限 CTMC → 原存储 generator/table”的数值实现链。它不证明学习到的 raw 参数等于真实环境 law，也不把小表误差直接当成策略动作或 NDU 根值不变。','',
        '## 原件与数值方法','',
        '完整原训练归档的 3,550 个成员先逐字核验。原 fit11 模型 84c4386d… 与当前 cce6d9e9… 的整个物理 core（raw、physical、三个 generator、十二张表）按 F64 字完全相同；差异恰在 Q147，B49 与 trunk 不变。原源码构造确定 learn_boundary=True，使用学习后的 raw0。','',
        '原导出声明 Python 3.12.14 / NumPy 2.3.5 / Torch 2.15.0+cpu，但未留完整 Torch 后端二进制 pin。因此本轮使用独立整数向外区间：2048-bit 实式/Gaussian、192-bit uniformization、严格无限尾界和 semigroup；不冒充逐字重放原 Torch。','',
        '存储 generator **没有**被假定为精确 Markov。程序独立计算其精确行和缺陷和对数范数上界，再以 Duhamel 界桥接到严格守恒、非负的理想实数 CTMC。原表没有被归一化、裁剪或更换。','',
        '## 最大严格上界','',
        '| 比较量 | 向上舍入的上界 |','|---|---|',
        '| 存储 physical 到 raw 实式，逐量绝对误差 | '+decimal_upper(max_physical)+' |',
        '| 存储 Q 到理想 Q，row-infinity 范数 | '+decimal_upper(max_q)+' |',
        '| 原 Q 精确行和缺陷 | '+decimal_upper(max_q_mass)+' |',
        '| 原表精确行质量缺陷 | '+decimal_upper(maxima['stored_table_row_mass_defect'])+' |',
        '| 原表到 exp(t Qstored)，row-infinity 范数 | '+decimal_upper(maxima['stored_table_to_exp_stored_Q'])+' |',
        '| 原表到 exp(t Qideal)，包含 generator 桥 | '+decimal_upper(maxima['stored_table_to_exp_raw_ideal_Q'])+' |',
        '| 指数参考区间 row-infinity 宽度 | '+decimal_upper(maxima['exp_reference_row_width'])+' |','',
        '所有原表元素严格为正。physical 和理想 Q 的部分显示用 float 近似值下溢成 0；完整证书的整数分子并非零，所有门使用精确有理数。其最大区间宽分别不超过 '+str(summary['physical_width'].get('upper_bound'))+' 和 '+str(summary['Qstar_width'].get('upper_bound'))+'，这里不将下溢显示解释为零误差。','',
        '## 全部表结果','',
        '| drive | duration | 行质量缺陷上界 | 到 exp(t Qstored) 上界 | 到 exp(t Qideal) 上界 |','|---:|---:|---:|---:|---:|']
    for row in rows:
        t=row['duration'];duration=str(Fraction(t['numerator'],t['denominator']))
        lines.append('| '+str(row['drive'])+' | '+duration+' | '+row['stored_table_row_mass_defect_decimal_upper']+' | '+row['stored_table_to_exp_stored_Q_decimal_upper']+' | '+row['stored_table_to_exp_raw_ideal_Q_decimal_upper']+' |')
    lines += ['', '## First-Passage 与 reset 的范围','',
        '本模型是31格 active 状态加两个指数恢复 refractory 状态的有限 CTMC。一次外部 dt 的完整矩阵指数包含任意多次触边、恢复和再注入。时刻 dt 的 refractory 占用不是“此前曾触边”的首次到达 CDF；早先触边的质量可以已经恢复回 active。程序的严格尾界覆盖无限级数，不把有限截断当成物理上最多固定次 reset。外层 REPAIR 动作依旧是另一套 broken/预算/费用语义。','',
        '本结果没有升级为连续空间 Brownian 首达精度、任意年龄依赖恢复 law、真实市场状态充分性、一般递归 ratio NDU 或部署采纳证书。当前收益负结果和所有六臂、12投影结果都保留，本次没有选模。','',
        '## 完整性与成本','',
        '实际132次33×33区间矩阵乘法、64次Gaussian CDF、3267个generator entry检查和13068个table entry检查，均吻合冻结计数。完整22个科学文件、48个归档成员已逐字/CRC核验，归档与输出目录按协议fsync。最终验收同时使用原外层exit0和完整stdout尾部成本/目录fsync字段，不只读取较早的EXTERNAL_COST快照。','',
        '7.104736秒为完整waited科学子进程CPU，0.597196秒为owner到首次完整收据写入的CPU，合计7.701932秒。最后stdout序列化/flush和进程退出不在该self快照内；保留原外层退出，不给这段未知尾部补造零成本。只读恢复最初的base64换行格式失败也保留，失败成本未知，未发生科学执行。','',
        '科学RESULT SHA256：`1e7c13a0cd7ea04a32c409c62469490d0384ad37b679f294f9e2270de6799cd5`。源码、协议、数学推导、聚合摘要和完整原件定位一并提供；安全发布子集不包含模型、raw数组、私有矩阵或逐格质量。','']
    (OUT/'README_ZH.md').write_text('\n'.join(lines))
    copies={name:ROOT/name for name in ['interval_table_gate.py','run_interval_once.py','PROTOCOL_FROZEN.json',
        'ROOT_APPROVAL_FULL12.json','TABLE_INTERVAL_METHOD_FOR_REVIEW_ZH.md','SOURCE_AND_IDENTITY_AUDIT_ZH.md',
        'RAW8_GAUGE_NOTE_ZH.md','OWNER_DURABILITY_ONLY.diff','FREEZE_APPROVAL_ONLY.diff',
        'FINAL_EXECUTION_BINDING.actual_v1.json','OUTER_TOOL_RECEIPTS.actual_v1.json']}
    copies['OWNER_FINAL_STDOUT.raw']=ROOT/'OWNER_STDOUT.actual_v1.raw'
    copies['EXTERNAL_COST_SNAPSHOT.json']=ROOT/'actual_v1/EXTERNAL_COST.json'
    copies['RECOVERY_FORMAT_FAILURE.json']=ROOT/'recovery_format_history/FAILURE_RECORD.json'
    copies['RECOVERY_COST_SNAPSHOT.json']=ROOT/'original_training_recovered_v1/RECOVERY_COST.json'
    for name,path in copies.items():shutil.copyfile(path,OUT/name)
    shutil.copyfile(Path(__file__),OUT/'summarize_actual.py')
    manifest={'schema':'ctmc-full12-safe-publication-manifest-v1','contains_model_or_matrix_arrays':False,
        'files':{x.name:pin(x) for x in sorted(OUT.iterdir()) if x.is_file()},
        'full_evidence':summary['archive'],'source_result':pin(result_path)}
    (OUT/'MANIFEST.json').write_text(json.dumps(manifest,sort_keys=True,indent=2)+'\n')
    archive=ROOT/'CTMC_FULL12_SAFE_PUBLICATION_v1.zip'
    assert not archive.exists()
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for x in sorted(OUT.iterdir()):z.write(x,x.name)
    print(json.dumps({'safe_zip':pin(archive),'readme':pin(OUT/'README_ZH.md'),'summary':pin(OUT/'SUMMARY.json'),
        'physical_width':summary['physical_width'],'Q_width':summary['Qstar_width'],
        'maxima':summary['maxima_decimal_upper'],'new_scientific_computation':0},sort_keys=True))


if __name__=='__main__':main()
