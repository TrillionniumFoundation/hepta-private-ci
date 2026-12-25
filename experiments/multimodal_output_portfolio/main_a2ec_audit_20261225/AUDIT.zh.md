# main a2ec 增量独立审读：ACT 可修复空间与两 law 终端缺陷

## 结论与覆盖

在各文件声明的模型族、精确预算门和有限旧数据范围内，未发现足以推翻已报告结论的公式或源码接线问题。新增片关闭了两个具体认识缺口：固定 ACT 表示与原小预算下，修复既有 raw 错误受到必要条件的排除；固定两 law 图的共同节点势在五个终端汇合处精确失败。二者均不等于新的模型收益、全局 NDU 最优性、一般共同策略不可能或生产可用性。

固定范围为 `d6fe5ded0b7c7e4f018f4d1b359e344b790a3783` → `a2ec74eec54f9f2f5802e7535e8ba8601e2988ea`，一个提交，**36 个路径：35 个新增、1 个 README 修改**，全部在 `research/wsp_continuation_20261225_3b67`。36 文件共 215,889 字节，全部 Git blob SHA-1 与 SHA-256 核对；12 Python 只做 AST/compile-without-import，12 JSON 全部读取。两个 resident 参考文件与上一轮 d6fe 已审原件逐字相同，沿用该范围的审读；其余新源码、证明、协议、公开结果和静审说明均全文阅读。另运行自有 stdlib 读取器复核 27 个本地源码 pin、公开摘要身份和计数，未导入任何研究源码。[固定提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a2ec74eec54f9f2f5802e7535e8ba8601e2988ea)

本审读没有打开私有 NOOP 包、完整 ACT 几何证书、完整 Fraction 字典或私有输入，没有重放 72 个 head、592 个上游记录、模型、原生、LP、bound 或 ROOT_SAVED_AUDIT 程序。下文数值是源码与公开保存记录的交叉审查，不是本次重新计算了全部私有数值原件。该范围也写入 SAVED_PUBLIC_READBACK.json。[公开范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a2ec74eec54f9f2f5802e7535e8ba8601e2988ea/research/wsp_continuation_20261225_3b67/ACT_AND_TWO_LAW_PUBLICATION_SCOPE.zh.md)

## 一、ACT64：有效自由度与预算不同

固定 ACT 头为 2×256，bias 与未选 192 维不变。LoRA 支路涉及 64 个输入维度，A 为 1×64，B 为 2×1，原 B 非零且反对称。令 v=(B₀−B₁)A，则实数 gap 扰动是 v·h，且 ‖BA‖²=‖v‖²/2。该族有 64 个可变方向，不能因为矩阵秩一就称为一个可调方向。新证明正确区分两者。PRICE 理想保护是 H(v−v_old)=0，保存的 PRICE32、ACT40、ALL72 秩分别为 32、35、36，因此 PRICE 零空间维度 32，ACT 在其上仅再获得 4 个响应方向；这不证明任意大半径下的共同可分性。[PROOF.zh.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a2ec74eec54f9f2f5802e7535e8ba8601e2988ea/research/wsp_continuation_20261225_3b67/act64_geometry/PROOF.zh.md)、[PUBLIC_RESULT.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a2ec74eec54f9f2f5802e7535e8ba8601e2988ea/research/wsp_continuation_20261225_3b67/act64_geometry/PUBLIC_RESULT.json)

范数分母使用完整 512 个 head 权重，没有将被编辑的 128 元素当完整分母。历史 parent W 与通过原 F32 原语重建的 prospective child R 分别作预算中心，R 相对理想 rank-one 子空间的正交残差被保留。256 次 RNE32 参考操作是保存权重上的有限算术重建；记录中 head、encoder、decoder、backward、optimizer、候选与 LP 调用均为 0。[SOURCE.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a2ec74eec54f9f2f5802e7535e8ba8601e2988ea/research/wsp_continuation_20261225_3b67/act64_geometry/SOURCE.py)

