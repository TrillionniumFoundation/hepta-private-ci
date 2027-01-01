# 固定二次收益 dyadic selector：13 项资格合同（SOURCE_ONLY）

## 1. 本包的对象与现有原件

唯一候选是 Root 已全文审阅的 272 行模块，Git blob `323c9247726115b1117520ec962ce46769a6b987`，11821 B，SHA256 `f9a42b93d2f42acc3085ff9b26d18fa5ea8b1b0a44a8d63e7f682d88f8c6a70f`。本包保存为 `quadratic_grid_selector.py`，字节未改。原数学定义仍为
`F = mu - beta*delta*(sqrt(1+variance/delta)-1)`，固定概率、固定逐事件收益 `Y_i(t)=c_i+b_i*t-a_i*t*t`，`a_i>=0`，`t in [0,1]`。没有改 H，没有把 beta/delta 另一参数族混入。

候选的全网格证明、18 次导数符号加至多一次邻居比较及适用范围见已交独立审阅 blob `489871ecbe05c46254b99563fd7e0bb8f5252e8a`。此包只准备有限资格；作者没有做 AST、import、候选执行、参考执行、模型或 provider 调用。所有旧实际不重放。

## 2. 固定菜单与独立期待

顺序严格为 G01–G08、N01–N05，完整精确有理输入是 FIXED_EXECUTION_SPEC.json。wire 必须约分且十进制字符串规范；布尔 grid 必须保留为 bool，不能转成整数。

| ID | 范围/独立理由 | 固定期待 |
|---|---|---|
| G01 | 单事件 -1+3t/5-t²，峰 3/10；16 位全网格 | j=19661；连续峰值 -91/100 |
| G02 | 单事件 t-1；16 位全网格 | j=65536 |
| G03 | 单事件 -t；16 位全网格 | j=0 |
| G04 | 两个不等常值的固定非退化 law；16 位全网格 | 全网格都最优；32768 仅为候选固定搜索约定 |
| G05 | p=(1/2,1/2)，mu=-1/2，v=(t-3/8)²/4，delta=3/2 | j=24576；连续峰值 -1/2 |
| G06 | p=(1/3,2/3)，beta=0，mu=-2/3+25t/48-5t²/6；穷举 9 点 | j=2,3 同为最大；候选局部 tie 取 2 |
| G07 | p=(1/4,3/4)，mu=-2+3t/64，v=3(1+t)²/16，delta=27/80；穷举 17 点 | 唯一 j=8，F=-323/160 |
| G08 | 三事件不同二次曲率与同事件随机费用；每个二次峰 5/12；穷举 17 点 | 唯一 j=7 |
| N01 | beta*(upper-lower)>1 | SelectionRefusal，原精确消息 |
| N02 | a<0 | SelectionRefusal，原精确消息 |
| N03 | 概率精确和不为 1 | SelectionRefusal，原精确消息 |
| N04 | 两端都在盒内但二次顶点越过 upper | SelectionRefusal，原精确消息 |
| N05 | grid_bits=True | SelectionRefusal，进入有理构造前拒绝，工作计数 0 |

G07 的导数为 `3/64*(1-(1+t)/sqrt(1+5*(1+t)^2/9))`，仅在 t=1/2 由正转负，平方根在那里是 3/2，给出表中值。G06 的均值峰为 5/16，bits=3 的左右相邻点距离同为 1/16。G08 的常数项已经减去同事件费用 (0,1/8,1/4)，不会先取费用均值后丢掉协方差。它是合成固定 law，不是已观察物理成本或真实 decoder 数据。

五个 16 位例通过独立解析形状证明覆盖全部 65537 点，不假称穷举。三个小网格分别完整枚举 9/17/17 点，要求选中点严格大于每个非最大点的上包围；预声明并列例需要精确相等。所有正常例额外接合 5 个不同 t 的直接事件矩到候选 mu/variance 多项式，这只是系数检查，不替代独立最优性比较。

## 3. 独立参考器的数学与隔离

direct_quadratic_reference.py 不导入候选，不调用候选 moments/derivative/compare，不复用候选多项式系数。每个 t 从逐事件 Y 与 Y' 计算：
- mu=sum pY；
- v=sum p(Y-mu)²；
- mu'=sum pY'；
- v'=2 sum p(Y-mu)(Y'-mu')。

对于 C=1+v/delta>=1，令 S=2^160、n=floor(C.num*S²/C.den)、k=isqrt(n)。明确检查
`k²*C.den <= C.num*S² < (k+1)²*C.den`。
若左端等号，sqrt(C)=[k/S,k/S]；否则为 [k/S,(k+1)/S]。这给严格分数区间，使用任意精度整数，没有 float 转换或经验误差。

