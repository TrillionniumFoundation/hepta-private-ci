# Golden14 定义域阻断与最小修订 v2

## 结论与原件

旧 Golden14 包（索引 `207d40e995ed7680a62fefb912d714a9f8e4e961`）在推理前存在确定的定义域冲突，Root 已停止其派发；没有发生 Golden NumPy/Rust 实际失败。原模型与旧源码/计划完整保留。当前修订不改变任何模型权重、生成矩阵或转移表，也不扩大 Rust loader 的接受域。

实际恢复的 fit11 JSON 为 413193 bytes，SHA256 `18945a192089b98a85570fe0e1337458d73ebc1754684bc3e9b1ea09fd7c245d`。本次只读取得完整 base64 运输件并核对解码 SHA、JSON 形状和表键；没有导入模型、调用 predict 或运行候选。原模型含十二张表：dt∈{0.25,0.5,0.75,1.5}、drive∈{−1,0,1}。旧 fixture 的第三段为 (1.0,0)，不在这十二个键中。

## 原协议到导出 artifact 的来源链

固定训练源码 ref `36e9ddd099e09688593bccf2c32d1dfabc39ac99` 下：

- `joint_protocol.json`（blob `e6bc91af1eb5cafe007c687931f2370bb57fddcb`，L46–98）规定 train durations 为 [0.25,0.5]，OOD durations 为 [0.25,0.75,1.5]。
- `joint_data.py`（blob `0d3fd09c30665ff43765bbd7e4fc7d9609766dc2`，L23–45）按 split 选择该域，并从对应列表抽取六个公开时长。
- `joint_train.py`（blob `8d6b7ff4bed6616d6e1ddb779aa470fc2be1ef60`，L154–158）把这两个列表的并集传给 export。
- `joint_model.py`（blob `a510c0655da759107607e16b79ff9c47aaa6ae8e`，L179–199）只对这些 dt 和三个 drive 导出表。
- `MODEL_FREEZE`（blob `a79808b7954ea1ffc6c93d5706679413c51b167a`）保存上述 published_source_commit 与 protocol SHA。其 source 集不含后来的 `joint_inference_package.py`。

因此，dt=1.0 缺表不是已声明 train/OOD 协议中的漏表。已核后来的 fixture 快照是 ref `23bb527445aa3aec98822a33e98204f6bb5c9687`、blob `ffe807050e13924b0d97f39e776f4c97dd99cc8b` L67–87。这里不声称已穷举 Git 历史或找到了它的首个引入 commit。

## 旧包为什么无法运行

原 NumPy `joint_deploy.py`（blob `2932f1207d7a4a70e5eaddc976f23d088daa0de6`）的未来 bank 计算直接按 (dt,drive) 查表；即使第零个历史状态尚未走到第三段，deadline forecast 也已需要该键。源级追踪表明该首次 predict 会在 (1.0,0) 查表处中断。这里没有执行这个负预测；不把静态推断记为实际 KeyError。

原 Rust `joint_native_policy.rs`（blob `e528f353efa2ddefd6d00d4c29c8126ced946c7a`）L263–278 在 validate 时检查全部六段，返回 `missing public transition context`。原 `Public::validate` 只要求有限 0<dt≤2；其语法域大于固定模型的表域。这个差别在 v2 中明确保留。

## v2 只修 fixture 入口及资格绑定

新 fixture 副本仅把函数改为 `fixture_rows(*, third_duration=1.)`，并将第三段引用该参数；默认仍生成原 dt=1.0 负域。Golden 正例明确传入 0.75。两次调用都通过原 initial/due_request/successor 构造历史，没有对旧历史事后改 public 时长。因此 elapsed、charges、pending/completed 等状态随新时长由原算法重新生成。

正例仍为两条 observation=0/1 的七边界历史，按 0..13 全部运行原 NumpyPolicy.predict；它们是固定工程资格状态，并非额外实际业务 cohort 或未见测试集。原 85→48→4 head、33 维 mass、9 维 bank、6 维 q、belief/logit 都原样求值。

负例先构造默认 fixture，要求其 public 与正例仅第三段不同。新增有限 table-key admission 必须在 predict 前给出 `missing_public_transition_context:2:1.0:0`；保存原 public、指定错误、阶段与 0 negative predict count。Rust 的第一个精确测试再用原 Policy::validate 对该原 public 实际核同原错误字符串；其 Public::validate 必须通过，从而区分公开状态语法和模型表域。

Rust 仍只列原候选的两个精确测试名；正例比较全部 14×50=700 个有限值，原严格 abs<5e−12 门不改。第二个测试保留原六种坏 golden 变异。新 schema/profile、fixture 新旧 SHA 和 negative-domain 字段必须相接。旧三-family 测试原字保留，不计作新 affine 证据。

## 工作量与失败边界

原 14 次正域推理的拓扑不变：84 个 33×33 表向量积、44 个三阈值计算、10 次 confusion 更新和 14 个 head，合计 155720 source matmul MAC，672 个 tanh 标量和 14 个 belief exp。这些是固定源级计量，不是硬件总成本。dt 的数值改变不改变循环次数。

新增一次 fixture 构造：两个 initial、十二个 due/successor、十四条状态；加上正例，构造共 28 条、四个 initial、24 个 due/successor。有限域检查读取 12 个表键、构造 12 个期望键、做 12 次 membership。没有新增模型 forward、矩阵指数、训练、反向或数据包读取。Rust 另加一次完整 validate，会重复有限数组验证；不把这段 CPU 工作称为免费。

继承 outer 的 60/45/55 秒、512 MiB、单线程、runtime/source 首末身份和读写帽。更长源码与 plan 的双读字节在新预算中逐项计算。首错、未完成预测和晚期输出失败仍保留；负例未发生指定拒绝时整个 producer 失败。源代码存在不等于数值门已通过；NumPy/BLAS 与 Rust 串行累加的误差是否小于 5e−12 仍待新的实际运行。

## 如果业务确实要求 dt=1.0

当前 artifact 在该输入上仍不支持执行。原 FullGenerator.transition（`joint_model.py` L42–67）按 `torch.matrix_exp(float(dt)*Q_drive)` 生成表，原 JSON 已保存三个 33×33 generator。因此可以另立一个受限导出步骤，从固定 generator 和固定 dtype/库计算所需新 dt 表；这会得到新的模型文件 SHA，须完整计费、检查有限性/行随机性并重新资格。不能把旧表相乘当作原矩阵指数的 F64 逐字值，也不能在本包偷偷加表后继续使用原 fit11 身份。本修订不进行任何该类计算。
