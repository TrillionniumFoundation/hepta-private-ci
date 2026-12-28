"""Update the current report from its byte-pinned V91 predecessor."""
from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parent.parent
HERE = Path(__file__).resolve().parent
OLD = ROOT/'root_wsp_v91_continuation/publication_document/Hepta_Weight_Space_Programming_Research_20261218_ZH.md'
raw = OLD.read_bytes()
assert hashlib.sha256(raw).hexdigest() == '8604935bfab9f9033ded30a9b73f32c72c7900e72c485628356b4d1def168416'
text = raw.decode()
URL = 'https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v92_6016/'
updates = []

def replace_span(start, end, new):
    global text
    assert text.count(start) == 1 and text.count(end) == 1, (start, end)
    a, b = text.index(start), text.index(end)
    assert a < b
    text = text[:a]+new.rstrip()+'\n\n'+text[b:]
    updates.append({'start': start, 'end': end, 'new_bytes': len(new.encode())})

replace_span('## 当前结论：V91', '## 一、Pocket4：先确认当前训练到底在做什么', '''## 当前结论：V92

**本轮完成三项实际推进：Q147 的 RN32 存储余量修复通过原 Actor 全状态检查，354 个根收益分布精确恢复到旧 F64 成功候选；新 GPT E3 的八组参数消融在 Colab 全部完成，478 项独立复核通过；HIA 完成 147 个 F64 参数的原生正逆及完整模型恢复。联合 Q＋八槽 LP 达到原迭代上限，仍没有可行候选。当前已获得具体缺陷的修复，新候选未见世界表现、HIA 内部实际质量门和生产采用仍待独立闭合。**

用户日历采用2026-12-20 America/New_York。设备原回执中的日期原样保存；本研究持续推进推导、源码、实验及结果审查，没有设置每小时续研任务。本版不把累计计算时长当作已完成20小时持续研究，也不宣称所有blocker已闭合。

| 主线 | 已得到的实际结果 | 当前结论 |
|---|---|---|
| Pocket4 HeptaTrader | 最新一次V90只读：114完成、2失败、0运行；adapter原字不变 | 当次训练暂停于内存门；本轮未刷新为实时状态 |
| 新GPT E3与Adam32 | E3原模板102/114、Arrow2/114；Adam93/114、30/114 | E3综合门失败、Adam通过；不能只报原模板 |
| E3八子集消融 | Colab8/8、1,248 forward、478项独审通过 | 三片联合产生主要增益；Arrow双片退化仍存在 |
| 共享Q147存储修复 | 新RN32端点、153,968 Actor调用、354 PMF、双法则BAD=0 | 固定开发分布的精度缺陷已修复；并非整网F32推理 |
| 编辑与传统训练 | 修复均值低于既有Adam，但总体尾损、调用更少 | 已给出精确NDU风险／价格边界，未声称普遍优胜 |
| 状态／Q联合修复 | 旧两类精确见证；唯一新联合LP为status=1、nit=1000、x=null | 上限返回不是不可行证明；无后继Actor候选 |
| 全局NDU | 四硬约束参考问题及当前候选价值分界 | 固定分布的目标已可比较；共享最优性和未见世界另验 |
| HIA参数操作 | V9完整3072 F32字正逆；V10完整147 F64字正逆及原半径核验 | 参数操作通过；质量验证、全套原生化和故障原子性仍开放 |

上一轮V91已发布于[0165888e](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/0165888e00d3cd32848626a44a520ab24be93874)。早期原件、失败与负结果继续保留；本版替换过时执行状态，不重写历史结果。
''')

marker = '## 三、新GPT直接编辑与传统训练：实际完整对照'
insert = ('新增阅读两项原始报告：WSP Doesn’t Need Transformers 将易编辑结构作为实验因素；Alan Turing Institute的复现区分程序编译为权重、输入布局读取与完整动力学理解。它们约束语义映射和自主定位的声明范围。此次没有重跑这两篇作者完整实验。'
          f'[原文、阅读范围与方法论]({URL}literature/LATEST_PRIMARY_FINDINGS_ZH.md)\n\n')
