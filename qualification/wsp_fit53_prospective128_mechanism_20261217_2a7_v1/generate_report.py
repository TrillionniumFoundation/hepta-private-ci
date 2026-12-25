"""Publish descriptive summaries from the already saved exact diagnosis."""
from pathlib import Path
from fractions import Fraction as F
import gzip,json
from saved_core import canonical,sha,unpack
ROOT=Path(__file__).resolve().parent
def read(path):
    raw=(ROOT/path).read_bytes();return json.loads(gzip.decompress(raw) if path.endswith('.gz') else raw)
def save(path,value):
    with (ROOT/path).open('xb') as handle:handle.write(canonical(value)+b'\n')
def main():
    summary=read('output/SUMMARY.json');reach=read('reach_output/SUMMARY.json')
    cases=read('output/ROOT_LOSS_CASES.private.json.gz')
    fees={r['world']:r for r in read('reach_output/DETAILS.private.json')}
    roots=[]
    for case in cases:
        bylaw=case['root_cases']['robust_f32'];ind=bylaw['independent'];learn=bylaw['learned']
        first=ind['first_difference']['frontier'];tick=ind['first_difference']['first_tick']
        changes=sorted({(x['parent_action'],x['candidate_action']) for x in first if x['tick']==tick})
        root={'world':case['world'],'first_tick':tick,'first_action_changes':changes,
            'independent_delta':ind['decomposition']['delta'],'learned_delta':learn['decomposition']['delta'],
            'independent_positive':ind['decomposition']['positive_contributions'],
            'independent_negative':ind['decomposition']['negative_contributions'],
            'BP_independent_delta':case['root_cases']['raw_autograd_f32']['independent']['decomposition']['delta'],
            'BP_learned_delta':case['root_cases']['raw_autograd_f32']['learned']['decomposition']['delta'],
            'fee_reward_decomposition':fees[case['world']]['relative_to_parent']}
        roots.append(root)
    summary['root_loss_table']=roots;summary['existing_policy_root_reach']=reach
    summary['local_continuation_check']=read('LOCAL_CONTINUATION_CHECK.json')
    summary['independent_certificate_review']=read('independent_review/REVIEW.json')
    normalized=read('independent_review/NORMALIZED_SEPARATION_BOUND.private.json')
    summary['normalized_unavoidable_max_law_deficit_range']=[normalized['minimum_bound'],normalized['maximum_bound']]
    summary['global_objective_limits']={
        'all_state_joint_dominance_impossible_at_certified_states':True,'root_only_impossibility':False,
        'every_certified_and_gate_loss_state_has_zero_reach_under_existing_four_policies':True,
        'minimum_head_L2_is_not_compute_saving_or_root_utility':True,
        'all_edited_F32_files_changed_words':244,'free_state_policy_nonempty_is_not_network_realisability':True}
    save('PUBLIC_MECHANISM_SUMMARY.json',summary)
    names={0:'STOP',1:'WAIT',2:'READ',3:'REPAIR',4:'SUBMIT_0',5:'SUBMIT_1'}
    lines=['# 新128的机制诊断：Continuation Q、门控保守性与不可兼得的全状态目标','',
        '日期：2026-12-17（America/New_York）。全部操作只读取已经保存的128世界、原预测和完整精确值。没有新增Actor、世界、训练、参数编辑、策略DP或alpha。原实验冻结与结果见 [ec1cc0d9](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/ec1cc0d9838cf5f8954ea24d8d12ed0f61a2b4c8)。','',
        '**11个受损根主要是后续读取时机和信息价值排序错误，另有一个终止Belief翻转。** 12个状态的双law价值包络共同可行集为空，其中11个终止状态有排除随机策略的精确分离证书；这些结论限制全状态共同支配，不能用来否定根收益改进。','',
        '## 全部11个受损根','',
        'robust与parent的根动作全部相同。表中时间是根出发共同前缀首次分歧；正负贡献是候选访问概率乘以父策略延续优势，逐项有理数相加精确等于根差。没有只看根动作，也没有只保留最大的坏例子。','',
        '| 世界 | 首次tick / 动作 | independent根差 | learned根差 | independent正贡献 | independent负贡献 | raw BP independent根差 |',
        '|---|---|---:|---:|---:|---:|---:|']
    for row in roots:
        change=', '.join(names[a]+'→'+names[b] for a,b in row['first_action_changes'])
        vals=[row[k]['value'] for k in ['independent_delta','learned_delta','independent_positive','independent_negative','BP_independent_delta']]
        lines.append('| '+row['world']+' | '+str(row['first_tick'])+' / '+change+' | '+' | '.join(f'{v:+.9f}' for v in vals)+' |')
    lines += ['','首次有害分歧分为8个WAIT→READ、2个READ→WAIT、1个SUBMIT_0→SUBMIT_1，发生在tick2–6。它们不是一律过度读取：iid_41跳过最后一次有价值读取，ood_10把便宜读取推迟成更贵读取。简单禁止READ会继续犯另一类错误。','',
        'iid_35两笔READ负贡献约−0.10285348和−0.10541317，仅有约+0.00022210提早提交收益抵消；ood_06也有+0.00259822节省等待收益，但不足以抵消−0.03628246读取损失。iid_30中raw BP共享初始坏决定，却由后续改进贡献+0.09793570，抵消−0.03569105后根差为+0.06224465。局部负优势不等于整个候选必坏。','',
        '## 收益与费用的独立恒等式','',
        '已有策略访问下，终止收益期望减转移费用期望精确等于保存根值。以下为independent的robust−parent，learned完整分解保存在公共JSON。费用采用原图实际二进制64词；名义read/repair/latency与实际费用的舍入残差另列，没有抹成零。','',
        '| 世界 | 终止收益变化 | 总费用变化 | 净根值变化 |','|---|---:|---:|---:|']
    for row in roots:
        d=row['fee_reward_decomposition']['independent']['robust_f32']
        lines.append('| '+row['world']+' | '+' | '.join(f"{d[k]['value']:+.9f}" for k in ['terminal_reward','total_fee','value'])+' |')
    lines += ['',
        '三个时点问题很具体。iid_20在tick3用delay2/价格0.12，与tick4用delay1/价格0.03都在tick5完成；终止收益完全相等，却多付0.09。iid_57在tick4的0.12/delay2与tick5的0.03/delay1都于tick6完成，在访问概率约0.19954131的分支多付0.09。ood_10相反：tick4的0.01/delay2被改成WAIT，后来支付tick5的0.18/delay1，同在tick6得到信息，却多付0.17；分支概率约0.41256503。','',
        'iid_05多付0.12，终止收益变化仅约10^-14量级；iid_46新增信息收益约0.101214，小于0.12读取费。iid_41节约约0.014204读取费，却损失约0.088352终端收益。iid_30费用减少约0.073700仍抵不过约0.109391终端收益减少。端到端收益不能由读取次数或校准误差单独代替。','',
        '这是保存模型内的动作/成本机制，不是隔离W1、Q、Belief参数的随机因果实验。同完成时刻的解析约束仍须核对current-at-due观测、失败分布、budget、合法性、后续可见状态与控制器行为；不能只改当前动作就假定下一步自动采用更便宜计划。','',
        '## 唯一终止方向翻转','',
        'iid_40状态347的到达概率约0.0064。parent Belief=0.49933230，robust=0.50108929，raw BP=0.49740069；两law目标后验为0.48461661与0.48149306。robust将SUBMIT_0改成SUBMIT_1，条件价值差约−0.06153354，传播成independent根损失−0.000393815。Call/Put对应同一Belief logit的互反分数，不是两条可独立任意修补的terminal head。','',
        'raw BP在该世界还避免另一分支的末期REPAIR，最终根差为正；它在其他世界也产生更多根损害。证据支持分别报告机制与权衡，不支持任一方法的通用优越性。']
    lines += ['','## gate为何会降低raw提案的部分状态价值','',
        '| law | 比raw差的状态 | 当前已回退 | 当前动作未变、由下游传播 | 直接回退中另一law否决 | 直接回退中局部负优势被raw未来补足 |',
        '|---|---:|---:|---:|---:|---:|']
    for law,row in summary['gate_loss_summary'].items():
        keys=['negative_states','overridden_here','same_current_action_downstream_loss','current_own_one_step_pass_other_law_veto','current_local_negative_fully_compensated_by_raw_future']
        lines.append('| '+law+' | '+' | '.join(str(row[k]) for k in keys)+' |')
    lines += ['',
        '全部37个law-state中的raw完整价值本来都严格高于parent。大多数直接损失是另一套law否决，例如某套law偏向SUBMIT_1、另一套偏向SUBMIT_0；原gate保证parent，无法同时保住互相冲突的收益。21个law-state则当前动作完全没改，损失从下游回退传播回来。','',
        'ood_34状态95展示另一种可修的保守性：READ在parent延续下的优势约−0.0196，raw后续改进贡献分别约+0.09287550/+0.07924944，得到完整增益+0.07327550/+0.05964944。仅用parent未来的一步检查拒绝了整组有效决策。','',
        '再只读代入现有gate后继值，Q_gate_future(READ)−V_gate在两law仍分别为+0.07327550/+0.05964944。它满足以已验证后继值倒推的更宽充分条件，可保留组合收益；本次仅算公式，没有构造或运行新策略，也没有把这条状态动作表编译成共享权重。','',
        '## 双law包络：可行性必须先于权重搜索','',
        '取W_l=max(V_parent_l,V_robust_l)，要求共同动作满足Q_l^W≥W_l。单law集合必非空；所有状态的共同集合都非空时，有限DAG归纳给出完整状态策略的双基线支配。实际57,981状态有12个共同空集，落在8个世界，其中11个为终止状态。所有空集都满足两law对parent/raw严格反向排序。','',
        '11个终止状态存在显式λ≥0、λ非零，使每个合法动作都有Σλ_l(r_l−W_l)<0。任意随机混合仍严格为负，因此增加训练或换更大网络也不能满足该状态的同一组支配承诺。归一化得到任何混合至少在一套law亏损δ，下界从0.0004264951到0.0207911417。逐项精确证书在私有包；独立审核重算74条动作-law约束并通过11个分离证书。','',
        '唯一非终止空集是iid_17状态31：independent允许SUBMIT_1，learned允许WAIT。这只否定当前W构造的充分条件，不证明一般全局无解；后继中两基线都未采用的更好动作，原则上可能将实际后继值推高于W。符号反例见独立理论报告。']
    lines += ['','## 不可行证书不否定根目标','',
        '只读访问传播给出一个关键事实：12个空集状态和37个gate损失law-state，在对应world固定root下，parent、robust、raw BP、gate四策略及两law的访问概率全部精确为零。它们限制全状态承诺，没有造成这批既存根收益损失，也不能证明根NDU无法继续改进。未来改变策略或初始状态后可能变得可达，不能永久忽略。','',
        '访问传播覆盖21个保存图、168次已有策略前向概率传播，不是新策略价值DP。独立审阅另外用正概率边的Boolean可达性核验244个state-law-policy声明，未借用本报告概率结果。','',
        '## 特征与物理域分布','',
        '54份关键状态特征记录保留43个原public features、33维mass、9维bank及全部保存q/belief，不重跑网络。IID的8个坏根世界与56个其余世界，总duration均值为2.15625/2.16518，reliability均值为0.74583/0.74643；错误并非只发生于一个明显越界的物理域。坏根覆盖prior_distance的0.125、0.375、0.75全部三档。','',
        'OOD只有3个坏根世界，duration均值4.33333而其余61个为5.19262，read_price均值0.06667/0.09175，reliability均值0.79444/0.75328。这些只是已曝光的描述性分布，不能据3个世界生成泛化阈值或因果结论。完整每域每组均值/范围保存在JSON。','',
        '## 对全局目标与下一步修复的约束','',
        '1. 先明确实际目标：最小head距离、固定状态保值、根期望效用与实际算力不同。所有编辑F32文件都改变244词、矩阵尺寸不变；L2小不代表推理FLOPs或训练墙钟减少。本次只分析已保存finite-model期望效用，不把它自动等同live NDU。','',
        '2. Continuation Q应处理信息到达时刻与价格的联合结构。上述三个同due时点错误支持建立有条件的解析时序约束；宏动作必须绑定随后操作及状态等价证据。只压低所有READ或仅按预算限制读取不能解决双向排序错误。','',
        '3. 状态门控应区分parent一步优势与完整后续价值。倒推时用已验证后继值构造条件可以保留ood_34的组合收益；跨law终止冲突则需要明确风险目标或law优先级，不能要求不可能的逐状态双支配。任何修改仍应独立冻结与验证。','',
        '4. 完整状态策略可行不等于固定196头可实现。只有最终score输入、解析偏置、legal mask与tie规则相同，才必须共享确定性argmax并对safe集合求交；不同mask可由同一score排序产生不同动作。即便这些别名组可行，还需联合权重排序可实现性与F32余量证明。','',
        '5. 未知环境仍缺可信law/价值误差范围。两套保存law不是统计置信区域。本轮不补抽世界、不改alpha，不把这些已曝光诊断再称fresh验证。','',
        '## 成本、独立复核与证据','',
        '主诊断8.6977秒：128归档、57,981状态、463,848次保存Bellman直接代入、173,943次保存first-legal argmax、57,981个原gate规则核对、434,922条包络action-law检查、549次已有策略占用展开与44次共同前缀展开。可达性/费用补充0.8651秒，21图/168次已有策略占用展开。全部为保存证据的计算，没有新Actor、训练、solver、世界、策略价值DP或alpha。','',
        '独立审核另重算12空集/11分离证书，并补全全状态/根目标、可见表示/固定参数可实现性的理论边界。它对剩余57,969个非空集合只核对位图计数，没有宣称独立数值重算所有集合；Boolean审核也没有复核21世界费用数值。','',
        '完整私有包包含11坏根路径和完整正负贡献、37个gate损失law-state、12空集及11精确分离证书、全部集合位图、可达性/费用明细、读取清单、源码与独立复核。原始128完整图及模型依赖先前已保存证据包，身份在ORIGINAL_EVIDENCE_DEPENDENCY.json绑定；本包没有再次复制全部私有checkpoint。']
    with (ROOT/'MECHANISM_AND_OBJECTIVE_RESULT_ZH.md').open('x') as handle:handle.write('\n'.join(lines)+'\n')
    print(json.dumps({'root_rows':len(roots),'report_sha256':sha((ROOT/'MECHANISM_AND_OBJECTIVE_RESULT_ZH.md').read_bytes()),
        'public_summary_sha256':sha((ROOT/'PUBLIC_MECHANISM_SUMMARY.json').read_bytes())}))
if __name__=='__main__':main()
