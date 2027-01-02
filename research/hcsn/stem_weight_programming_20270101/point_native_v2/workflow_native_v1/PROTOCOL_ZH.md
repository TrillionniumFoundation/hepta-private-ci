# 固定 stage 的原生 backend 注入候选 v1

## 状态与来源

本文与候选源码在任何新增模型、资格或应用执行之前冻结；尚无本候选执行结果。
该改动只给既有有限 Workflow 传入已构造的原生 backend，不改变权重。
Workflow 原件来自 `07af7eef26bef46e7bf321cecfbae10bcd589f88`，
SHA-256 为 `695f356eb247febfd68fa919d5778b3330e3e2289bd01741d8d55a680c659fc4`。
候选交付基线为 `0583697510166c60384088d26f08fd06e7ba1144`；
该资格分支没有 Workflow 文件，因此本文件保留已发布 owner 原件并加入下述窄差分。
依赖原 Session 的 `program_backend` 与 `point_backend` 参数，不修改 Session。
此交付不触发 CI，不重新执行旧 22 项、point 4716 项或任何应用。

## 接口与只读身份核验

新增冻结数据类 `StageBackends(program_backend=None, point_backend=None)`。
新增构造关键字 `Workflow(..., stage_backends=None)`。
非空绑定表必须为 tuple，与固定 stages 等长，每项必须为精确 StageBackends 类型。
每个非空 program 必须为精确 NativeIntegerCell 类型，且其 weights 等于对应 Model.program。
每个非空 point 必须为精确 NativePointHead 类型，且 binding.model_id 等于完整 Model.identity。
恢复父子即使 point 的 40 个字节相同，也必须分别绑定各自完整 Model。
`_checked_backends` 只读取这些身份，不构造 Session、不调用 forward/point/entry。
所有 stage 的绑定先核验；任一身份不符在第一次 Session.start 前拒绝。
该函数不加载文件、不编译、不批准 artifact；外部仍必须依冻结准入记录加载原生对象。
绑定表冻结对象引用，不声称冻结 backend 的所有 Python 私有字段。

## 默认行为及打开时机

默认 None 不导入原生模块，不给 Session 新增 backend 参数；仍走原数值路径。
显式 StageBackends(None, None) 的语义也是原数值路径。
`_open` 仅把当前 index 的两个绑定传入原 Session。
构造器不会提前打开未来 Session；必要预算下界失败时一个 Session 也不打开。
后续只在原 verified handoff 分支中打开下一 stage，不改变这一条件。
固定 stage 的 model、goal、attempt_cap 与 Workflow 的所有时钟、预算边界不变。

## 保持的 owner 规则

未修改 observe/revalidate/feedback/poll/_expiry/_admit 或任何 frontier 发布逻辑。
固定 Workflow 内的 total_attempts 仍只统计实际发布的 proposal，不等同物理动作或算力。
pending 不允许第二次提案；unknown feedback 仍保留原 pending 并进入 unresolved。
deadline、pending timeout 与停止后旧 handle 的规则均保持原样。
Session 候选仍为浅复制，保留会话身份和相同 backend 引用，不重新装载或归零计数。
状态回滚不撤销已经执行的 FFI；部分原生失败仍可能增加实际调用成本。
原生异常照原 Session/owner 路径传播，不自动 fallback，不修改权重或重试加载。

## 可判定的调用边界

在已准入 kernel 正常返回时，打开当前 Session 为 1 次 Program start、0 次 point。
一次可发布 proposal 为 1 次 Program 加 2 次 point；非动作观察无 point。
revalidate/snapshot/poll 与 owner 在调用 Session 前的拒绝均为 0 次 FFI。
一次有效 feedback 为 1 次 Program；verified 打开下一 stage 另有 1 次 start。
unknown 候选即使最终不发布其 clear-pending 状态，已发生的 Program 调用仍计数。
第二轴失败不得发布新 proposal 或扣 attempt，但第一轴与 Program 调用不能从计数抹去。
本候选自身不调用 kernel 作绑定预热，不把身份核验计作数值资格。

## 资格范围与后续冻结要求

当前只进行文本、AST 与身份核对；模型、native、应用与旧资格均未执行。
既有 22 项是原数值 owner 资格，部分负例使用其它 Program，不由现有两套原生包覆盖。
后续新增资格须另冻协议，只使用真实可用的固定父/子 Model 和已准入 image。
应比较有限多 stage 轨迹、全 owner 状态投影、原始反馈绑定及实际 Program/point 调用数。
必要案例包括 verified handoff、confirmed no_effect 后恢复、unknown pending、预算剪枝、
错误 stage 绑定在 start 前拒绝，以及部分 point 异常不发布 frontier。
具体输入、运行器、期望值和资格身份由独立审查者冻结后才允许一次正式执行。
这里不宣称 native Workflow 已通过，也不把规则保持推广为任意环境任务成功。

## 来源

- [Workflow 原件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/07af7eef26bef46e7bf321cecfbae10bcd589f88/tools/hcsn/program_cell_20261231/object_tasks/workflow_owner.py)
- [原 Session](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0583697510166c60384088d26f08fd06e7ba1144/tools/hcsn/program_cell_20261231/object_tasks/session.py)
- [原 NativePointHead](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0583697510166c60384088d26f08fd06e7ba1144/tools/hcsn/program_cell_20261231/object_tasks/hia_point.py)
