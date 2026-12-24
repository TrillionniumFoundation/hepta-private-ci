# 十项端点状态资格：限定独立源码审阅

## 结论与身份

已读范围未发现确定代码阻断。候选根为 `/home/qian-qi/.cache/ndu-e96-robust-vertex-lp-source-282018167c22-v1/numeric_endpoint_state_qualification_review_v1`。全部 8 件 30,399 B 完整首末读取相同；SOURCE_MANIFEST.json 为 962 B / `0730b360f92a473f8fa260d4c14ac85d1d7f28b5741c8b345857523ca80630c3`。两组实际新增行数为 393 与 129，均小于 500。

本审阅没有导入、AST、compile/exec、运行资格、模型、NPZ、LP、AD、exp/log、H 或 Git。这里审的是未来有限资格的程序，不能把源内预期结果当实际通过。最终 assembly/source freeze、publication receipt 与实际 H 请求尚未由本审阅核定。

## 1. 实际调用与夹具边界

state_cases 导入真实 Search、动态 Work、父 Checker 及 e96_saved_registry.compare。BaselineReuse 是从固定完整源码中仅提取原 ClassDef，方法体不改；显式内存夹具构造 __new__ 实例，只调用 begin、close_trial、finish、report。其实际需要的全局 Path/json/SEEDS/need 等已提供；没有调用 admit、attempt、open_volume、物理 endpoint 或真实 NPZ reader。

MemoryReads 的文件正文、512 行、16 卷、28 个 NPY 成员、读取 reservation、trace EOF 等都是显式合成假设。parent_join 直接设置每 trial 的 rows、origin/hit 和 member 尺寸后核父 close/finish，未逐行调用 Checker.endpoint。报告必须保持这个范围，不能当 512 行真实来源、数组字值或 gzip 行解析已验。

七个可完成的前置状态场景连接 Search/Work/cache/parent；首错专例 reserved_then_failure 只运行 Search，两个最后的伪造案例各先完成合法单 origin 夹具后注入指定错误。原 PROTOCOL 的“前八项运行真实 Search 和 Work”应明确首错专例这个例外；已通知作者与 Root，不影响已读程序的实际分支。

## 2. 十项案例逐项对应

| 案例 | 实际检查出口 |
|---|---|
| all_word_rejected | 24 槽参考拒绝、0 trial、0 origin/hit，Search/Work/cache/parent 完整收尾 |
| all_word_unresolved | 24 槽未决、0 trial；状态不能写成实际端点拒绝或不可行 |
| only_one_seed_starts | 只有 7103/k0；一个 origin、512 origin rows、0 hit |
| delayed_first_qualified_slot | 只有 7103/k3；前槽不产生物理 trial 或 origin |
| same_seed_origin_then_hit | 两个 trial；512 origin + 512 hit；endpoint attempts 为 1536 |
| first_five_gate_accept | k0 cheap 拒绝、k1 接受；其余六槽跳过，原 k3 未决标签仍保留 |
| reserved_then_failure | 首错锁存、next 和第二次 fail 产生指定 ValueError，尚无物理启动 |
| unresolved_and_actual_rejected | 同 seed 有未决和一个实际拒绝；结论仍保留未决 |
| forged_origin_for_unstarted_seed | 给 8207 伪造 origin，父 constructor 在 complete_saved_baseline_reuse 精确拒绝 |
| forged_three_origin_fee | 先核单 origin 全 registry 为真，再把 origin_seeds 改为三 seed，独立差异必须落在 baseline_reuse |

slots 的 qualified 是严格 bool，并与三类 word status 一致；本夹具不声称自己形成或验证过真实 2048 行字值。decision 对 cheap 拒绝保留两个 CE 门为 None/not_evaluated；接受使用五门全 true 的合成值，仍调用原 validate_decision。任何实际接受含义仅限该合成分支。

## 3. 动态费用与零启动

fill_work 先执行实际 reserve，再按当前 origin/hit 的 Work.cap 填充合成网络、节点与 MAC 计数；保留固定 proof 和可选 CE 字段，最后调用真实 finish/check。hit 还逐 512 行调用 Work.observe 的非物理 baseline 路径，不能把它计成新的 forward。

缓存和父端的零启动场景仍有 SOURCE_FREEZE 首末两次合成读取；事件列表并不为空，因此 max 字段有定义。实际启动集合来自 trial，origin 数为 0–3，hit 数为 trial 数减 origin 数，不硬写三种子。伪造费用案例同时保留 9216 上游 reverse 的原 Work.report 语义；这些数是合成 registry 检验，并非本资格产生了反向计算。

## 4. 原 owner、runtime 与失败保存

已完整读取并核原 115 项 owner：21266 B / `73009ce5499f295cf524a5d8fa0a47f50f1aaae1ad40fbb0a7782f9ebe366f25`；原 RUNTIME_BINDINGS 为 27507 B / `990268d3a715d13303127cdc29367a21e3afb6831ece3e76ae5635d16defd50e`。158 件清单确含 ast、copy、types、ctypes._layout、fractions、traceback 等需要的文件。此处只核清单与原 owner 源码，没有重新读取 158 个 runtime 二进制。

新入口改用同一最终 SOURCE_FREEZE 的真实 SHA 和 frozen_root；全部源及 runtime 首末完整内容 pin，固定解释器、FE_TONEAREST、-I/-S/-B、新 cache 和模块路径闭包保持。禁止 numpy/torch 与 bytecode，且不打开原模型、训练数据或 NPZ。cache/output mkdir 为资格自己的明确副作用，后续实际请求须给新 owned 路径。

execute 每例前后检查全局 TimeoutError；预期拒绝只接指定 ValueError 和精确文字，不吞截止。外层列表保留失败前已完成 outcomes，失败例追加失败项再传播，外层保存 traceback。前置身份或 import 阶段的失败会直接非零，不会被写成案例通过。

原 100 秒程序 / 120 秒 H、512 MiB、CPU100 合同不变；RESULT 上限 1 MiB、最终输出恰一件，写入后完整回读及 stdout 前后都查截止。实际 H 非零或尾部门失败时，不能单取已写 RESULT.passed 当通过。

## 5. 最终准入待核内容

十项资格必须在真实最终 freeze 上执行；最终 scientific gate 应核实际 H0、完整/持久/双 EOF、RESULT 的准确 10 名顺序及每项 passed，以及 RESULT.source_files 与最终 freeze 全部 pin 相同。旧 115、字值 12 项或实际 24 qualified 都不能代替本十项的新源绑定。待停写 assembly 后继续独立核这些消费者，不把本审阅扩成完整执行闭包通过。

完整读取身份见 READ_IDENTITIES.json；旧 core/state/admission 三份独审保持各自原范围。
