# B2 严格二原子 C0：独立全文静审

## 结论及覆盖

在本包声明的固定实数问题及一次有界运行范围内，未发现要求修改封存源的确定数学、ABI 或执行接线阻断。可交根代理按原请求启动唯一一次资格；这不是资格已经通过，也不是整个生产浮点图、硬生成器或全域误差的认证。

全文阅读了 `ndu_b2_strict_c0_v1` 的 19 个 manifest 成员（15 Python、四份合同/理论）以及 HANDOFF、STATIC_PREPARATION、SOURCE_MANIFEST、COUNTING_SCOPE_ADDENDUM。19 成员完整 SHA、11 份继承源与原件逐字比较、15 AST/不执行的 compile，共 124 项元数据检查通过。工具退出 0。没有候选导入、函数/数值案例执行、模型/native/新 target/H/Git/Rust/CI 调用。原 B2 RESULT 的 1,311,551 B 完整 SHA 已核，本审没有解析或重新计算其数值。

源 MF：`4d69867409d43c80c2bd54079a456e284c745187479b739c1d6dffc5f063bada`。全部读取身份和逐项结果在 READ_LIST.json、CHECKS.json；原源未改，不提供替换 patch。

## 1. 正 raw law、整盒门与 score 范围

`strict_c0.forward` 对两个正 raw 权重作精确 Fraction 归一化，要求 d=x+−x−>0、孩子在共同盒、rho/kappa/A 非负。归一化权重 q、p 下，population 矩 C=pq d²、B=pq d(v+−v−)，因此 Z=B/C=(v+−v−)/d。没有把 covariance 强制设成 1。

S=qv−+pv+−A R(Z)、R=tanh² 的两个 child 偏导为 q+A R′(Z)/d 与 p−A R′(Z)/d。|R′(Z)|≤2|Z|≤2W/d，故 `min(p,q)d²−2AW>0` 保证整个共同方盒上的严格单调性。常量向量处 Z=0、S(c,c)=c，所以 S 落在孩子最小/最大值之间。源码先检验整盒门，再把风险外包得到的 score 与这一已证明范围相交，顺序和符号正确。S04 的整盒失败在 exp 前拒绝。

新参考盒是精确 −7/20；历史 adapter 的 `-.35` 是另一个 binary64 数。`experiment.row` 用历史 F64 端点重核原 certificate，再在新精确盒重新计算 margin；没有偷换这两个端点或改旧 adapter。

## 2. exp、tanh²、192 次反解

逐字继承的 `action_ce_intervals.py` 把非负 exp 参数缩到 ≤1/2，Taylor 保留到第 64 项，首漏项为第 65 项，后续比率由 y/66 控制。几何尾界、向外 192-bit 取整、后续平方和负指数的倒数处理保持严格外包。参数 |x|≤64 是拒绝门。log 的范围缩放与 atanh 奇次级数余项、负缩放指数的带符号区间乘法也一致；未新增浮点超越函数。

正 exp 区间经递增函数 (e−1)/(e+1) 得到 tanh 区间；`square_interval` 跨零时取零下界，否则取两端平方的最小/最大值。A≥0 的 score 端点方向正确。

F(y)=(1+rho)y+kappa y³ 严增且满射。固定初始区间 `[min(0,v−,v+), max(0,v−,v+)]` 满足 F(a)≤min(children)、F(b)≥max(children)，能夹住两个 score 端点。`bisect_target` 恰执行 192 次，精确命中后仍完成余下次数；初始两端、192 中点、最终两端共 196 次多项式。最终检验 F(left)≤target≤F(right) 和宽度≤原宽/2^192。合成根区间的总宽界 `2D/2^192+(S_U−S_L)/(1+rho)` 正确，另有固定 2^-160 门，不追加迭代。

32768-bit 门用于输入和显式 rational/polynomial 接点，不等同于给继承级数所有内部整数施加同一位数限制。资格保留最终精确端点证书，不声称保留全部中点轨迹。S01 的 F(1/4)=561/2048、S02 的均值 7/24 与线性根 7/27、S03 的跨零平方 `[0,1/16]` 与源一致；这是人工代数审阅，未执行函数。

## 3. 保存字段及两种孩子解释

全文原 `modal_finite_objective.evaluate_row` 确认 external 先 Stop，后四 modality 各按 (−,+) 排列，continuation 净值为 gross−terminal−current−dynamic−critic。加回 current+dynamic+critic 得到 gross−terminal；terminal 只在 gross 范围核验时加回，不作为前向输入。Stop precritic 为 external[0]+critic=gross−static_total[15]。两个参考共用这个精确 Stop。

第一参考直接解释 native 六 input words 的孩子字；第二参考用原保存硬收益构造 canonical 有理孩子。同 raw law、增量、投影系数，分开计算，不回填旧返回或恢复旧 native handle。

`saved_inputs.word` 位级解释有限 binary64，原词另存，实数 ±0 合并为 Fraction 零。动作/routing 要求完整 `<f8`、shape、bytes、data_hex、SHA，并原字写出。系数及历史 scalar/net/row/global 仅从公开 JSON float 重新编码，明确标记为 PUBLIC_JSON_F64_PROJECTION_NOT_ORIGINAL_TYPED_CAPTURE。