40 个 ACT 样本的标签已经暴露，已有 20 个 raw 错误。两个中心各三个臂——实数无保护、实数 PRICE 理想保护、条件 F32 无保护外包——都排除这 20 个错误目标。六个摘要不是六组新数据。raw gap=ACT−ESCALATE，tie 选 ACT，ESCALATE 需严格负 gap。理想推荐 ACT 还需固定 T·ln5，T=2688.9150390625，对应约 4327.641807181408；保存外包约在 2506–2735。旧支路观察到的 gap 改变量最大值为 2.924560546875。该有限结果支持预算不足诊断，不是新训练收益。[RESULTS.zh.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a2ec74eec54f9f2f5802e7535e8ba8601e2988ea/research/wsp_continuation_20261225_3b67/act64_geometry/RESULTS.zh.md)

关键条件仍须保留：机器结论适用于**原 norm_report 门与额外精确 ACT 层范数门的交集**，假设有限 RNE32、gradual underflow、至多 128 个 dot 舍入节点。原 F64 范数门/libm pow 以及实际 torch.softmax 的全域误差并未被证明。理想 PRICE 等式既不充分也不必要于实际八字节保持。为形成必要条件排除，机器外包省略了 PRICE 字节门及全局范数门；因此不能反向作为完整验收。[PROTOCOL.public.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a2ec74eec54f9f2f5802e7535e8ba8601e2988ea/research/wsp_continuation_20261225_3b67/act64_geometry/PROTOCOL.public.json)

## 二、同时可变 A/B：仍未解除原预算排除

新片覆盖 A 全部 64 个有限 F32 坐标及 B 两个有限 F32 坐标，其他参数和原有限算术前提不变。用有限 F32 最大值约束 B 的 L1 范数后，相对固定 B 的额外保守项约为 6.10356255528464×10⁻⁵。144 次保存的 bound 调用是两个中心各 72 行，均非真实 head 或训练。两个中心仍排除 20 个 raw 错误目标及全部 40 个理想 ACT 推荐。[SOURCE.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a2ec74eec54f9f2f5802e7535e8ba8601e2988ea/research/wsp_continuation_20261225_3b67/act_variable_factor_bound/SOURCE.py)、[RESULT.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a2ec74eec54f9f2f5802e7535e8ba8601e2988ea/research/wsp_continuation_20261225_3b67/act_variable_factor_bound/RESULT.json)

必要预算计算使用保存的精确仿射界 M(r)=cr+k，而非显示小数拟合；对中心 Q 用 r≤L·sqrt_upper(‖Q‖²)+sqrt_upper(‖Q−W‖²)。公开近似如下，严格性以原精确记录为准。

| 必要条件 | 历史 parent 中心 | prospective child 中心 |
|---|---:|---:|
| 修复任一既有 raw 错误的 L 严格下界 | 0.9163581286 | 0.9148193124 |
| 相对原 0.005 的倍数 | 183.2716 | 182.9639 |
| 修复全部既有 raw 错误的逐行最大下界 | 0.9181585246 | 0.9166199525 |
| 任一正确目标理想 ACT 推荐的 L 下界 | 0.5520099488 | 0.5504217502 |

这些不是最小可行预算、充分条件或共同候选，原预算没有自动上调。在当前条件模型族中，不能把继续换优化器当成能够越过该预算障碍的证据；扩大表示、调整预算或 decoder 合同须另设前瞻研究。[BUDGET_NECESSITY.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a2ec74eec54f9f2f5802e7535e8ba8601e2988ea/research/wsp_continuation_20261225_3b67/act_variable_factor_bound/BUDGET_NECESSITY.py)、[BUDGET_NECESSITY_PUBLIC_RESULT.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a2ec74eec54f9f2f5802e7535e8ba8601e2988ea/research/wsp_continuation_20261225_3b67/act_variable_factor_bound/BUDGET_NECESSITY_PUBLIC_RESULT.json)