assert text.count(marker) == 1
text = text.replace(marker, insert+marker)

audit = json.loads((ROOT/'wsp_E3_eight_subsets_v90/actual_colab_retained/independent_audit_v1/RESULT.json').read_text())
assert audit['checks_completed'] == 478 and audit['complete'] and audit['failure'] is None
d8table = ['| gate/up/down | 原模板 | Q&A | Arrow | Word/answer |', '|---|---:|---:|---:|---:|']
for i in range(8):
    mask = f'{i:03b}'
    vals = [audit['primary_scores'][mask+'/'+fmt]['correct'] for fmt in ['train','qa','arrow','word_answer']]
    d8table.append('| '+mask+' | '+' | '.join(map(str, vals))+' |')
replace_span('新E3的gate/up/down八子集已冻结：', '另一次只读原B的后验描述已完成：', f'''### 已完成的八组参数干预

固定E3候选、原父模型和原114个已曝光国家，每片参数只在父字与原候选字之间选择，八个gate/up/down子集已在正常HeptaRuntime Colab T4全部运行并collect/release。没有新GPT、DAG、训练或事后候选修补。全部八臂均报告，不挑最好子集替换原失败候选。

{chr(10).join(d8table)}

三片联合时，作者分原模板由3到102、Q&A由1到67、Word/answer由1到90。单片均未增加这些正确数；gate＋up反而各损失一例。保存计数的Möbius三阶项分别为+100、+67、+90，并与二阶−1共同组成净增益。Arrow的up＋down和gate＋down二阶项各−1，三阶项为0，合成4→2的原退化。这是固定候选、已知支持的有限干预结果，不是所有电路已被自主定位。

独立审计逐项核验原配置、32个工件身份、3,762行生成、全部评分、18次原完整参数测量、8次恢复及费用计数，478项通过；审计没有新模型调用。原模型forward恰为1,248次，worker wall312.474755秒、CPU256.342109秒；包装wall314.402015秒。作者分之外，严格首行与全文、全部PPL、词字预算和逐例交互同时保留。[全部结果与独立复核]({URL}fresh_gpt_D8/RESULT_REPORT_ZH.md)

![八个固定参数子集的完整结果]({URL}fresh_gpt_D8/actual_colab_retained/figures/D8_ALL_EIGHT_AUDITED.png)

先前Colab认证拒绝、Kaggle HTTP_ERROR及4060 v1/v2/v3环境准备失败仍保留。v3在2,979.201060秒、CPU22.238109秒后以exit2停止，新增下载324,534,524 B；未导入框架或运行模型。之后正常Colab可用，才执行原冻结云计划；失败成本没有计为0，也没有混入T4科学执行时长。[v3原失败与成本]({URL}D8_environment_recovery_v3/ACTUAL_V3_FAILURE_ZH.md)
''')
quant = r'''### V92：保存格式感知的 Q147 修复已实际通过

从同一E6、同一target_012目标和原半径出发，事前固定g=2^-18。依据H49的逐分量界及父行范数，RN32分数差扰动上界约1.333988119898×10^-6；加上有前提的F64运算界与筛查容差后，仍有约2.480702692725×10^-6余量。实际BLAS累加图尚未普遍证明，因此仍要求原Actor全状态验证。

12次SLSQP、24个内部迭代得到唯一最终端点，原安全比较未删除；147个RN32字经独立整数最近偶数核验。候选只改变Q147，保护其余4177个网络值；相对原E6中心平方范数0.1546952444901931，小于原半径平方。该方法使用显式二次目标解析梯度，没有神经网络反向传播，也没有全域最小范数证明。

原父与候选共153,968次实际Actor调用通过，两法则BAD=0；全部隐藏值原字匹配，缓存／实际分数最大差0。354个新完整PMF及调用期望逐世界精确等于旧F64成功候选。76,984状态中仍有1处动作不同，位于development_041；本次未计算其可达性，不能由根分布相同断言全策略相同。

修复相对E6的learned／independent均值增量为0.006170536116／0.006128278419，总体CVaR损失下降0.002938127029／0.002882905904，调用减少0.049324529261／0.049300300822。11根均值提高、166根不变；每法则仍有2根尾损增加，最大约0.03。开发门通过不等于逐根风险全通过或独立泛化。

对U=μ−κ·pooled_CVaR95_loss−c·calls，修复相对既有Adam的均值稍低、风险和调用更少。learned下修复不劣于Adam对应显示边界c≥0.018206607304−0.042489207961κ，independent下为c≥0.016705899504−0.043211546283κ。κ,c≥0的共同门由前一条决定；不能无条件宣布编辑优于训练。原PMF中的费用已包含，c仅为额外调用惩罚。

求解和验证实际进程CPU合计12.546241159秒，另有保存记录分析0.179908976秒。该边际成本不包含原父训练、世界／teacher、V2/V3与V91发现过程及GPT规划；与Adam没有同发现信息／计算预算的加速结论。实际使用原ROG精确运行时保留F64逐字比较；正常ColabCPU可用和Kaggle失败均如实记录。

[完整报告、源与221件原工件完整性记录](__URL__quantization_repair/RESULT_REPORT_ZH.md)

![存储修复与既有训练对照](__URL__quantization_repair/figures/endpoint_quality.png)

'''.replace('__URL__', URL)
marker = '这解释了为什么解析算子正确并不充分：'
assert text.count(marker) == 1
text = text.replace(marker, quant+marker)
marker = '### Belief与Continuation贡献应按上界分解'
joint = f'''### 联合 Q147＋八槽：真实上限返回仍未给出可行点

V94正常Colab执行在科学worker前的映像身份检查拒绝，0 LP／Actor，原任务正常收取并释放。独立V95配置主机载体保持同一科学定义，实际构造18,561行、311列，唯一HiGHS-ds调用达到原maxiter=1000，返回status=1、nit=1000、x=null。没有RN32候选、后继B或模型质量结果。这不是不可行证明，也没有追加迭代改写原返回。

核心CPU3.157432673秒、wall3.835993130秒；原子进程CPU3.58308681秒、wall4.319035394秒。37件完整原文件、32科学工件及全部帧已逐字取回；公开报告只投影源码与汇总，完整状态、矩阵及参数保留私包。下一步先做保持物理坐标和原P196中心预算的等价缩放、消元与初始化分析。该参数族与上面的E6量化修复不同，不能相互替代成功状态。[原结果、来源及静态后继]({URL}neuron_joint_q8_v95/RESULT_REPORT_ZH.md)

'''
assert text.count(marker) == 1
text = text.replace(marker, joint+marker)
replace_span('完整研究写集已能在同一预算内通过HIA页核正逆。', '### HIA原生化的准确边界', f'''### V10：完整147个F64参数原生正逆已通过

新的typed F64生命周期沿原target_012成功点处理147个Q参数，保持原E6半径和整件模型合同。唯一实际事务完成一次原生正向、一次原生逆向；完整候选等于原冻结F64模型，逆件逐字等于172,222 B原父工件，最终generation0／epoch2、租约释放。正式代码准入另有2次native＋2次VM，不与2次参数调用混计。

事务wall2.738549279秒，父CPU1.248551551秒，child user/system为0.459663／0.0755秒。原页测量的两次参数调用CPU合计98,170,999ns、wall101,918,284ns；2秒为保守native收费上限，不是实测耗时。97件原工件共2,720,203 B及294个正逆F64字已完整取回核验；after-only审查没有模型调用。

V10是旧F64候选的参数正逆资格，不是本轮新RN32候选的质量事务。精确范数、完整模型owner与累计费用控制仍由Python宿主承担；原生HIA执行原字、finite与CAS检查。实际quality字段和fresh_runtime_equivalence仍为false。下一步把真实写回的新候选接到新Actor／PMF，绑定同一owner及失败inverse。[源码、原终态与97件证据]({URL}native_hia/f64_v10/README_F64_NATIVE_TRANSACTION_ZH.md)
''')

