"""Write a source/math peer record; read text and hashes only, never candidates."""
from pathlib import Path
import hashlib
import json

BASE = Path('/workspace/scratch/ca8ebade3ce1')
OUT = BASE / 'natural_persistent/continuous_residual_policy_source_review_v1'
SOURCE = BASE / 'root_persistent/continuous_residual_policy_source_v1'
FREEZE = SOURCE / 'SOURCE_FREEZE_V1.json'
FREEZE_SHA = 'c1569f908dfd6ec1ddd67ace5e2e524b46ecdd2f95b51243dfd757b674110241'
PAPER_SHA = 'b0770cd36ae3c7cc88ecba5a315c4eb4b0c6e7e696c439d4cbfc271bf9829f0f'


def identity(path):
    raw = path.read_bytes()
    return {'path': str(path), 'bytes': len(raw),
            'sha256': hashlib.sha256(raw).hexdigest(),
            'lines': len(raw.splitlines())}


def write_new(name, value):
    path = OUT / name
    raw = (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n').encode()
    with path.open('xb') as stream:
        stream.write(raw)
    return identity(path)


def check(number, section, title, finding, scope):
    return {'id': number, 'section': section, 'title': title,
            'status': 'PASS_SOURCE_MATH_WITH_SCOPE',
            'finding': finding, 'required_scope': scope}


def main():
    freeze_before = identity(FREEZE)
    if freeze_before['sha256'] != FREEZE_SHA or freeze_before['bytes'] != 2451:
        raise ValueError('frozen manifest identity differs')
    frozen = json.loads(FREEZE.read_bytes())
    if len(frozen['files']) != 8:
        raise ValueError('expected exactly eight pinned source/basis files')
    before = []
    for pin in frozen['files']:
        actual = identity(Path(pin['path']))
        if any(actual[key] != pin[key] for key in ('bytes', 'sha256', 'lines')):
            raise ValueError('source identity differs: ' + pin['path'])
        before.append(actual)
    checks = [
        check('M01', '1', '固定控制问题与风险时标',
              '式 (1) 保持有限真实状态、各状态有限非空动作、共同费用率及固定偏好。该生成元对应不另乘 d、也不把 Var 除以 d 的 Phi 连续极限；论文明确与旧 8 generation + 1 setup 的实际合同分开。',
              '必须采用同一真实任务和该连续风险族。本文不把旧离散结果重标签为连续执行。'),
        check('M02', '1–2', '共同盒与严格衰减',
              '沿用已审基础中的 K=[-M,0]^n、beta M<=1 和 rho>lambda>=0。在所有合法差值 [-M,M] 上 psi 导数非负；折现反应项的斜率至多 -(rho-lambda)。允许 psi 导数在端点为零，严格收缩仍由 a0>0 保证。',
              '双方比较曲线和所评价 critic 都须位于同一不变盒；盒外小残差不能代入。'),
        check('M03', '1', '可测反馈与剩余时间',
              '有限动作、可测完整反馈和统一有界 Lipschitz 动作场给出相应 Caratheodory 方程。剩余时间 t 的 alpha_i(t) 在日历时间 s 按 alpha_i(T-s) 执行，方向一致。',
              '最优类为该有限模型的完整可测 Markov 反馈；不据此覆盖一般部分观测连续历史。'),
        check('M04', '2', '同动作最大坐标比较',
              '当 x_i-y_i 是非负最大坐标差时，每个相对差满足 (x_j-x_i)-(y_j-y_i)<=0。同动作跳变项因 q>=0 和 psi 单调而不增，反应项给 -a0(x_i-y_i)。',
              '负向差必须交换两条曲线；使用 sup 范数并对两种符号比较。'),
        check('M05', '2', '最优 max 算子的比较方向',
              '对 F 的比较取 x 处的最大动作，y 处最大值至少等于这个同动作值，因此 F_i(x)-F_i(y) 仍由同动作差上界控制。无需两个状态使用相同最优动作。',
              '此处可比较同一个 F；两个任意不同反馈的流不自动满足该收缩引理。'),
        check('M06', '2', 'forcing 卷积收缩',
              '有限个绝对连续坐标的绝对差最大值仍绝对连续；在非零和零最大差处均有几乎处处上界 mprime<=-a0*m+b。非负可积 forcing 包络给出式 (3) 的指数卷积。',
              '必须保留初值误差与真实 forcing 差；无需要求 forcing 自身非负，所需的是其范数上界非负可积。'),
        check('M07', '3', 'critic 残差及模型误差覆盖',
              '逐动作最大误差控制两个 max 场之差，所以 critic 对真实最优场的残差为 epsilon+delta。delta 仅沿已冻结 critic 曲线、对全部状态和全部合法动作成立即可，不必先假定近似场生成稳定流。',
              '这是沿固定曲线的确定性充分条件；同数据选择曲线时仍需覆盖该选择的统计事件。'),
        check('M08', '3', '实际反馈的残差分解',
              '式 (5) 对同一冻结 alpha 的分解包含 critic 残差、同一 critic 上的动作缺口、选中动作的模型误差，范数上界恰为 epsilon+eta+delta。无需把两个模型误差重复加入单次策略评价。',
              'eta 必须来自同一 critic 路径和完整合法反馈，不能使用另一 critic 或仅原轨迹上的动作差。'),
        check('M09', '3', '有限时策略损失常数',
              '分别与最优流和实际 alpha 流比较，得到 E_star 与 E_alpha。二者相加给两次终值误差、2epsilon、一次 eta、2delta；最优取得和盒宽给式 (7) 的非负性及 min(M, ...) 截断。常数包络的式 (8) 与同一卷积一致。',
              '该界是逐状态、全剩余时间的数学界，不是实际误差条或经验质量结论。'),
        check('M10', '3、5、7', '时间连续包络和数值误差',
              '正文明确离散时间样点不能替代几乎处处的全时间残差包络，内层求值误差也须向外计入。若 critic 仅由样本 residual loss 训练，仍缺少本定理要求的统一上界。',
              '尚未实现的向外求值、状态覆盖、时间插值控制或预算资格均保留未知。'),
        check('M11', '3', '率与费用误差的单位和常数',
              '对 z∈[-M,M] 有 |psi(z)|<=M+beta*M²/2。相同状态、动作、偏好下的 off-diagonal 率 L1 误差与费用率误差因而给式 (9)。不用把率差误当概率 TV，也不需要插入未经证明的独立性。',
              'eta_q 的单位是每时间；真实 q 或费用尚未识别时右端不是零。'),
        check('M12', '3、6–7', '数据后选择的共同事件',
              '论文把沿路径有效与数据后选择区分，要求同数据选择的版本和 critic 仍在共同事件覆盖内。冻结 conditional calibration V2 只作为这种选择有效性的条件依据，没有被写成真实 delta 已建立。',
              '单个预先固定点的误差条不能在看过数据选定曲线或模型后直接复用；不同叶值和费用估计也需相应共同覆盖。'),
        check('M13', '4', '半群压缩的固定点',
              '每个正 t0 的 S(t0) 将完整不变盒映入自身并以严格小于一的因子收缩，Banach 不动点存在且唯一。固定策略流亦满足同样条件。',
              '这里使用时间齐次问题和完整平稳表；非齐次反馈不自动构成该半群。'),
        check('M14', '4', '固定点是平衡点及收敛',
              '半群交换性使 S(s)z 仍为 S(t0) 的不动点，唯一性推出对每个 s>=0 有 S(s)z=z，故 F(z)=0。反过来平衡点均为该时间映射不动点；与常值解比较给指数收敛。',
              '未将某个正时间映射的固定点直接误认为平衡点，必要的半群步骤已给出。'),
        check('M15', '4', '平稳最优策略取得',
              '有限时同初值比较取极限得 v_pi<=v_star。对 v_star 在每个状态取首次最大动作，形成完整平稳表，其动作场在 v_star 为零；固定表平衡点唯一性给精确取得。',
              '有限非空动作集保证最大值及确定 tie 规则，不扩展为未取得的连续动作 sup。'),
        check('M16', '4', '精确策略改进的单调性',
              '旧策略值满足 F_pi(v_pi)=0，而新贪心表满足 F_pi_new(v_pi)=F(v_pi)>=0。常值旧值是新方程子解；顺序保持和半群性使从旧值出发的新流随时间不减，极限给 v_pi_new>=v_pi。',
              '此处必须以真实精确旧平衡点评价全部合法动作，不能用近似 critic 代替仍声称同一单调结论。'),
        check('M17', '4', '严格改进、无循环与有限表上界',
              '若停止条件不成立，至少一坐标的初导数严格为正；该坐标在正时间严格升高且之后单调，因此新平衡点至少一分量严格增加。逐分量非减的严格步骤不能重访任何旧表或旧值，有限表总数给至多 product_i |A_i| 张不同表。',
              '这是不同完整表的组合上界，不是多项式复杂度、浮点运行次数或训练收敛实测。'),
        check('M18', '4', '停止和并列动作',
              '算法先核精确 F(v_pi)=0 再换表；已最优处可有多张同值表，但在换表前停止，不因 tie 改表产生循环。非终止步骤的严格性不要求所有状态同时严格改善。',
              '精确评价和精确符号判断是有限终止前提；近似区间尚不能判零时必须保留未决。'),
        check('M19', '5', '平稳残差误差界',
              '将固定 v 作为常值曲线，同初值真实最优流和固定表流的初始差均为零。forcing 分别为 epsilon+delta 和 epsilon+eta+delta，取极限给式 (12)，再比较给式 (13)。精确贪心仍留下 2epsilon/a0。',
              '缺失状态和未知模型误差不能用已访问最大残差或零填补；区间 v 的不确定性须进入实际求值。'),
        check('M20', '6', '真实旧新策略值的接受条件',
              '新策略值至少为 l_new-E_new，旧策略值至多为 u_old+E_old，因此式 (14) 的严格正差足够保证真实新策略优于旧策略。两个 E 是各自同策略的评价误差，不强求二者均对同一 critic 贪心。',
              '共同初始状态、任务、T、终值、可行策略、费用时点及统计事件不可省。'),
        check('M21', '6', '逐状态保证与平均目标',
              '式 (14) 只保证被核状态的严格改善，正文要求全状态不劣时逐状态检查。平均值比较不被提升为每个状态比较。',
              '若后续采用初始分布目标，应显式保持该分布和相应误差聚合，不能借本稿改变实际任务。'),
        check('M22', '6–7', '编辑费用与任务时钟',
              '接受条件只比较已纳入合同的递归效用。训练、编译、载入、失败和回滚若未进入状态与费用，不能据此宣称净物理改善；新增费用须依真实时间落位，不能任意添加风险层。',
              '未知实际支出仍为未知；免费回滚、漏掉 setup 或更换费用合同不在式 (14) 的保证内。'),
        check('M23', '7', 'encoder 约化误差的两次传播',
              '共同动作和真实 lifting 下，分别插入压缩最优值、压缩同一执行策略值，两次统一 E_enc 与压缩模型 critic regret 相加，给 min(M,2E_enc+B_critic)。该三段比较方向正确。',
              '必须覆盖最优和同一 lifted 策略；同一率或费用误差不能既算 E_enc 又重复算 delta。'),
        check('M24', '7', '生成器参数改变的比较边界',
              '文稿区分 critic/actor 更新与真实 HCSN/decoder 生成器权重更新。后者可能改变 q、观测状态和终值，应纳入共同版本扩充系统，或建立到同一真实任务的统一约化误差，不能偷用固定 F。',
              '有限候选的共同模型范围不等于连续全权重空间覆盖，也不提供全神经优化全局收敛。'),
        check('M25', '7', '投影 critic 和完整反馈的实现条件',
              '盒内参数化或合法投影可维持值域，但包络须针对投影后的实际 AC 曲线及其几乎处处导数。actor 对预算和新观察执行完整反馈，单条已知轨迹不是反馈表。',
              '仅初态编码、固定轨迹、训练样本上的小误差，均不足以关闭全状态/时间条件。'),
        check('M26', '8–9', 'HIA 与实证范围',
              'HIA 仅列为有界布局、算子、向外求值、完整动作选择及版本费用接口的后继实现位置。新稿没有把这些接口、真实 q 校准、reset 敏感性或多模态质量声称为已经实现或实际通过。',
              '本审仅确认该有限模型的数学条件与推导；没有关闭自然总体最优、全图 HIA 或实际质量优势。')
    ]
    if len(checks) != 26:
        raise ValueError('review check count changed')
    after = [identity(Path(pin['path'])) for pin in frozen['files']]
    freeze_after = identity(FREEZE)
    if before != after or freeze_before != freeze_after:
        raise ValueError('reviewed original changed during record preparation')
    mechanical = {
        'schema': 'hepta.continuous-residual-policy-source-readback.v1',
        'status': 'PASS_BYTE_IDENTITY_ONLY',
        'freeze_before': freeze_before, 'freeze_after': freeze_after,
        'original_count': 8, 'before': before, 'after': after,
        'all_before_after_exact': True,
        'method': 'Read original text/JSON bytes, compare byte count, SHA256 and line count with frozen manifest. No candidate import or mathematical evaluation.',
        'candidate_imports': 0, 'numeric_executions': 0, 'scientific_executions': 0,
        'reviewed_source_modified': False}
    mechanical_pin = write_new('SOURCE_IDENTITY_READBACK_V1.json', mechanical)
    report = {
        'schema': 'hepta.continuous-residual-policy-independent-math-review.v1',
        'status': 'PASS_SOURCE_MATH_WITH_SCOPE',
        'reviewer': '/root/natural_inputs_decoder',
        'author': '/root',
        'reviewed_paper': next(row for row in before if row['sha256'] == PAPER_SHA),
        'reviewed_source_freeze': freeze_before,
        'source_identity_evidence': mechanical_pin,
        'conclusion_zh': '全文审阅 196 行主稿及作者自核。26 项新稿数学/范围检查通过，未发现需要修改的数学阻断。8 份冻结原件前后字节身份一致。结论依赖正文声明的共同有限模型、不变盒、全状态/动作/时间误差包络及精确策略评价条件；没有运行数值或验证实际模型误差。',
        'independence': {
            'independent_of_new_paper_author': True,
            'prior_basis_authorship_disclosure': '本 reviewer 是 continuous_ndu_control_source_v1 前置连续有限模型稿的作者。本次独立审阅针对 ROOT 新写的 residual/policy 推导，不声称是对本人前置稿的独立复审。前置稿已有 General 独立 29 项审阅与 ROOT 接受记录，并按原 SHA 保留。',
            'prior_basis_independent_peer_sha256': 'a1e1a3a7dc95649cc9b6de979ee83e679dea2f52efe8fa8d973da845a7cdf322',
            'prior_basis_root_acceptance_sha256': 'c3cd65f887d561ac6e48f37b8d15db1fa230f489d18dc6601cce2a02ef7ceaf9'},
        'reading_scope': {
            'full_new_read': ['CONTINUOUS_RESIDUAL_POLICY_V1_ZH.md', 'SELF_CHECK_V1.json', 'SOURCE_FREEZE_V1.json'],
            'adopted_previously_reviewed_basis': ['continuous_ndu_control_source_v1 finite model and its independent peer/ROOT acceptance', 'encoder_control_reduction_source_v1, previously independently reviewed by this reviewer'],
            'current_selective_reference_read': 'conditional_calibration V2 selection, common-event, version and scope clauses; no new full audit or execution of that earlier work',
            'all_eight_basis_and_source_files_rehashed': True,
            'author_self_check_not_counted_as_independent_evidence': True},
        'checks_count': len(checks), 'checks': checks,
        'mandatory_revisions': [],
        'blocking_findings': [],
        'retained_scope_limits': [
            'a0>0、共同不变盒、已知有限状态/有限非空动作和相同风险时标是所有新界的前提。',
            'finiteT 残差须在所有真实状态及几乎所有时间有效；actor gap 与模型误差覆盖全部合法动作，不能仅按访问样点。',
            '数据后选择 critic、策略或版本须有覆盖该选择的共同事件，固定点误差条不够。',
            '平稳有限终止仅属于精确评价、精确全动作比较与精确停止判据，没有浮点实现或复杂度实测。',
            '改变真实生成器参数、动作可行集、状态信息或成本时须重新确立共同系统/约化条件。',
            '未知 q、费用、失败/回滚支出、均匀残差、encoder 误差及 HIA 性能没有被此审阅设成零。'],
        'execution_observations': {
            'candidate_imports': 0, 'candidate_evaluations': 0,
            'ode_or_policy_iteration_runs': 0, 'numerical_roots_or_fd': 0,
            'torch_imports_or_tensor_reads': 0, 'model_or_training_runs': 0,
            'native_or_hia_runs': 0, 'media_reads': 0, 'git_writes': 0,
            'new_remote_calls': 0,
            'allowed_operations': ['local text/JSON reading', 'SHA256 and length checks', 'paper mathematical review', 'new independent review files']},
        'source_status_preserved': 'The author SOURCE_ONLY/peer-pending original remains byte-identical; this independent report does not rewrite it.',
        'publication_or_execution_authorized_by_this_review': False}
    report_pin = write_new('INDEPENDENT_MATH_REVIEW_V1.json', report)
    manifest = {
        'schema': 'hepta.continuous-residual-policy-review-manifest.v1',
        'status': 'SOURCE_ONLY_REVIEW_COMPLETE',
        'reviewed_freeze': freeze_before,
        'files': [report_pin, mechanical_pin, identity(Path(__file__))],
        'reviewed_originals_changed': False,
        'new_scientific_execution': False}
    manifest_pin = write_new('REVIEW_MANIFEST_V1.json', manifest)
    print(json.dumps({'report': report_pin, 'identity_evidence': mechanical_pin,
                      'manifest': manifest_pin, 'checks': len(checks)}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
