# Q8 可表示性与可见历史控制器：独立源码全文审阅

## 1. 结论、身份与审阅范围

最终读本 `q8_actor_reference.py` 为 10,520 B，SHA256 `914777e43c01b311f56cb09533c35fab4da3e80cffa5fc9d225a710c01e2a3ac`。已全文静读其全部输入、Farkas 反例、可见 lift、四状态控制器、282 历史关系、六个注册拒绝和 main 保存路径。结论为 **CONDITIONAL_SOURCE_ADMISSION**；在下面明确的有限输入／在线事件合同下，没有剩余确定数学或在线标签泄漏 must-fix。

作者是 root，审阅者是 ndu_theory_resume。作者修前完整 10,359 B / `405fbfbeeaf9c1ccc79d88f29a9d69198c68d4932235faf1b1dc462f61bfd01a` 原字保留在 provenance，最终修订逐字差分另存 EVENT_VALIDATION_CLOSURE.patch。该修订闭合原 any 短路导致的后续事件未校验，不删负例或放宽事件类型。

另完整保全 physical_model 20,182 B / `2885a606e296a17a05374e79a583d623f19d99c79784abf48fa8ee5ee5dc97fb`。本次对它只核 fixed-choice／clock／state-bound／build_graph 的动作、历史、预算及固定策略接线；这不是重新审阅其全部数值 JVP，也不是运行 physical graph。两份策略定义的 AST 函数体逐字结构相同，元数据见 ADDITIONAL_SOURCE_JOIN.json。

未执行 run、verify_all_histories、contradiction、actor、lift_action、候选测试或任何数学函数；未调用 H／Git。只做纸面、源码阅读与标准库 AST/JSON/SHA/归档元数据。所有 actual 保持 null。

## 2. 同特征别名与 ABA 的精确阻断

对二类 A/B 的 score 差 wᵀφ，登记要求 yᵢwᵀφᵢ≥bᵢ。若 tᵢ≥0 且 Σtᵢyᵢφᵢ=0、Σtᵢbᵢ>0，则对全部不等式加权得到 0>0，故无实权重可行。源码 contradiction 保存每一有符号行、左侧和右侧，而不是只返回一个不可行 flag。

同特征例中 φ₁=φ₂=(1,0)、y=(1,−1)、b=(1,1)、t=(1,1)。两有符号行抵消，右侧为2。ABA 例中 φ=(1,−1),(1,0),(1,1)，y=(1,−1,1)，t=(1,2,1)，有符号加权和为 (0,0)，右侧为4。这两组是确切整数证明，不依赖浮点优化器或矩阵求解器。

ABA 的三特征互不相同，却仍不可由登记的仿射 margin 表示，正确反驳“编码不同就自动线性可分”。有限样本若有严格分离，可整体缩放到单位 margin；因此此阻断不只是某个任意 margin 数值过大。其输入只限定这两类的 score 差和共同可比动作，不能直接外推到额外可见信息、不同 mask 或任意非线性网络。

N01 把 ABA 乘子换成 (1,1,1)，左侧变为 (1,0)，不再是合法 Farkas 证明，应被 STRICT_LINEAR_CONTRADICTION 拒绝。该负例验证的是证明记录不能被随意替换，不是在寻找一个新可行 actor。

## 3. 可见 lift 的含义及信息边界

lift_action 只接受精确键集 {x,history}；x 必须为登记的整数 −1/0/1，history 至多3个已发生事件。它先完整校验所有事件，再构造

\[
\phi=(1,x,\mathbf1\{\text{过去发生过 Reset}\}),\quad
\operatorname{score}_A=1-2\phi_3,\quad \operatorname{score}_B=0.
\]

登记的无 reset、含 reset、无 reset 三条观察分别产生 A、B、A，且胜出 margin 都等于1。x 在这组显式权重里系数为零；打破别名的是可见过去 reset 位，而非最优标签、未来 child 价值或目标收益。

