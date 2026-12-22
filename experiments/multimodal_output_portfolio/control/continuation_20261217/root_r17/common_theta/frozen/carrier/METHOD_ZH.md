# Terminal-gradient 共同 θ：冻结方法与运行入口

## 交付边界

这是已接收 terminal-only 原生梯度之后的一次有限候选更新方案。作者完成源码、完整对象身份和有限 JavaScript 元数据互锁检查，未运行本轮 Python、Torch、SciPy 或 H 作业。ROOT 独占实际运行与原始日志接收。CORE_DEL 0770e6a0bf7b5c770078b0d1b6f8f1c1bacf4629 的9核心源码未在载体封装中改变；独立核心peer入口为 5aa7a0dc99d2f641ee868895e4ef244a860732b2。

上游实际证据审查为 fdce81c9778d7e935190adbd088f294092f77f43。新输入绑定 collection fb06c10ad44ba41b7964a79f7f16c534ae3bbfa4、MANIFEST 7f11de57238bbed291b42f033b61b3ff5cda5afc 和75梯度全字节摘要 de062dd764c3d1745845db674b5a2944e55b3e18。ROOT 实际读取496,273,800字节、核验1152块身份并独立复算3平均；这是历史诊断成本，本轮不重跑72个VJP。

## 数学对象与冻结身份

827,123参数中，原四保护块291,920词继续逐字等于θ0；policy_w/policy_b的115词逐字冻结到θF。两种参考身份分别验证，自由更新535,088词，总冻结292,035词。policy冻结不保证hidden state或生成分配不变，所以actual counts和公共membership仍逐候选核验。

输入是48个未跨context平均的质量梯度（8 context × 3非文字模态 × 2 chart）和3个目标平均梯度。第二chart明确为legacy_fixed_mass_terminal；旧proxy-law schema被拒绝。目标按原context0..7顺序求和除8且仅平均一次。资源平均梯度所有坐标数值为0；原context向量的正负零字节差异保留。

令M为六冻结块之外的投影。每个质量梯度先投影Mg，按全向量最大值选二进制指数归一化，再乘以θF的box headroom（|θ|≤3时为1，否则为4−|θ|）。对实际表示的乘积向量做整数精确平方和，并选有限二次幂尺度满足原剩余半径条件。分别记录归一化、乘法、缩放下溢；不把舍入后basis的范数说成未舍入向量精确范数。保留原范数夹具，新增六块投影和边界检查。

形成全新48列basis，重新计算2304质量收缩和144目标收缩。535,088是允许写入的坐标数；提议空间至多48维，不表示已优化整个自由参数空间。旧basis、Gram、norm、LP报告不进入本轮。全51输入向量和分块读取计入实际I/O预算。

mean与NDU各求一次 max vᵀc，满足 Ac≥d̄、||c||₁≤1。d=κ−Q(θF)，d̄是其最小向上binary64表示。96行仍为3law × 8context × 4模态，文字方向为0；fine64行借continuous chart作提议，不能称为fine64/Hamilton硬输出真实导数证明。原96实际质量门在生成后全量重验，无弹性变量或门槛放宽。

证书对表示后的A、v、c和乘子进行有界有理数核算。z≥0给出：
vᵀc ≤ ||v+Aᵀz||∞ − zᵀd。
保留28,368个有理乘积边界。这只证明有限表示线性系统的弱对偶上界，不能替代真实生成可行性，也不是大模型全局最优证明。

resource固定law目标结构为0，直接取c=0并记录解析区间[0,0]；不启动第三LP，不接受零目标求解器任意非零方向。mean/NDU无可用数值候选时保留失败与显式零参考记录，不能伪称resource解析对照。

## 固定候选族与准入

保留mean、ndu、resource各λ=1、1/2、1/4，共9角色；重复和失败均不删除。全部checkpoint先冻结再hard评分。resource三checkpoint必须逐字等于θF。原θ0半径1/8、box、文字不变、值域、保护块及policy身份继续适用。

每个角色完整重建8棵树并保存96项质量、legacy Hamilton整数counts和公共membership。只有原全部检查与counts/membership不变同时成立才eligible。局部目标改善但实际不可行的候选仍完整记录。

