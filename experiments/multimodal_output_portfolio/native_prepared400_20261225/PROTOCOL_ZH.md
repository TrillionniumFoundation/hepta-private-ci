# Prepared400：同一真实 carry 的准备与消费

本片闭合一个原生推理接缝：现有模型编码观察输入、初始化一次，外部选择器读取该次准备的 root15，再将完整 A/B 路线交还给**同一个**携带 400 状态的 owner。完整源码发布前不编译、不运行新增资格。旧 350 项测试、72 个 probe、1024 个 validation replay 保持原件，不重新运行。

## 1. 真实 owner 与信息边界

旧 `infer_static(input, route, uniform)` 自行初始化。先调用另一前向获得 root features，再调用它，会产生第二次初始化。本片不通过再次调用该接口实现新 owner；它保存现有 crate-private `BoundaryCursor`，验证整条请求后消费这个 cursor。

`HcsnQviAllBoundaryControlModelV2::prepare_observed(&input)` 借用确切、不可变的模型，返回 `HcsnQviPrepared400V1<'model>`。owner 不实现 Clone、Copy 或 Debug，没有 public 字段、可变状态访问、外部 State 注入或恢复入口。准备先检查 source digest、全部观察像素和隐藏区域固定零，然后沿原 encoder → ResetDeposit 初始化。cursor 自有保存输入，调用方随后修改原输入不改变执行。

决策前仅公开 `root_features()` 和 `binding()`。初稿曾公开只读初态；独审指出调用方因此可以用额外状态选路，发布前已删去该方法及 Debug。完整初态仅在请求验证通过后复制，并随消费后的结果返回供资格核对；它不是第二次初始化。此接口不是任意进程内调用方的沙箱，外部选择器仍须遵守其信息合同。

沿用真实 QVI 全律：8 boundary、8×40 active、8×8 refractory age、8 escape，共 400 存储坐标，受 8 条每 cell 质量和为一约束，内点自由度 392。没有替换成通用 tanh 隐层。

root15 精确排列为 8 个 `2*(boundary-LOW)/SPAN-1`、5 encoded 输入、常量 `0,37/38`。后两项保留旧训练词义，**不是 cap39 账本的实时余额**，没有改成 38/39。A/B 仍为 `encoded+.25*tanh(driver_raw[action])`，每段 16 tick，最多两段。

## 2. 身份与消费

binding 包含 control digest、模型完整四摘要 binding、source digest、observed-input digest。模型四摘要绑定 checkpoint、previous checkpoint、run identity、output model。输入摘要沿用域分隔符和 64 个 F64LE 原字；合法 +0.0/-0.0 的内容身份仍不同。摘要是内容/来源声明关联，不证明训练来源真实性。

`finish(self,&request)` 消费 owner，先检查全部 binding、整条 route、声明 test 数、token uniform，之后才允许新增 tick/head。route 为零至两个字节，1=A、2=B；空串代表 Emit，内部 0、未知 action、第三段都拒绝。uniform 有限且在 `[0,1)`。拒绝也消费 owner。坏 observation 在初始化前拒绝；坏 finish 请求发生在已花一次准备成本之后，不能称零成本，但不会新增 tick/head。

## 3. 独立 cap39 合同

新 profile 是 `hepta.hcsn.qvi.prepared400.v1.same-carry.root15.AB16.caller-declared-tests.cap39`，price=.0005。成功路线费用为

\[
W=3+16|route|+d_{declared}\le39,\qquad |route|\le2,\quad0\le d_{declared}\le4.
\]

准备收费 1，每段 16，终端两个输出收费 2，但只执行一次融合 42 维 paired projection。没有调用旧 actor/linear critic。检查完整请求即可预留全部 tick 和两个输出。旧 cap38 actor 的 `4+17*generation` 与旧 static 的 `3+16*generation` 都不变；旧 HCSNC002 header 继续按 cap38 解码。新 API 复用其参数/身份，没有重解释旧 controller 价格。

字段始终叫 `caller_declared_root_tests`。本片没有执行外部树，因此不能声称实际 predicate 访问量已验证。新增测试中的 thread-local spy 在真实 initial encode、step、head、actor 调用处计数；spy 只在 `cfg(test)` 存在。成功结果计数还由控制流给出。