F 区间从同一 C 区间单调替换；导数区间直接包围 `mu' - beta*v'/(2*sqrt(C))`，有号项先分别算两端再取 min/max。比较区间含零而非精确等号时明确 ReferenceUnresolved，不从候选的平方判号回填。相同直接 (mu,v) 可数学证明精确同值；beta=0 的点区间也可证明不同方差下的均值 tie。无额外求根精度重试。

候选中 sqrt/H/model 调用都为 0。参考器的 isqrt 是本次新增标量资格工作，必须另外计量；不得把它说成“全程零风险算术”。本包不调用既有 Torch 风险核、H 模块或旧科学 runner。

## 4. 固定调用与资源上界

成功时唯一菜单：
- 13 次外部候选 entered，8 次真正 returned，5 次精确抛出拒绝。
- 两个模块各加载一次；零训练、模型、Torch、provider、参数写入。
- 候选导数查询最多 5*18+5+6+6=107，邻居比较最多 8。
- 参考全局点固定 20+9+17+17=63，其中 beta>0 的 54 点各一次 isqrt。
- 五点系数检查固定 40 次直接矩；导数参考最多 107 次；邻居两端最多 16 次。总直接矩调用最多 226。
- beta>0 导数参考最多 5*18+6+6=102 次 isqrt；beta>0 比较最多 7*2=14 次；加固定 54，参考 isqrt 上界 170。实际 started/completed 单列，不把上界当实测。
- 候选保持原 4096 输入位/32768 检查结果位/100000 有理操作限额；参考保存标量检查限 4096 位。这里的位数不是 Python 内部乘法/gcd 临时空间的最大值，物理内存门另管。

唯一 child：Python -I -S -B，CPU 25/30 s，AS 256 MiB，单 CPU，FD 64，CORE 0，每流 FSIZE 2 MiB，worker 35 s 软检查；owner 总监督 45 s。无子孙进程由候选创建。owner 只发一个 worker；不知道进程树静止的情况不作证明。

沿用已审 analytic v1.1 owner 的可靠写入、第一异常与 close 附注、源前后、单 child 收尾、完整流保存结构。新增的菜单接合只消费保存 JSON，未在 owner 重算参考/候选。目录初始仅 8 个 runtime 文件；严格 6 MiB 空间门不降低。两流最多 4 MiB、两回执最多 512 KiB，外部 owner stdout/stderr 另预留 320 KiB；最终精确源码总量由 SOURCE/RUN freeze 与交付索引列出。

## 5. 输出、失败与 source identity

成功流为 15 条 JSONL：start，13 条完整 case，small summary。每条 case 保留原输入、候选完整 journal、直接事件矩、每次参考整数根的原整数/不等式端点、独立全局证法或完整穷举、拒绝 traceback、reference 前后计数。每条写入须 exact-write、flush、fsync；回执不能用 hash 代替这些原字。

外部 entered/returned 与候选内部 candidate_returned 字段分别保留。一个拒绝算真正进入后抛错，不算成功返回。已经留存的 case 不重做；发生非预期异常即停止，保存完整已知当前 journal 和其后未运行范围。硬杀或不可写介质时不能保证当前半条流完整，owner 会拒绝缺失末 summary 的输出，禁止把前缀当全菜单 PASS。

worker 在 finally 核自己、两模块和规格全部前后身份；owner 核全部 8 runtime 与真实 interpreter 前后身份。任何 source 变动、输出 cap、未解参考符号、缺日志或最终写入错误均失败。保留原 first_error，同时列 integrity/stream/close 错误，不以收尾异常覆盖首错。

Root 在新独占目录只 materialize runtime 8 件，再以 RUN_FREEZE 的真实 hash 启动 LOCAL_OWNER.py。作者不发起运行。所有预拒也须由 Root 外部 create-only capture 完整 owner stdout/stderr；即使输出目录尚未准入，也不得把截断的工具展示当完整原流。新重试必须新 request/owner identity，不能偷偷复用已有输出目录。

## 6. 结论边界

通过仅表明冻结 8 个正常例与 5 个拒绝的数学/接口资格。未证明所有合法 4096-bit 输入都会在预算内完成；未证明机器波形、MSE、概率估计、成本或 H 逆；未证明 shared actor、全神经参数、当前 image/speech 任务改善。合成二次系数如来自 target 只能作为 teacher/合法完整目标，不能自动部署给无 target 的 actor。

候选输出是精确实数 law 的指定 dyadic grid 最优；float 混合算子需独立误差桥。H 仅在已知共同逆域且 H'>=m>0 时把 RHS gap 除 m。本菜单不执行 H，也不通过合成区间冒称实际 H/FW 资格。常数例只有全体最优，32768 不是数学唯一最优或全局最左 tie。
