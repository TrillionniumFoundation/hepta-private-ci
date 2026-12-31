"""Persist a paper/source peer; never import or evaluate the candidate."""
from pathlib import Path
import ast
import hashlib
import json

W = Path('/workspace/scratch/ca8ebade3ce1')
B = Path(__file__).resolve().parent
SOURCE = W / 'root_persistent/approximate_belief_policy_source_v1'
FREEZE = SOURCE / 'SOURCE_FREEZE_V1.json'
EXPECTED_FREEZE = '90bf8020b960d2afcd8c41e1f494538ca29e1a642ae186569aced5d0c02b7b97'


def pin(path):
    data = path.read_bytes()
    return dict(path=str(path), bytes=len(data), sha256=hashlib.sha256(data).hexdigest(),
                lines=len(data.splitlines()))


def save(name, value):
    raw = (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n').encode()
    with (B / name).open('xb') as stream:
        stream.write(raw)
    return pin(B / name)


frozen = pin(FREEZE)
assert frozen['sha256'] == EXPECTED_FREEZE
declared = json.loads(FREEZE.read_bytes())['files']
before = [pin(Path(row['path'])) for row in declared]
assert before == declared
ast_rows = []
for row in before:
    path = Path(row['path'])
    if path.suffix == '.py':
        tree = ast.parse(path.read_text(), filename=str(path))
        ast_rows.append(dict(path=str(path), ast_nodes=sum(1 for _ in ast.walk(tree)),
                             parsed_only=True, imported=False, executed=False))
assert len(before) == 8 and len(ast_rows) == 1

CHECKS = [
 ('M01', '§1、§7：任务和命题范围',
  '两个有限模型共用可见历史、合法动作、揭示与评分时点、实际算子数。结果是同任务模型比较；不是自然联合核已识别，也不是连续动作或神经全局训练定理。'),
 ('M02', '§1：完整共同策略类',
  'π 是固定的完整历史到动作映射。同一 h 在两模型选择同一动作；两模型各自最优 π 可以不同。用于上确界比较的类必须完全相同，不能把一个模型的受限序列规划与另一个模型的全部反馈比较。'),
 ('M03', '§1、§4：可见状态与历史费用',
  'S 必须保留费用、终值、时钟、版本与合法性所需的可见历史。只保留 hidden belief 而丢失预算或承诺不能调用式 (15)。当前文本已明确 S 的扩充及共同动作/预算条件。'),
 ('M04', '§1：联合核和随机费用',
  '每次 K 输出联合 (x′,s′,o)，不把模态边际相乘。当前证明的 c(h,a) 是确定费用；随机费用若改变净 continuation 的联合律，不能仅代入其均值。正文的随机费用警示不构成已经证明的一般随机费用扩展。'),
 ('M05', '§1、式 (3)：共同盒和固定时钟',
  '终值在 [−M,0]，每次 backup 明确定义 clip，故两模型全递归值均留在盒中。H 是相同的实际 backup 数；额外零费 backup 通常改变目标。支持失配处的终止/fallback 仍受本共同时钟合同约束，不能据 §5 跨到任意提前停止。'),
 ('M06', '式 (3)–(4)：全局逆和 C',
  'h′(u)=1+ρ+λ tanh(u)≥1+ρ−λ>1。h 在实轴严格增且两端分别趋于正负无穷，因此逆全局存在并为 C-Lipschitz；再 clip 保持单调且不增该常数。未把不同 profile 的逆误差算作此 C 界。'),
 ('M07', '引理1：Φ 的偏导',
  '∂ν/∂v_j=2p_j(v_j−μ)，所以 ∂Φ/∂v_j=p_j[1−β(v_j−μ)/√(1+ν)]。βM≤1 给非负，求和为 1；p_j=0 时偏导也为 0，不要求正质量下界。'),
 ('M08', '式 (5)：加权 l1 常数',
  '盒内 |v_j−μ|≤M，故每个偏导至多 (1+βM)p_j=κp_j。沿 v 到 w 的盒内线段积分给 κΣp_j|v_j−w_j|；权重在该比较中固定为同一个 p。'),
 ('M09', '式 (5)、(8)：sup 常数',
  '偏导非负且和为 1，沿同一线段得到 sup 范数常数 1。经 h 的逆为 C。因此同 law 的 continuation/费用比较以及后续反馈传播不必额外乘 κ。'),
 ('M10', '引理2：均值的 TV 界',
  '采用 TV=½l1。值域长度≤M 的函数期望差≤M·TV，不多乘或漏乘 2。这个界对零支持与有重合值的子结果均适用。'),
 ('M11', '引理2：方差的 TV 界',
  'Var_p(v)=min_{t∈[−M,0]}E_p(v−t)²。对每个 t，平方值域长度≤M²，故两期望差≤M²TV；对两个最小值分别代入对方的极小点，得到绝对方差差同界。'),
 ('M12', '式 (6)：L 的常数',
  'sqrt(1+x) 在 x≥0 的导数≤1/2，结合前两项给 L=M+βM²/2。β≥0 已显式假设。此为有限 law 的确定性比较，不是采样置信界。'),
 ('M13', '式 (7)：加权方向和分解',
  '先比较 Φ_p(v) 与 Φ_p(w)，再比较 Φ_p(w) 与 Φ_q(w)，即可保持加权方向为 p。经同费用、逆和 clip 得式 (7)；这正是随后沿真实 P 展开所需的方向。'),
 ('M14', '引理3：正质量历史',
  '记 u=P(h),v=Q(h)，由 u(p−q)=(up−vq)+(v−u)q，取半 l1 并用 Σq=1，得到 uTV(p,q)≤½Σ_y|P(hy)−Q(hy)|+½|u−v|。按 h 求和正好为 D_{k+1}+D_k。'),
 ('M15', '引理3：零支持处理',
  'v=0,u>0 时右侧恰为 u，左侧不超过 u；u=0 时左侧为 0。占位须是预先规定的合法概率分布，不能在真实观察后新增权限。此界不主张逐路径后验稳定。'),
 ('M16', '引理4：受控耦合',
  '先最大耦合初始 hidden state；在 hidden state 和可见历史仍匹配时，完整 π 给同动作，故联合下一步失配条件概率≤η_k。首次失配并合界为 δ0+Ση_i；投影至可见前缀不增加 TV。无需失配后重新耦合。'),
 ('M17', '式 (10)：m0 与统一性',
  '初始可见输入/s0 相同，故 D0=0，不能误把 δ0 加到 m0。k≥1 的 m_k 使用 min(1,δ0+Σ_{i<k}η_i)。核上界对覆盖的所有状态动作统一，故同一个 m_k 同时适用于全部完整策略。'),
 ('M18', '定理5：逐层展开',
  'e(h)≤CL·TV(p_h,q_h)+rΣp_h(y)e(hy)，共同终端令 e(h_H)=0。展开后第 k 层权重正是 P_k^π、系数 CLr^k；用引理3和4得到式 (11)，没有额外初始或终端层。'),
 ('M19', '定理5：off-support 递归',
  'Q-null/P-positive 历史上的比较递归可按预先规定的合法占位延伸；其值不改变 Q 根值，并始终在盒内。式 (9) 对这些分支已收费为其 P 质量。核/策略仍须在实际要比较的支持和后继上定义，未定义状态不能借此补成合法。'),
 ('M20', '推论6：费用和终值的三角分解',
  '插入中间模型 (K,ĉ,Ĝ)：先在固定 K 下改费用/终值，逐层用 C 得 ΣC^{k+1}d_c,k+C^H d_G；再于共同 ĉ/Ĝ 下换 K。中间终值同盒且 backup 自带 clip，故三角分解合法，费用项无需 r。'),
 ('M21', '式 (13)：两次统一值误差',
  '对真实最优 π* 和实际 π̂ 分别使用统一值误差，再插入 Uhat*−Uhat^π̂≤ε_plan，得到 2E+ε_plan；非负来自同一合法完整类的最优性，两值盒宽给最终 min(M,·)。'),
 ('M22', '§3–4：有限取得与两个 sup',
  '有限时域、有限观测与有限非空动作给有限个完整确定策略。单调 backup 允许逐历史 first-max 构造；|sup f−sup g|≤sup|f−g| 不新增因子 2。固定首动作的共同子类亦如此。'),
 ('M23', '式 (14)–(15)：Λ_m 和终端',
  '只改初始 belief、η_i=0 时，第一项 m1+m0≤δ，后续 m_{j+1}+m_j≤2δ，恰得 CL(1+2Σ_{j=1}^{m−1}r^j)δ。m=0 的 Λ0=0 依赖终端 G 仅取可见记录；未揭示 hidden terminal score 不属于该零项。'),
 ('M24', '式 (15)：belief/Q 的共同接口',
  '两个 belief 必须是同一 hidden 空间上的合法概率向量，固定同一可见 s/必要历史、时钟、动作及版本，并使用定义完整的同一 Khat。从统一完整策略界取 V 的最大值或固定首动作后的最大值，得到同一个 Λ_m。'),
 ('M25', '式 (16)–(17)：选择的两倍 Λ',
  '在精确 belief 处的 V−Q(ã)，分别加减近似 belief 处 V 和 Q(ã)：两端各至多 Λ_m δ̄_k，中间至多 ζ_k。因此 g_k=ζ_k+2Λ_mδ̄_k，2 只在这一两端比较及式 (13) 出现。'),
 ('M26', '式 (18)：完整反馈传播',
  '在比较模型的每个需覆盖正质量历史，先付当前所选动作的真实完整 Q 缺口 g_k；同一动作、同一条件 law 下，把最优后继换为实际后继至多再损失 C 倍下一层 sup gap。至共同终值为 0，得到 ΣC^kg_k，而不是 r 或 C^{k+1}g_k。'),
 ('M27', '§4–5：统一滤波/critic 条件',
  'δ̄、ζ 必须沿整张被比较实现反馈同时成立，不是单条已观察轨迹的均值。ζ 针对真实完整 Q；可信 action 区间给 max U−L_selected。一步 critic 点估计或自行输出的置信分数不能替代该条件。'),
 ('M28', '§5：稀有观察与 r≥1',
  '加权条件 TV 小不推出每个 posterior 小，稀有/零支持分支仍可差很大。r=Cκ<1 才可由几何和取得统一长时上界；βM≤1 本身不足以推出 r<1。正文正确保留 r≥1 的有限 H 界与可能退化为 M 的情况。'),
 ('M29', '§5–6：统计事件与选择',
  '本推导为确定的条件命题。若所有误差合同、滤波界和选择界在事先定义的同一有效事件上统一成立，才能继承另证的覆盖概率；训练拟合、自适应挑模型或停止均不自动提供该事件。'),
 ('M30', '§5–7：实现和未知量',
  '自然联合核 TV、真实 learned posterior 误差、统计覆盖和全部物理成本继续 UNKNOWN/NULL。encoder 概率输出、联合预测 loss、HIA 表示能力、旧有限资格通过都不填补这些数值。本 peer 不授权过滤器/数值根/模型/训练运行。'),
]
assert len(CHECKS) == 30 and len({row[0] for row in CHECKS}) == 30
after = [pin(Path(row['path'])) for row in declared]
assert before == after and pin(FREEZE) == frozen
supplement = W / 'natural_persistent/belief_ndu_control_source_review_v2/DELTA_REVIEW_V2.json'
supplement_pin = pin(supplement)
assert supplement_pin['sha256'] == '79137ea26dde607c1985544ebaba8c2fe7a9e1702dbc062a961ef7f524a9a3e7'
mechanical = dict(schema='hepta.approximate-belief-policy-peer-identities.v1',
 status='PASS_SOURCE_IDENTITY_ONLY', source_freeze=frozen, originals=8,
 before=before, after=after, same_bytes_before_after=True, ast_only=ast_rows,
 supplementary_preexisting_belief_v2_delta=supplement_pin,
 source_mutations=0, author_script_executions=0, candidate_imports=0,
 numerical_formula_evaluations=0, scientific_executions=0)
mechanical_pin = save('MECHANICAL_SOURCE_REVIEW_V1.json', mechanical)
report = dict(schema='hepta.approximate-belief-policy-independent-math-review.v1',
 reviewer='/root/natural_inputs_decoder', status='PASS_SOURCE_MATH_WITH_SCOPE',
 subject=before[0], source_freeze=frozen, mechanical_review=mechanical_pin,
 scope=dict(full_read=['195-line theorem','44-line author/freezer source'],
            dependency_scope='Six original basis files byte-checked; existing independent belief/encoder/moment reviews remain separate, not new numerical evidence.',
            originals=8, ast_modules=1, mathematical_checks=30,
            prior_belief_v2_delta=supplement_pin),
 findings=[dict(id=i,location=loc,status='PASS_SOURCE_MATH',finding=body) for i,loc,body in CHECKS],
 required_revisions=[], blockers=[],
 limitations=[
  'All inequalities are paper checks for the declared finite common task; no theorem prover or floating-point/interval evaluator was run.',
  'The common complete policy class, state/history sufficiency, supported kernel domain and fixed backup clock are preconditions, not inferred from present production code.',
  'The fixed-model filter theorem requires uniform whole-feedback bounds and actual complete Q; terminal-only loss tables and logged path errors do not establish them.',
  'No natural-population calibration, event probability, physical net benefit, full HIA integration or neural convergence is claimed.',
  'The original source freeze still says review pending at its authoring time; it is retained unchanged and this later peer is a separate record.'
 ],
 execution=dict(candidate_imports=0,filter_calls=0,root_solves=0,model_calls=0,
                fd_calls=0,numerical_case_evaluations=0,scientific_executions=0,
                training_updates=0,media_reads=0,provider_calls=0,git_writes=0),
 unknowns=dict(natural_kernel_error=None,learned_posterior_error=None,
               statistical_coverage=None,full_physical_cost=None),
 source_originals_unchanged=True, numerical_execution_authorized=False,
 publication_decision='ROOT retains final publication authority.')
review_pin = save('INDEPENDENT_MATH_REVIEW_V1.json', report)
readme = '''# 近似 belief 策略误差：独立纸面审阅

结论：30 项 SOURCE_ONLY 数学检查通过，未发现需要修改当前正文的数学阻断。

原稿固定两个有限、同任务、同可见历史和动作合同的模型。条件 law 的差按真实路径质量加权后满足 D_{k+1}+D_k，消除了小概率分母；这不意味着逐路径 posterior 稳定。受控前缀耦合从隐藏初始误差 δ0 出发，但可见初始历史相同，故 m0=0。

law 误差传播使用 r=Cκ。共同模型中的费用、终值与完整反馈误差则用更紧的 C。核/初值误差、费用/评分误差合并为统一 E 后，同一完整策略类给 regret≤min(M,2E+ε_plan)。在线滤波的动作误差需要两次 Λ_m TV 比较，而后续已选反馈只再按 C 传播。

已单独核对零支持占位、固定首动作的共同策略子类、Λ0 的可见终值前提、完整 Q 与一步 critic 的区别，以及 r≥1 时仅有有限时域而可能平凡的界。未知自然核误差、posterior 误差、统计覆盖和物理成本仍为 NULL。off-support fallback 也必须遵守同一合法性与固定时钟，不能借理论临时新增执行权限或添加免费层。

审阅完整读取 195 行新稿和 44 行 author/freezer；8 件源原件前后逐字相同，仅对一个 Python 作者脚本做 AST，不执行该脚本。已有 belief V2 差分 peer 单独绑定，旧 freeze 的审阅待完成历史标签未改。

INDEPENDENT_MATH_REVIEW_V1.json 保存逐项结论；MECHANICAL_SOURCE_REVIEW_V1.json 保存 8 原件、freeze 与独立既有 peer 的身份。没有执行过滤器、数值例、根、FD、模型、媒体、训练或 Git 操作。
'''
with (B / 'READOUT_V1_ZH.md').open('x') as stream:
    stream.write(readme)
assert before == [pin(Path(row['path'])) for row in declared]
assert frozen == pin(FREEZE)
manifest = dict(schema='hepta.approximate-belief-policy-review-manifest.v1',
 status='PASS_SOURCE_MATH_WITH_SCOPE', files=[review_pin,mechanical_pin,
 pin(B/'READOUT_V1_ZH.md'),pin(Path(__file__).resolve()),pin(B/'STORAGE_HISTORY_V1.json')],
 source_originals_unchanged=True, mathematical_checks=30,
 scientific_executions=0, candidate_imports=0)
manifest_pin = save('REVIEW_MANIFEST_V1.json', manifest)
print(json.dumps(dict(review=review_pin,manifest=manifest_pin,checks=30,
                      source_files=8,ast_only=1,scientific_executions=0),ensure_ascii=False))
