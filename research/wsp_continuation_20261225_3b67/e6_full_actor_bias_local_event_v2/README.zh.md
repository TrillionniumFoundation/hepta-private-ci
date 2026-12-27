# 完整 E6 Actor 与固定三偏置事件候选：准备包

当前只有源码、协议、手算菜单和来源包。候选与执行审批未绑定；没有运行 tiny、NumPy、Actor、阈值、PMF 或 holdout。目录不是新的训练结果。

## 主文件

- `RUN.py`：1386 parent + 1386 candidate 完整原 Actor 的有限支持核对入口。
- `actor_loader.py`：从原字源加载完整 `represent/predict` 与原六动作规则。
- `selection_contract.py`：固定 R=1、原 belief、实际候选字与上游选择绑定；精确 RN 和最低索引 tie。
- `actor_check.py`：真实完整调用、四字/六动作/表示输出核对。
- `data_bind.py`：524 个固定输入的完整来源和 1386 行轴绑定，不传播 law/PMF。
- `bound_io.py`：同字节加载、原 file version 与 after 门。
- `QUALIFY_TINY.py`、`test_contract.py`、`TINY_EXPECTED.json`：尚未运行的 8 方法/35 API 菜单；其中 4 个参考 RN add，0 实际 Actor/NumPy/数据。
- `PROOF_AND_SCOPE.zh.md`：为何全部机器门通过后可解释已存 event PMF，及其有限范围。
- `FRESH_HOLDOUT_DESIGN.zh.md`：新的两 law 配对评价方案；seed、统计最终源与执行预算仍未绑定，旧 TEST 封存。

原来源、环境模块和 metadata 保存在 reference 与三个 private 合同文件。`reference/capture_head.py` 只复用 layout/finite-word/network 身份 helper，本入口不调用其旧 capture_one。`reference/FRONTIER_SELECT_ACTUAL.py` 只作实际候选生产者身份核对，不运行其选择函数。

## 串行资格与 stage 顺序

1. 完成本地 AST-only、源 pin 与准备包核验。它只检查语法/身份，不算 tiny 或目标 Python 资格。
2. create-only stage 到 `COMMANDS_PREPARED.json` 的独立 ROG 路径。核全部源与 bundle 身份；以固定 Python 3.11.15 做一次仅 AST 的 metadata gate，不能导入模型或测试模块。
3. 根审精确 source/freeze/protocol 后另写 tiny 单次审批，运行原 tiny key。保留完整 stdout/stderr、源码 before/after、实际 cgroup 和原 trusted terminal。失败不重跑或换版本冒称同次成功。
4. 等待真实 event 与固定 R=1 frontier 完成。只读汇集原 32B proposal（或已独立核验的 owned 实际返回字）、完整 curve/result/threshold、旧 U4/parent 与原 world/action。按模板生成独立封闭 524 文件输入目录及 `INPUT_BINDING.json`。输入候选 pin 不能靠操作员自行填写一个未经来源核验的值。
5. 另行冻结最终 `REQUEST.json`，填入实际 input binding/candidate 身份，prepared_unbound 必须为 false。保留旧空模板。根审原 upstream trusted receipts、最终来源与 tiny 终态后，写绑定精确请求 SHA 的单次 actual 审批。仅此时可以按原 actual key 派发一次 `RUN.py`。
6. 原 job 未知只读对账，不补发新 key。仅在原终态可信且 source/input/环境/全部输出 manifest 通过时接受成功。内 alarm 不覆盖最终 after/hash/fsync，outer 原命令/进程终态必须一起封存。
7. 完整 Actor 成功只连接固定 TRAIN 候选与已存事件 PMF。新 holdout 的源/统计/资源/seed 必须另审；不把它或已有159 Direct/Adam TEST 改称本次候选的泛化证据。

## 精确资源与调用边界

actual：单 CPU、nice≥19、CPU60/65秒、1GiB AS 与 cgroup memory cap、75秒内 alarm、90秒 outer 加5秒 grace。调用预算2772完整 predict，5547 RN reference，5546次 fenv 观察（11092个只读 libm metadata FFI）。源推导的 W1/tanh/W2/add/sigmoid各2772不是另加探针；额外 NumPy/BLAS 内部操作不声称全数追踪。

tiny：单 CPU、nice≥19、CPU10/15秒、256MiB AS/cgroup、20秒内 alarm、30秒 outer 加3秒 grace。不得把 MemoryOwner、synthetic 成功或 AST 当完整模型资格。

输入总量64MiB、单文件16MiB；actual 输出总量64MiB、单文件8MiB。任何超限是保留首个失败，没有自动扩预算。只检查已装原环境，没有安装、提升系统权限、改变浮点控制、换 BLAS 或部署。

## 结果解释

所有状态门为原始4字与6动作的实际严格比较，signed zero 也逐字。`decision=null` 和 `adoption_authorized=false` 永久保留。失败用 `NOT_COMPLETED`，不冒称模型 REJECT。文件完整性、运行完整性、数值等价、TRAIN质量、fresh holdout 与部署权限分别记录。