## 三、两 law 共同节点势：小而精确非零的终端缺陷

固定图有 396 节点、437 原事件边，最大 tick 为 6。primary 使用原 833 个精确闭包数；secondary 将原 binary64 概率转 Fraction 并按原合同逐行精确归一化。代码先按 parent/action/child 聚合两个 law 的概率，再检查共同 Markov 策略需要的控制边条件，没有把原事件级更强条件混作聚合条件。后验、费用和 tick+1 调用数分别保留，控制到达概率未被当作终端收益后验。[POTENTIAL_SOURCE.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a2ec74eec54f9f2f5802e7535e8ba8601e2988ea/research/wsp_continuation_20261225_3b67/two_law_terminal_structure/POTENTIAL_SOURCE.py)

若 rho(root)=1 且 rho(v)P₀(v|u,a)=rho(u)P₁(v|u,a)，共同 Markov 策略的占用量沿 DAG 满足 d₁=rho·d₀、x₁=rho·x₀。证明区分零概率、可达性和共享可观察政策；实际保存输入中 437 边两侧全正、396 节点都可达，state+fee 没有额外别名。[POTENTIAL_PROOF.zh.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a2ec74eec54f9f2f5802e7535e8ba8601e2988ea/research/wsp_continuation_20261225_3b67/two_law_terminal_structure/POTENTIAL_PROOF.zh.md)

旧诊断中 432 条边精确为零，五条失败为 174、215、256、297、344，均进入 tick 6 终端。最短反例在节点 167：两条正 primary 概率历史到达同一公开状态和费用，但 law 比值相差约 9.427817627381427×10⁻¹⁶，精确交叉积 Q64 为 [22,23]。这不是可用浮点容差归零的差异。公开摘录与已有 ROOT_SAVED_AUDIT 摘要在边列表、833 原数、396 rho、最短节点和终端深度上一致。本次没有再次执行那个旧回读程序。[POST_RUN_EXTRACT.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a2ec74eec54f9f2f5802e7535e8ba8601e2988ea/research/wsp_continuation_20261225_3b67/two_law_terminal_structure/POST_RUN_EXTRACT.json)、[ROOT_SAVED_AUDIT.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a2ec74eec54f9f2f5802e7535e8ba8601e2988ea/research/wsp_continuation_20261225_3b67/two_law_terminal_structure/ROOT_SAVED_AUDIT.json)

结果否定的是该节点势证书，不是否定全部共同策略、全部 LP 规约、鲁棒收益或全历史控制器。也不能给政策增加隐藏 law 标签或额外历史，再称为原共同 Markov 合同。[POTENTIAL_RESULTS.zh.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a2ec74eec54f9f2f5802e7535e8ba8601e2988ea/research/wsp_continuation_20261225_3b67/two_law_terminal_structure/POTENTIAL_RESULTS.zh.md)

## 四、终端缺陷 LP 设计仍未执行

新设计保留 d₁=rho·d₀−g·t，令 z*=t·pi；以 0≤z≤x、sum z=t、rho·x−g·z≥0 作线性外包，恢复共同政策时比较 z 与 z*。定义 D=sum g·t，奖励和 hinge 系数范围至多 2，得均值误差≤2D、CVaR误差≤40D、J误差≤12D；同节点调用数只取 tick+1，故误差为零。五个不同 tick 5 父节点的质量和至多 1，因此 D≤max g<18433/2⁶⁴。文中 36866、737320、221196 三个常数与上述倍数一致。[TERMINAL_DEFECT_BOUNDS_AND_LP_DESIGN.zh.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a2ec74eec54f9f2f5802e7535e8ba8601e2988ea/research/wsp_continuation_20261225_3b67/two_law_terminal_structure/TERMINAL_DEFECT_BOUNDS_AND_LP_DESIGN.zh.md)