保存点相对新实数区间的差是逐点外包。即便用原孩子词，它也可能包含 law 归一化、C/B、tanh、求根等多阶段机器差异，不能单独称求根残差；canonical 差另含旧孩子输入舍入。均不自动给出全域算子 epsilon 或整个 IEEE 图证明。

## 4. 原费用和行/context CE

`saved_inputs.fees` 与原 `mm4_fees.py` 对齐：PRICE=1/2000、原 emit/refine/extra F64 分数、visible=16459/16455、16 个静态 mask、terminal/current/dynamic/critic 全位置保留。terminal 在孩子内，current/dynamic 在 F 逆后，critic 在行 CE 后；后置费系数为 1，不乘 1/F′，不冒称硬件耗时标定。

`ce_combine.from_actions` 下 action 产生较大 LSE，因此 raw 行下界为 −LSE_lower.hi/4−critic，上界为 −LSE_upper.lo/4−critic。normalized 行加同一 raw log-mass 区间/4，端点匹配。共享运算来源的相关性忽略只放宽区间，不破坏外包。

`equal_context` 明确固定精确概率 1/2，用数学 log(2) 构造等权实数参考，不重建机器 `-np.log(2)`。实际 context 公共词缺失；global F64 点减该参考包含未知 raw-context mass shift。normalized 行版本还包含各行 raw-mass 模型差，不能先平均这些偏移再从根扣除。源码 unknown/false 范围标记正确。

## 5. 计数与保全

四个合成语义组中 S03 是平方 helper，不是 C0 前向。两个合成成功 C0、一个合成拒绝、16×2 保存记录参考，共 35 请求、34 返回、1 预声明拒绝；68 个逆目标、13056 二分中点、13328 多项式计算。

直接 C0 exp API 为 34 次。LSE 为 4 行质量+16 行端点+1 数学 log2+16 context 端点，共 37 次。addendum 正确区分内部调用：LSE 内另有 134 次 exp_point、74 次 log_point；包含直接调用的 exp 结构总数为 168。它们是同一次资格的函数边界，不是独立科学实验，也不是本审实测计数。S03 helper 及内部多项式另有口径，不能把 35 叫做所有 Python 函数调用总数。

`interval_call` 先保存请求，完整 exp/LSE 返回在后续检查前保存；原 LSE 返回含每个 shifted exp 区间。内部 log locals 与逐步中点未新增仪表，不声称全捕获。C0 domain/score/initial/final bracket/complete 返回同样先存后验；checks_after 先保存结果和检查再断言。

`COMPLETE_STUDY_RETURN.passed=true` 在最终 counts 断言前保存。因此单个 complete 返回或 passed 字段不是成功门，必须联合 exit0、最终 RESULT、完整计数和归档。COUNTING_SCOPE_ADDENDUM 在 19 成员 runtime MF 外，由 HANDOFF 的原 SHA 绑定；本 peer 已核，最终发布/消费需保留该原件，不用为此改已冻执行源。

## 6. 一次 runner 与失败范围

`run_once.py` 先核 19 成员；actual_v1 exclusive mkdir 后才有一次 child，ZIP 也 exclusive create。没有自动重试或覆写原失败。八份生产/研究参考源在新执行闭包中只作原字校验，不导入 NumPy/model/native；实际模块为 stdlib、四个新模块、继承 IO 和 strict dependency。

55 秒 wall、40/45 秒 CPU、512 MiB AS 是 child 边界；外层归档和全字 CRC/SHA 读回明确在 child wall 外，不能称整个进程族的总预算。没有 affinity/配额/独占硬件或实测完成保证。子保全为单文件 8 MiB、累计 32 MiB，外层控制另加。旧 runner 逐成员全读 ZIP 并比较原字，并非 streaming 大档实现；此固定小输出范围未见确定内存矛盾。

可捕获 Python 错误会保留 failure、返回前缀、完成组；timeout/OS 硬资源终止只能保留已经落盘的前缀和外层状态/两流，不保证 child 的 FAILED/counters/final-index 已写完。不能把缺尾解释成未调用。输出耗尽或保全错误也可能阻止末尾报告；必须以外层非零状态和实际已有文件报告。

Retainer 对文件 fsync 并完整读回，没有目录 fsync；外层 controls/ZIP 使用普通写入。可声称运行时原件读回，不能扩大为掉电后目录命名空间持久 ACK。该限制不构成本片所声明小型文件协议的新增数学/数值阻断。

## 后续实际验收

唯一运行之后至少核 request/PROCESS/两流、source before/after、最终 RESULT 与 COMPLETE_STUDY_RETURN、35/34/1 与 34/37 direct API 原件、68 对最终根证书、8 行和 8 context 返回、完整保留索引与 ZIP 逐字/CRC/SHA。失败或不完整必须保持原态。本 peer 不预填这些实际结果，不重放旧资格，不据静审推断点差大小、速度或成功。
