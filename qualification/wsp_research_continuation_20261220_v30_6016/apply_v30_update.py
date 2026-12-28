from pathlib import Path
import hashlib,json
B=Path(__file__).resolve().parent
p=B/'Hepta_Weight_Space_Programming_Research_20261218_ZH.md'
raw=p.read_bytes()
assert hashlib.sha256(raw).hexdigest()=='126f960326d1cbec3b23f2fa5ae19b3077a0cb798cec17f73df8933f44e0f2c7'
x=raw.decode()
start=x.index('**V29最新已执行增量')
end=x.index('\n\n',start)
x=x[:start]+'''**V30最新已执行增量（12月20日）：** 同平台2,288状态保护集已经完成，B49在原50目标保持46→50，但全部状态从2,267正确降到2,186，5修复／86回退，质量门拒绝；共同H和非Belief Q字完全一致，见8.48。另恢复并独立核验同一量化Q147候选的最新五臂Fresh16：7,140状态上与旧LP动作和价值全同，相对R3全部32个根增量为0，5处正优势动作改变均不可从根到达，见8.47。原生参数编辑／恢复和13,452状态数值迁移已通过，但不覆盖上述质量失败。下一问题是将保护和起点影响同时纳入新编辑／训练合同，继续完整原生Belief链及正常Colab阶段接入。Pocket4最近成功完整状态仍为13:44纽约，0训练运行，见2.10。'''+x[end:]
old='2,288行同平台全保护集、根价值和独立环境仍待验证；没有以这50条已曝光目标替代它们。'
assert x.count(old)==1
x=x.replace(old,'后续8.48已完成同平台2,288行全保护集并发现86条回退，当前候选质量拒绝；根价值和独立环境并未由这50条已曝光目标替代。')
old='本点未进入已冻结fresh四臂、未读Fresh16，原生F32算术仍待验证，也不改变8.34不同BP4/H/2288目标的不可行结论。'
assert x.count(old)==1
x=x.replace(old,'本点在该次构造时未进入已冻结fresh四臂、未读Fresh16；随后9.9完成原生顺序头迁移，8.47恢复同候选的五臂新Fresh16实际结果。它不改变8.34不同BP4/H/2288目标的不可行结论。')
addition='''### 8.47 同一量化Q147候选的新五臂Fresh16：零根增量已经实测

最新共享提交e3fcc20a3bc17c0ae59a36dbec20edd542e495b2中，另一个已完成批次已评估同一F32可表示Q147候选57645267…24156。根恢复完整五臂和占用分解归档，核对358份内容文件、80份保存NPZ、160个起点值身份及42,840个精确状态价值差，并确认占用包86份输入与原件逐字一致。这是已有实验的恢复与独立保存结果核验，没有重跑科学计算。

原批次为8 IID、8 OOD世界，共7,140状态，五臂parent／reference／R3／旧LP／新F32 Q147；实际35,700次原F64 NumPy Actor、32个转移图、160次价值DP。F32可表示的是Q参数，不能据此声称全模型F32或原生执行。该批世界登记4,096→4,112，现在全部已暴露。

| 比较 | IID 3,357状态 | OOD 3,783状态 | 32个root-law差 |
|---|---|---|---|
| 新Q147对旧LP | 全部动作与两law价值相同 | 全部相同 | 精确0 |
| 新Q147对R3 | 5处动作变化；各law 7状态提高、3,350相同、0下降 | 全部动作与价值相同 | 精确0 |
| 新Q147对parent，learned | 132提高、3,214相同、11下降 | 54提高、3,668相同、61下降 | 均值IID +0.005164113937001185；OOD +0.0676202802464031 |
| 新Q147对parent，independent | 130提高、3,214相同、13下降 | 54提高、3,668相同、61下降 | 均值IID +0.006066530990866027；OOD +0.07603368653792786 |

相对parent的正根均值已经存在于reference/R3，不能归因于这次Q147编辑。此前8.44首批Fresh16的不利IID结果完整保留，两批不能事后拼成预注册的单批检验。

原占用分解实际完成32次占用传播，5处动作变化的优势均正，但两law从原根到达权重均为0。固定有限DAG、固定奖励和law下的占用—优势恒等式因此解释了全部根增量为0。本轮根只核原完整向量身份与保存结果，未重新执行占用算法。Belief改变law时不能直接套用固定law归因，需依8.46覆盖真正改变的算子。

原child CPU17.817544秒、owner CPU0.576513864秒、owner wall18.406396357秒；原占用CPU1.938935376秒、wall1.853178479秒。根本轮保存输出核验CPU0.473343秒、wall0.474523687秒，新增Actor／DP／RNG／优化器0。原worker的COMPLETE_WORKER_PENDING_SUPERVISOR_ACCOUNTING字段保留，原owner与supervisor完成及exit0提供完整终态。公开十进制聚合与原有理数对象的核验首次因类型不同退出，修正为原发布约定后通过，失败脚本保留。

完整五臂归档8,261,792 B、SHA77e6033d35f938d0f63c3473541f177b038ce18733af3a3e4972631fe03b086b，Library libfile_fde3_f-a989f5ca9f308191a37be3699b45f08c_8da960a3c0b48191a74898256d846263；占用归档2,247,644 B、SHAfa41afa3caa1b25049c8ebcb730f667958e0e8acff968c6d81c8e0a433cb3f47，Library libfile_fde3_f-d4fc48af1c948191b6850ce8a65c0d13_8da960a3c0b48191a74898256d846263。根核验报告为Hepta_WSP_FiveArm_Current_Evidence_20261220_ZH.md，Library libfile_fde3_f-b78e0f9c68f48191bb276f4c154aa2f0_8da960a3c0b48191a74898256d846263。

### 8.48 同平台完整2,288保护集：B49的86处回退已定位

一次预冻结有界本地执行比较原BP4和唯一B49候选b980a64d…5feb，共用相同85→48 body，实际2,288次GEMV/tanh、两臂各2,288次head/clip/exp/sigmoid、各7,582项argmax及独立target比较。执行前后数值profile一致，完整109,824个H字与此前当前平台H逐字一致，9,152个Q0–Q3字在两臂间全部相同。Q147及全部非B checkpoint字节保持BP4，原全196参数R4门通过。

| 固定集合 | BP4正确 | B49正确 | 修复 | 回退 |
|---|---:|---:|---:|---:|
| 全部2,288 | 2,267 | 2,186 | 5 | 86 |
| design161的1,387状态 | 1,386 | 1,346 | 0 | 40 |
| 历史Fresh128的901状态 | 881 | 840 | 5 | 46 |
| 原SAME50重叠子集 | 46 | 50 | 4 | 0 |

共有91处动作改变，16处两臂均不正确。SAME50包含于2,288，不能再加为独立样本；901行是历史已曝光数据，不是新的未见集。现在可以在同平台确认50目标的局部改善，但全部保护集明确失败。固定标签正确率不等于NDU价值，本次没有运行新的law/价值DP，也没有把标签回退量说成价值下降量。

原Colab50结果与当前B49仅在1401处两个terminal字不同，动作相同；不同平台仍不可宣称位级普遍等价。当前回退可定位到共享Belief权重改动对其他状态的作用，无法用仅50条约束的局部成功覆盖。当前候选deployment_eligible=false、no_baseline_correct_target_regressions=false，保留BP4。此前MCP逆补丁恢复为预先规定的研究清理，并不追溯改写成这次失败自动触发的生产回滚。

本轮worker CPU1.638183319秒、wall2.404445342秒；parent观察的reaped-child CPU2.061588秒与worker包含关系明确，supervisor wall2.960122613秒。0新LP、候选、梯度、optimizer、raw-world Actor、representation或标签。入口v1嵌入bootstrap静态语法缺陷在child启动前发现，v2仅加raw-string前缀，原失败保留。该科学问题未先投云，只有这一次本地执行，没有用换场地重复未知任务。

原RESULT13,587 B、SHAe8f808cfe34af37bc36e46e8b8d866babca27aa0cb25f80efbcdeaab7396b062。97件完整包5,909,935 B、SHA3e81632075ae23ff177a5705a7af0d80e86be810dce5046df7011a74f6dd593e，Library libfile_fde3_f-c790e1dcd44c819193cfd24627cff93d_8da960a3c0b48191a74898256d846263。根独立读取36份原封套文件和10份协议输入，从保存Q重新核对4,576行argmax/target与全部回退位置，未重算模型；CPU0.098051081秒、wall0.103704218秒，Library libfile_fde3_f-4641a65af78c8191b4fc8fbde6c6bf14_8da960a3c0b48191a74898256d846263。

下一新问题固定原50目标和全部2,267个BP4正确状态的保护合同，以原49维、固定Q、原半径及相同修改预算做可行性规划，并为传统训练采用同一合同。准备中的问题不是当前失败候选的成功结果，数值solver失败也不会自动视为原实际浮点全域不可行。

'''
assert x.count('## 九、HIA / HeptaRuntime 子系统')==1
x=x.replace('## 九、HIA / HeptaRuntime 子系统',addition+'## 九、HIA / HeptaRuntime 子系统')
updates={
'| 状态相关Belief49 | 唯一F32候选通过原R4与理想50；实际50/50通过 | 同平台BP4／B49完整2,288保护集、根价值及原支付NDU |':'| 状态相关Belief49 | 完整同平台2,288已执行：5修复／86回退，候选拒绝；50局部改善成立 | 原正确状态纳入规划的新共享解、根价值及原支付NDU |',
'| 量化稳健Q147点 | 原exact／Actor／DAG通过；原生13,452状态动作全部相同 | 完整状态表示数值路径及独立未见环境 |':'| 量化稳健Q147点 | 原生13,452动作全同；新五臂Fresh16相对旧LP全同、相对R3全部根增量0 | 完整状态表示数值路径和新候选的独立根收益 |',
'| 局部改善不变成根增益 | 已有Fresh16例子的根首次到达权重严格为0；共同算子条件推导完成 | 将可达性优先级落实为新候选并得到独立根质量提升 |':'| 局部改善不变成根增益 | 两批Fresh16的局部正增益均已定位到根不可达区域；共同算子推导完成 | 将可达性和保护同时落实为新候选并得到独立根质量提升 |',
'| Colab可观测性 | 原只读入口已安装；11项新sink资格通过；same50正常恢复收集 | 跨版本原release绑定资格、实际发布及私有阶段真实成功 |':'| Colab可观测性 | 原只读入口已安装；11项sink及7项原release绑定功能资格通过 | 新阶段回执正常发布及私有输入阶段真实成功 |',
}
for old,new in updates.items():
    assert x.count(old)==1,old
    x=x.replace(old,new)
