# Q32 资格流程（待源码冻结与 GO）

本目录尚未数值执行、Core 准入或原生发出。父任务要求先完成源码／协议，再由 root Git 冻结并给出 GO。上级 F64 能力审计结论不被本项近似研究覆盖。

## 冻结和参考准备

root 将本目录五项内容冻结到 Git：`merge_q32.hia`、`prepare_workload.py`、`PROTOCOL.json`、`PROOF_ZH.md`、本文件。再写 `FROZEN.json`，其 `schema` 为 `pft.q32.freeze.v1`，`git_commit` 是完整40位实际源码提交，`files` 是这五个相对文件名到实际 SHA-256 的映射。准备程序逐项核验，不能填写示意摘要。

获 GO 后只执行一次：

```bash
python prepare_workload.py --freeze FROZEN.json --out q32_reference_v1
```

默认输入为父实验已收集的 `colab_v1/owner_run_v1`。完整 DATA、两个 shard、原 `persistent_0` 轨迹、原协议和 owner 源码必须匹配固定摘要。程序不重新生成数据或重训基线。它保存任意精度整数参考轨迹、全部梯度观察、精确有理数24轮误差包络、目标值和残差。其状态始终是 `native_status=not_emitted_not_executed`。

输入、守卫或预注册阈值不符时保存失败回执和部分 TRACE，不调整阈值后抹去失败。输出目录必须此前不存在。

## 真实 HIA 执行

使用已安装 `hia_artifact/context/candidate/verify/emit/evaluate/read` 工具，并沿用每一步实际返回的引用和收据。保留源、对应 WORKLOAD、OBJECTIVE、COST_POLICY 原始文本；构造绑定实际 target/compiler 的不可变 context；导入 `.hia` 取得 Core 准入；以 canonical lowering 发出 shared artifact；按工具实际 subject/claim 合同核验对应 Core、object、最终产物；最后评价不可变的整组工作负载。基线与候选采用相同实际 Core/产物，允许 unchanged；不能把空默认槽当成已验证基线。

每组只有一次整个工作负载的评价请求，**不逐系数发 HTTP 请求**。若能通过实际发出收据取得一个可在单进程调用的原生 artifact 和明确 ABI，可以复用该进程批量调用；未经观察的 ctypes 符号名／参数包装不得猜测。现有服务会按完整 workload 执行和记录 native 结果。

已安装 workload schema artifact 是 `a-887aa5b3975d45e58d602c8e6018693e`，URI `hia://artifacts/675145b2ee364650a5d28a3684318f24`，SHA-256 `5d1954330e2e7a4ed6916155a54889afded19d85d8bfb2cbd6ff2fe8396e7de4`，每个 context 最多512项。程序固定生成512、512、512、512、277五组，无预热、重复1次。前21个位置为边界／拒绝检查，之后按 round 再按 row-major 系数排列，覆盖24×96个轨迹位置。重复输入 tuple 数另行统计，不把2325个位置都冒称唯一输入。

原始工作负载应直接作为 UTF-8 文本保留。i64 极端值超过 JavaScript Number 精确整数范围，不能在 JavaScript 中解析后重新序列化这些整数。错误哨兵 `−2^63` 是已声明的拒绝结果；不要把拒绝改成隐式零值或截断输入。

该源码使用受支持的 i64/u64 加减乘除、比较、分支和 checked cast，且无浮点或 foreign call。若实际准入／目标／调用约束拒绝它，保留原始诊断，不换成 C／Rust／LLVM 程序后报告 HIA 成功。已安装的独立 native refinement checker 另有 unsigned acyclic Safe Core 范围；本函数含 i64 和除法，不能预先声称其全输入机器码精化受支持。unsupported proof 与程序失败分开记录。

## 判断和留存

全部 native 返回必须与准备阶段已经固定的独立 bigint oracle 相同。各组无缺项、无重放替代、无隐式 warmup。若服务分别调用 baseline、candidate 和 VM，按实际回执分别计数，不混报调用次数。保留实际 Core、object、shared ELF、准入／编码／评价回执、stderr／终止信息和成本记录。未知 job 只观察原身份，不换 request key 重启。

参考轨迹对原保存 F64 轨迹的预注册上限为1e-7，最终 F64 全目标梯度范数上限1e-6，每步同输入精确有理数偏差≤5/Q，24轮包络逐轮成立。参考门槛与全部 native oracle 门槛完成后，才可报告本有限算术研究通过。

离线逐项原生重放通过，只证明这些固定输入的计算与 oracle 一致。它不等于已把原生算子接入持久 owner 闭环；原生闭环是独立集成范围。不得借本轮直接声称完整去中心化训练、真实模型收益、F64 支持或速度提升。

## 实际成本

每组最多一个算法候选。建议单组 native wall budget 120000 ms、总 wall budget 600000 ms、memory 268435456 bytes；这些上限不是资源预留。所有 context、build、verify、evaluate 和 readback 实际成本都保留。参考程序记录首次 Python 时间戳到报告前的 wall/CPU，以及 bigint scalar 计算 CPU；启动器另记整个进程 wall/CPU。五组重复的服务调用和构建都计入。

同一产物的 baseline/candidate 是资格对照。整数 scalar 调用、Python 向量化更新和端到端 owner 训练的成本范围不同；没有匹配比较之前 `net_optimization_benefit_proved=false`。外部规划／模型成本未知时保持 null。
