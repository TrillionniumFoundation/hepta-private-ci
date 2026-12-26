# Q147 interval-value planner source V1

本包的全部新代码未导入、未执行。只有源字节读取、AST语法解析、哈希和文档编写。没有功能测试、native/head、模型、DP、区间搜索、候选或训练调用，也没有新的科学执行请求。

先读 `Hepta_Q147_Interval_Value_Planner_Source_And_Math_20261221_ZH.md`，再读 `REAL_INPUT_MAPPING_AND_NATIVE_NDU_GAPS_ZH.md`。完整源码/参考原件身份见 `MANIFEST.json`；可供根节点统一Git发布的内容见 `PUBLIC_WHITELIST.json`。Library保全回执在 `closeout`，不属于公开源码。

代码分三层：

1. 原字来源和类型：`planner_contracts`、`artifact_adapters`、五个未改原模块。
2. 原生顺序头接口与精确数学：`native_wire_contract`、`exact_interval_bounds`、`exact_objective`。
3. 覆盖和结果：`deterministic_planner`。

唯一支持域为原563a父点的一个Q147坐标、原已证明连续F32 rank段、固定完整world和两套原law。B49、body、Reset或candidate-dependent law不能套用这个入口。现有原生ABI仍承诺完整checkpoint gzip；本包没有引入head-only替代ABI。

实现可消费现成原checkpoint/raw-world/family格式，但完整来源消费者、一般native runner、NDU器官/硬门桥、floor导出、最终点验收与process封套尚未接齐；它们在源码中是明确的Port或必填输入，不存在自动成功路径。研究有理目标没有代替当前注册Q32/Pareto/NDU流程。

不以旧iid17科学未知结果作为输入。原唯一任务已retired_unobserved/fenced，禁止换key重放。旧18/6整体失败和origin2实际原件缺口均不改变。

后续若用R3/R1/Adam保存策略验证纯DAG min/max，必须另建 `finite_saved_policy_catalog` 域和对应包装。三份策略未必属于同一Q坐标段，不能伪造Family56、rank或单调性来使用本V1封套。通用数学核的域拆分是下一份源码修订，不在此包偷换输入前提。

任何未来完整最优结论仅适用于声明域、原生顺序F64策略、固定law、固定研究目标及全部点门。它不证明原NumPy/BLAS全族最优、不证明全Q/B/NDU最优、不声称全部95族覆盖、速度提升或模型能力改善。