offline_lift_labels 只用于 run 中的离线检查，lift_action 的函数参数及内部调用没有读取它。额外 future_label 键被 VISIBLE_ONLY 拒绝。该三样本 lift 是一个有限可表示性构造，不能冒充当前 Q4 在这些任意历史上的完整策略；当前 Q4 的准确控制器由下一节四状态 FSM 给出。

输入事件的真实性是外部合同：history 必须由实际已确认执行事件形成，不能由在线调用者伪造一个“过去 reset”。语法检查能拒绝未来标签字段，不能仅凭一个字典证明事件真实发生。这不是读目标标签的隐藏路径，而是所有历史状态接口都需要的来源接线条件。

## 4. 四状态 FSM 与固定 Q4 策略的精确对应

四个 memory 状态的意义可表述为：

| memory | 此时固定动作 | 可到达的关键前缀 |
|---:|---|---|
| 0 | A | 本请求初始空历史 |
| 1 | B | A/e0，或 A/e3 后成功 Reset |
| 2 | Reset | A/e3 |
| 3 | Stop | 其余历史 |

memory 初始为0。按源码 EVENTS 次序，memory0 在 A/e0 后到1、A/e3 后到2，其他事件到3；memory2 在 Reset 后到1、其他事件到3；memory1 与 memory3 的任何后续事件均到3。由事件长度归纳，该表恰实现 direct_history_rule。

四个动作 score 是同一个 4×4 one-hot memory 线性头：所需动作的当前列为2，其余为0。合法 mask 中包含所需动作时，最大分数唯一，margin为2，动作顺序不影响结果。actor 只读 memory 与合法 mask；REQUIRED 是预先编译的固定策略动作，并非在线读取的目标或 optimal 标签。

物理模型 `_fixed_choice(history)` 与本文件 `direct_history_rule(history)` 的 AST 函数体完全相同：root=A，A/e0=B，A/e3=Reset，该 Reset 后=B，其余=Stop。该连接由源码关系给出；本审阅没有调用 build_graph 来“验证”同一作者公式。

共享指两请求使用同一转移表和同一 score 参数。每个请求仍必须有独立的 memory 实例，并从0初始化；不能把两个请求的可变 memory 混为一个状态。物理 Reset 不把控制 memory 重置为0：A/e3 的 Reset 必须把2变为1，否则会错误地再次选 A，或失去需要的 B 后续。物理 origin/raw/clock 的具体更新仍由原物理图合同负责；本 FSM 本身不重新证明那些数值关系。

## 5. 282 历史范围、预算与 mask

源码从 n=2、k=1、b=8 展开全部合法历史，而不只展开当前策略访问的路径。一次 Reset 保持 n、令 k−1、b−1；一次 Flow 对两个动作和四个原子各展开，令 n−1、b−2−1_{atom=3}。Stop 是每个状态的输出动作，不新增 child。

登记根满足不变量

\[
b\ge 1+3n+k.
\]

Reset 后两侧同时减1；Flow 最多扣3，而 n 减1，故不变量保留。它保证剩余任意 Flow／Reset 及最后 Stop 的资源预留足够。因此在这个登记域内，legal=(Stop，若k>0则Reset，若n>0则A/B) 与真实预算门一致；不需要另删某个 b 不足动作。对较小初始 b 或其他费用，不能直接复用该简化 mask。

令 T(n,k) 为历史节点数，递推为

\[
T(n,k)=1+\mathbf1_{k>0}T(n,k-1)+8\mathbf1_{n>0}T(n-1,k).
\]

纸面得到 T(0,0)=1、T(0,1)=2、T(1,0)=9、T(1,1)=26、T(2,0)=73、T(2,1)=282。于是源码的 `<300` 上限容纳全部展开，最终 `==282` 是完整性检查而非任意抽样。

这是一棵请求无关的抽象事件树；同一结构与策略适用于两请求、所有登记 θ，所以与物理图的 2×282=564 节点相容。它没有实际生成这564节点，也没有检查其风险值。固定策略每请求可达14节点、共28节点，是这棵完整历史树的子集；282检查的意义是也覆盖了偏离固定策略后的历史动作定义，不是“282条不同最优策略”。