extra='''### 10.6 原release绑定的7项新增资格已完成

阶段回执通过原注册release路由的7项功能案例全部通过，21项case事件已持久化。43项pins前后核对，实际child CPU4.094165秒、wall5.111562076秒，parent CPU0.179139622秒、wall5.283978341秒。没有SDK、网络、模型或云科学调用；旧11／15／7／6项未重复。完整70成员包1,546,686 B、SHA9d19d4cdd3699df9f6a531144e21414d48ac5794bda9f6b2a1e68b98cbcc58e7，Library libfile_fde3_f-9e5841c300a48191b9f04dddbf9bc8ed_8da960a3c0b48191a74898256d846263。

新的正常发布计划使用两个并列、create-only release目录，分别承载job/control，保持旧8个release，再以原CAS同时更新current/control。原路由要求两目录不能相同或相互包含；计划遵守此条件，未修改SDK、授权或dispatcher拒绝规则。实际发布及无模型私有输入资格以随后原执行证据为准，当前不会把功能fixture当作真实Colab阶段成功。

'''
x=x.replace('## 十一、交付及尚未闭合的目标',extra+'## 十一、交付及尚未闭合的目标')
delta='''### 5.1 当前main数值子树再核对

先前已读main 9b849ab60cb26677831b3fcac409317093e9585e之后，最新读取dd25ea192c1be82044066706d38d894f74865ee6前进4个提交。完整Git比较仅有hepta-intelligence的4个prompt源码／测试文件变化；hepta-neuron、hepta-ndu、hepta-bellman-operator、hepta-objective、hepta-plasticity、hepta-runtime和hepta-infer-worker-host七个完整子树与已审版本身份相同。因此该部分源码分析没有被这些新增提交改变；设备部署、外部模型及测试执行不由树身份推出。原API与对账保全，报告Library libfile_fde3_f-00add68264088191a14fb5419fb18c03_8da960a3c0b48191a74898256d846263。

'''
x=x.replace('## 六、与真实梯度训练的比较',delta+'## 六、与真实梯度训练的比较')
p.write_text(x)
receipt={'schema':'hepta.report-v30-editorial-update.v1','before_sha256':hashlib.sha256(raw).hexdigest(),'after_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'bytes':p.stat().st_size,'historical_negative_and_unknown_results_preserved':True,'actual_paired2288_failures_integrated':True,'existing_fivearm_original_not_reexecuted':True}
(B/'V30_EDITORIAL_RECEIPT.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(receipt))