放弃或失败不退回已发生计算。成功账本不是失败前缀的完整硬件账单；底层中途数值失败须由外层保留，不得当免费路线重试。本片不建立生产 Session、权限采用或预算持久化，保持 DENY_ALL。

## 4. 固定的新资格

六个新 Rust 测试：35 个 route×test-count 合法组合；7 个 binding 分量拒绝；5 非法路线、2 非法费用、4 非法 uniform；5 坏 observation 的初始化前拒绝；F64 字身份/调用方修改输入；旧 cap38 与新 cap39 物理相等而费用独立。spy 要求新 owner 为 1 init、0/16/32 step、1 head、0 actor。测试中为新接口调用旧参考函数，不等于复跑旧测试套件。

只用新增测试 filter `test(prepared400_)`，再构建新 example `hcsn_qvi_prepared400_probe`。新矩阵为已资格的 cold/warm joint seed17 step240 两模型 × 四个旧合成观察 × 七完整路线=56。二进制模型和观察 F64 原字直接复制；不读任何 digits 分割、不重新导出 checkpoint、不训练/选择。声明费用固定 `(observation_index+route_index)%5`，uniform 固定原 .37，覆盖 cap39 用满的正深度路线。

INPUT_PINS 固定六个模型 artifact、旧公开 ZIP 整档、四原观察、26 个旧科学 source 和三个旧 helper。准备只读该 ZIP 的八个指定 cold/warm request 成员，验证两面原字相同。整档 hash 不代表重新逐成员重验旧结果；此次也不重新打开 Adam 历史，模型历史资格沿用原收据。

NumPy 复用逐字未改的 `all_boundary_inference.infer_static`，每例一次前向。原 trace wrapper 捕获同一次初态、encoded、events 和 calls，不为 root15 再初始化。比较初/终完整 400、root15、encoded5、readout8、logits42、概率10、连续像素64、uint8 像素64、sampled token、events8、质量误差、身份和整数费用。固定原 helper scaled tolerance `1e-10`；uint8/token/整数/身份精确一致。记录 uniform 到双方 CDF 的距离，不声称任意边界逐位等价。

每例保留 request、native stdout/stderr/执行记录、参考 NPZ、PNG、UTF-8 token、逐字段误差。Rust 返回 uint8；Python 将其编码为 L/8×8 PNG 并解码核对，不能把这项编码成本算作 Rust head。外层无条件保留所有失败前缀，不改容差、不补跑更好矩阵。

顺序：root 完整发布 → stdlib prepare → 已知基线+新 overlay 的 scoped native test/build → 新 56 native → 新 56 NumPy → scoped fix/fmt，tested/final 身份分别保留，fix/fmt 后不复测。参考环境固定 Python3.12.16/NumPy2.3.5/Pillow13.0.0，OMP/OPENBLAS/MKL/NUMEXPR 线程变量均 1。旧基线是原完整工作树快照+精确 overlay，不能写成已验证的新 clone。无依赖、锁、Bazel compile-data 变化。

## 5. 后续 HIA 接缝，不在本片激活

已资格 `finite_le` ELF SHA `72114c9f346f3ed6b45dac0aec1a0133bc7bfcf2db35f8d6e35787be6e03ce68` 接受两个 F64 位字，返回有限 `<=` 的 0/1，非有限返回拒绝 2。后续可先验证冻结树无环/深度/feature/threshold/leaf，再由 owner 内部逐节点调用一次，记录参数位字/返回值/访问计数，finish 只接受该次遍历内部 token。任意 callback 的内部工作不能靠一次调用证明“一单位 predicate”，不宜直接开放。

本片没有加载或执行 HIA ELF。现有 `route_quote` SHA `9aabeeca8bb4e1efb6af1476ea54d8034329b9992abdac9f84704d0fa4689d2b` 只认 0 或 1 次固定费用 4 的 critic，仅与 declared_tests=0/4 的价格对应。不能把 1–3 费用静默套用；覆盖全部费用需新合同/核或受限组合及独立资格。原 HIA scalar 证明不覆盖模型、400 状态或完整树。

本片只提供同 carry 连接，不把此前负收益树变成有效策略，不证明人口泛化、自然四模态质量或全局 NDU 最优。