源码通过完整 mask 检查保留 k=0 无Reset、n=0 无Flow，以及 n=0,k>0 时仍有 terminal Reset 的原图语义。它没有把 Reset 折扣成 γ，也没有改物理时钟；本模块根本不计算任何风险值或费用效用。

## 6. any 短路缺陷的准确闭合

修前 lift_action 在 `any(event_tuple(e)==('reset',) for e in history)` 内边遍历边校验。若前面已有合法 Reset，any 会短路，后面的非法事件可能从未经过 event_tuple。具体输入为 history=[['reset'],['future_label','A']]。

最终版本先建立 `events=[event_tuple(e) for e in history]`，确保全历史都校验，再对已校验 events 使用 any。上述第二个事件长度不是3、类型也不匹配 Flow，必在 event_tuple 被 FLOW_EVENT 拒绝。N06 同时登记精确 code，因此不会把任意异常当作该修订通过。

EVENT_VALIDATION_CLOSURE.patch 只含：预先全历史校验、增加 N06、最终 stdout 的 negatives 从5改6。旧源码原文保留。本审阅确认的是静态控制流必经该门；没有运行 N06 或将其记为实际通过。

## 7. 全六负例的纸面拒绝路径

| 登记 | 改动 | 必经的预期关系 |
|---|---|---|
| N01 | ABA 错误乘子 (1,1,1) | 左侧不为零，STRICT_LINEAR_CONTRADICTION |
| N02 | 观察额外 future_label | 精确键集失败，VISIBLE_ONLY |
| N03 | memory2 遇 Reset 错到3 | A/e3/reset 应选B却选Stop，EXACT_POLICY_MISMATCH |
| N04 | memory1 的 mask 删除B | REQUIRED 不在合法集，POLICY_INFEASIBLE |
| N05 | memory=True | strict int 拒bool，MEMORY_TYPE |
| N06 | 合法Reset之后夹带非法future事件 | 全事件预校验，FLOW_EVENT |

reject 函数只捕获本模块 Rejected，并继续要求 code 完全等于登记的预期 code。其他异常和意外接受都会失败；这与只捕获任意异常就称负控通过不同。每个变异在固定输入上都非 no-op。

输入通过 `encoded(data)==encoded(REGISTERED)` 绑定完整登记结构；重复 JSON 键另拒。bool 与 int、float 与 int 在 canonical 编码中不同，不能靠 Python 的 true==1 混过该输入门。公共小函数不声明为任意恶意对象提供统一异常接口；本次结论针对这个完整固定输入和登记负例。

## 8. 运行外层与未闭合事项

main 的 CPU soft/hard 为10/15秒，AS128MiB、FSIZE2MiB、NOFILE32；输出目录 create-only。成功时保存 SOURCE、完整 INPUT、RESULT、PROCESS，并重读 source/input 确认原字不变。程序没有执行 physical graph、risk、gradient 或 training，结果字段明确这些调用为零。

这不是 Q4 的 work120/close60/absolute180 完整载体。当前小入口没有独立 absolute wall 关闭机制，没有在 run 前完成失败前缀保全，也没有外部 exec/poll 来源验算；输入原字先 read_bytes 再检查64KiB。这些边界不能被本数学／在线接口 peer 默认为已闭合。未来若实际运行，root仍需固定真实输入、外部 timeout、source前后pin、完整 stdout/stderr/exit和失败原件；作者给的资源帽不等于实测完成保证。

尚未证明的事项包括：当前 Q4 固定策略最优、参数训练改善、任意最优表可由这个4-state actor表示、真实在线历史来源、learned encoder充分性、真实媒体生成和HIA资格。FSM是已登记 fixed-own 策略的一种精确表示；optimal table 的 max-lower hint 或完整图最优策略不能自动代入这个表示定理。

最终 must_fix=[]；旧 any 缺陷在唯一最终读本闭合。结论只为上述有限源码与条件的独立审阅，actual=null，root execution/admission 未由审阅者填写。