两个 CVaR hinge 参数固定为 (1,1)：U₁₁ 只上界该固定 hinge 问题，不是全 η 搜索后的 CVaR 全局上界。下侧收紧相应均值/CVaR/J 条件后恢复的单一共同政策，仍须在原两个 law 下精确评价。1453 个 x、15 个 z、一个自由 tau、质量界 8，以及 dual 修补时独立满足自由 tau 的等式约束，与有限图合同一致；这些推导不是未来 LP 求解或候选验收已经成功。当前新增 LP、PMF、候选均为 0，原 159 个 F64 参数的可实现性也未证明。[TERMINAL_DEFECT_DESIGN_FREEZE.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a2ec74eec54f9f2f5802e7535e8ba8601e2988ea/research/wsp_continuation_20261225_3b67/two_law_terminal_structure/TERMINAL_DEFECT_DESIGN_FREEZE.json)

## 五、原件保全与运行状态边界

已完成诊断保留最终原件身份，公开摘录准确说明自身不是全部私有证书。可见本地 pin 未发现冲突。但入口不提供逐计算步骤完整 crash prefix：ACT64 后段才落 CERTIFICATE，variable 的 144 次界与预算必要性各行末尾集中写；potential 先落 PRECHECK，却在后段才落 residual/Fraction 字典和最短 witness。中途断言或硬杀时，不能承诺每个已经计算的中间值均已持久化。这不推翻现存完整成功原件，也不构成重跑理由；未来新运行需要单独版本的持续 journal 保全。[ACT64 源](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a2ec74eec54f9f2f5802e7535e8ba8601e2988ea/research/wsp_continuation_20261225_3b67/act64_geometry/SOURCE.py)、[variable 源](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a2ec74eec54f9f2f5802e7535e8ba8601e2988ea/research/wsp_continuation_20261225_3b67/act_variable_factor_bound/SOURCE.py)、[potential 源](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a2ec74eec54f9f2f5802e7535e8ba8601e2988ea/research/wsp_continuation_20261225_3b67/two_law_terminal_structure/POTENTIAL_SOURCE.py)

pocket4 是纽约时间 2026-12-25 12:44:41.853 的非原子跨文件快照：114 completed、2 failed、0 running；可用内存 6,271,344,640 小于要求 8,589,934,592 字节，声明剩余窗口 15,207,314 小于要求 36,365,000 ms，故为 HOLD_NEW_TRAINING_FORWARD_WINDOW。初次四文件读取因 65,536 字节上限被拒绝后，仅只读其余三文件；未改权限/控制根。无新模型、quote/trade 权限、自动交易或 broker 下单。它不是本审读时刻的 live 状态。[REFRESH_20261225_1244_NY.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a2ec74eec54f9f2f5802e7535e8ba8601e2988ea/research/wsp_continuation_20261225_3b67/pocket4_status/REFRESH_20261225_1244_NY.json)

## 六、集成与仍开放的事项

可原样保留的新证据是：正确的 ACT 几何/范数中心、条件有限 F32 排除、可变 A/B 必要预算界、精确节点势反例、局部终端缺陷设计。仍开放的是：更广模型族的受控修复、完整实际 softmax/norm gate 机器合同、新样本确认、共同策略实际 LP 候选与原 law 验收、159 参数可实现性、训练硬件成本对比、自然四模态收益、生产激活和全局 NDU 最优性。本片没有修改生产 Rust、权限或工作流，未新增这些事项的成功证据。

IMMUTABLE_GIT_OBJECTS.json 给出固定 root tree `ce594761c13b152a50be342a5630cfb5fbc459c4`、研究作用域 tree `f117e7f8c51a7bfe0164caec9df2ef22e4b36fc0` 及四个新增目录的树身份。README 是唯一修改文件，须保留研究分支的其他并发内容并合并增量；不要用整个 main 作用域覆盖本分支新增目录。远端 ref 由 root 独占，本审读没有 Git 写入。