replace_span('## 七、当前剩余blocker与正在推进的闭合路径', '## 八、交付与复核入口', '''## 七、当前剩余blocker与正在推进的闭合路径

| Blocker／已闭合子项 | 实际证据与边界 | 当前具体推进 |
|---|---|---|
| E3八子集机制 | 全8臂完成、478项独审通过，三阶协同与Arrow二阶退化可复核 | 此项消融已闭合；新未曝光样本及等信息训练比较另行冻结 |
| E3跨格式质量 | 原候选Arrow4→2，未获采用 | 原失败不由诊断覆盖；下一候选需独立协议 |
| Q147存储缺陷 | 新RN32保存候选恢复354完整PMF、双法则BAD=0 | 固定开发分布下闭合；整网F32与未见世界另验 |
| 联合表示与Q | 互补精确见证仍在，唯一联合LP达到迭代上限 | 等价预处理、原中心预算和实际端点验证；尚无可行点 |
| 状态／Reset／Belief | Belief约6%策略上界缺口、候选路径敏感 | 按反例区分观测别名、终端排序和Continuation可实现性 |
| 全局NDU与训练对照 | 原PMF已给出双法则共同风险／价格线 | 真实费用、完成条件、共享权重最优性与泛化仍开放 |
| 完整F32/F64原生正逆 | V9完整3072字、V10完整147字均已实际通过 | 参数研究工件正逆闭合；宿主质量与全套HIA原生仍需继续 |
| 同事务实际质量及失败恢复 | 当前参数事务0模型调用，质量字段保持false | 将新候选fresh Actor／PMF与inverse绑定同一预算owner |
| 资源通路 | D8已在正常Colab完成；Kaggle失败、4060失败均保留 | 后继优先正常云资源，固定实际映像和费用 |
| Pocket4生产能力 | 最新只读状态为训练暂停，现有研究族语义不同 | 研究副本通过后才能评价真正前瞻质量；未改交易控制 |

“闭合”要求可核验的合格候选、限定范围的不可行证明或已修复实现缺陷。资源阻塞、计划和长作业本身不等于研究目标完成。
''')
marker = '本次V91交付三端点精度消融、'
assert text.count(marker) == 1
text = text.replace(marker, f'''本次V92交付Q147余量修复与Actor／PMF结果公开投影、精确NDU对照、八子集Colab原记录和独立审计、HIA F64原生正逆、联合LP上限返回、最新原始论文阅读及全部失败费用。各支线以实际原件及SHA绑定，未用新运行替代丢失历史。[V92结果目录]({URL}README.md)

上一轮V91交付三端点精度消融、''')
text = text.replace('这项after-only交集未替换原门，不能代替八组因果干预。', '这项旧after-only交集不替换原门；本轮另行完成上面的八组实际干预。')
text = text.replace('| 原字与页核 | 固定F32 scalar、v9页核，精确旧字／finite／全页检查 | 对应正式worker ABI与具体执行来源 |', '| 原字与页核 | F32 scalar／V9页核及V10 typed F64，精确旧字、finite及完整页检查 | 同实际worker ABI、租约及模型质量继续接合 |')
for stale in ('D8当前仍完成0臂', '4060准备两次失败，0臂', 'F64接口、有效预算及实际质量继续推进'):
    assert stale not in text
assert text.count('## 当前结论：V92') == 1
out = HERE/'publication_document'
out.mkdir(exist_ok=True)
p = out/OLD.name
p.write_text(text)
binding = {'schema':'wsp-canonical-update-v92','base_commit':'0165888e00d3cd32848626a44a520ab24be93874',
           'base_report_bytes':len(raw),'base_report_sha256':hashlib.sha256(raw).hexdigest(),
           'output_bytes':len(p.read_bytes()),'output_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),
           'replaced_spans':updates,'new_science_in_document_update':0}
(out/'CANONICAL_UPDATE_BINDING.json').write_text(json.dumps(binding,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'report_bytes':binding['output_bytes'],'sha256':binding['output_sha256']}))