现有evaluate_candidate使用inference_mode，loader保持training=True且仅冻结policy；I/E/F记法为100，不是历史producer000或完整产品111。本轮不改包装追逐分数。三个resource零角色必须在当前包装和环境全部eligible、目标/费用一致；否则完成全9及cold证据后返回reference_not_reproduced、selection=None、selected=None。历史seed分数另列，不作当前选择锚。

零对照全通过后才使用它们实际当前分数作为共同seed；保留原有限族interval比较/tie顺序。若mean LP失败而对应角色成为零参考，不得称为超过一个成功的强mean优化器；零对照通过也不自动闭合产品V5的95/96问题。区间重叠不声称唯一最优。NDU优势仅相对完整eligible mean族和当前seed。无heldout、自动adoption或新foundation encoder forward。

## 准确成本与固定预算

|项目|warm|cold|
|---|---:|---:|
|新VJP / 新梯度forward|0 / 0|0 / 0|
|消耗既有完整梯度向量|51|0|
|新质量 / 目标收缩|2304 / 144|0 / 0|
|实际LP调用|2|0|
|角色 / 实际树|9 / 72|9 / 72|
|model initial / advance / policy / head|72 / 576 / 648 / 5472|72 / 576 / 648 / 5472|
|实际质量位置|864|864|
|bank decode / 生成decode|64 / 5472|64 / 5472|
|总decode / 全codec routine|5536 / 21952|5536 / 21952|
|work CPU / wall秒|900 / 1200|300 / 420|
|publish CPU / wall秒|930 / 1260|320 / 460|
|H硬期限秒|1270|470|

每阶段2GiB、100%CPU、CPU5、nice15、swap0。LP子进程与parent同H cgroup，保留原子预算。warm输入12GiB/输出1GiB，cold输入2GiB/输出256MiB，单文件8MiB。触界失败，不扩预算或重试；共享成本只计一次。

bootstrap独占创建task_root/tmp并验证0700、当前uid、真实路径，在首次subprocess及Torch导入前设置TMPDIR。runner和LP仅复核；无共享/tmp清理，无HOME/CODEX_HOME改写。

## ROOT执行顺序

1. 全量接收最终DEL、独立核心peer并审载体。21数值源为9修改/新建、2现terminal后端、10原N3源。seed/data路径来自已成功terminal INPUT，避免依赖可能不存在的旧N3 cold目录。
2. 用STAGE_BUNDLE_WARM.json全文替换STAGE_PROCESS_WARM.json的stdin，其他字段不改。原文535,567字节，序列化577,635字节，低于1MiB入口。仅写fresh warm root的25成员，22项Python compile-only，无数值源码导入；先收完整stage receipt。
3. ROOT唯一执行PROCESS_WARM.json.request。取得原exit0、完整durable stdout/stderr、RESULT、MANIFEST和所列产物后才进入cold。functional_complete表示固定工作走完，不表示所有候选通过。
4. cold源stage同规则：535,713字节原文、577,786字节序列化，仅写INPUT.template.json，尚无可执行cold INPUT。
5. 将原warm INPUT/RESULT/MANIFEST和原生terminal全文交bind_cold_contract.js。固定七字段warm_run是唯一晚绑定。函数核验21源、0新VJP/2LP/9角色、原结束状态和全日志，返回bound INPUT/PROCESS及精确两文件bundle。作者synthetic元数据夹具绝不替代实际原件。
6. BIND_COLD_PROCESS.json仅替换args[4]/args[5]/stdin为该bundle真实bytes/SHA/原文。ROOT执行一次；Python复核cold模板、21源、原warm三文件及terminal，只追加INPUT.json、inputs/WARM_NATIVE_TERMINAL.json与receipt。无旧结果写入、模型或solver。完整成功receipt未接收，不执行bound cold。
7. ROOT唯一执行bound cold。逐字复现9checkpoint/layout/edit、全部assessment/structure/endpoint及72archive后才选择。保留零参考失败与selection=None。
8. 收齐完整原结果/日志、source postimages、Runtime/I/O/codec账本后判读。强停、未完整接收、部分prefix或unknown launch不能记通过；保留原身份，不自动重放。

## 尚需真实关闭

作者未执行本轮Python语法、Torch/LP、warm预算、9角色实际可行性、cold全字节重现或选择。只有ROOT真实运行与完整原件能关闭。有限族成功也不证明全模态训练完成、硬分配导数成立或全局NDU组合最优。
