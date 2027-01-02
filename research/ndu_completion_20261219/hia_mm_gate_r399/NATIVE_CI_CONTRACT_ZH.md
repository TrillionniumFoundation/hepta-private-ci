# 历史 V4 原始合同

本文件保留首次 CI 的原始合同。首次实际见 CI_FIRST_FAILURE_REVIEW_ZH.md；后继严格比较等价改写及新固定 Core 身份见 HIA_LT_REFINEMENT_ZH.md。以下 Core 散列和 SOURCE_ONLY 状态属于首次发布时点，不回填后继结果。

# 固定 NDU HIA 门的原生 CI 验证

## 执行对象

本任务在 Linux x86-64 上，将冻结的五 u64 / bool HIA Core 经原 producer 生成对象与共享库，经原 Safe Core validator 检查五项证明义务，再用原 native runner 执行 12 个冻结案例：8 个返回预期布尔值，4 个溢出触发 SIGABRT。没有模型训练或策略激活。

Core SHA256：8d2ac633211124ca17dacc10998923307cc201dbd653c1c1f8dc380bae874850。
WORKLOAD SHA256：77f48d05dfe5877f6d4a6bedfcc711ef5191ef851104605b199b120781d475ce。
原件包含 u64 最大值，禁止经 JavaScript Number 重序列化。

HIA 固定为 Hepta 5685e385c87f603c2c4459b4642c40b9243ffe36，加载 hepta Python 源、pyproject.toml 与四份 ABI 文档。私有源码固定于实际 workflow head。记录源散列、解释器身份和源前后状态。Python 为 3.12 系列，实际补丁版本及可执行文件散列在结果中记录；z3-solver 固定 4.15.4.0。外部系统库未被宣称逐字冻结。

## 一次有界尝试

仅响应指定研究分支的四个精确路径 push：workflow、native_ci.py、Core、WORKLOAD。contents 权限 read，两次 checkout 均不留凭据；actions 固定提交。没有周期调度。

job 上限 10 分钟，验证 step 上限 4 分钟。owner 主期限 180 秒、地址空间 1 GiB、CPU 软/硬上限 120/150 秒、单文件 64 MiB、禁止 core dump；构建 30 秒；每案例 2 秒、512 MiB，0 warmup、1 repetition。验证器 timeout_ms=45000 保留原 API 含义，并受 owner 外层期限约束。

末尾留存使用 20 秒软报警，捕获后 RESULT 写入可位于其后；它不是独立硬实时总上限，外界仍是 CI step。硬终止或存储失败可能只留下前缀，不补成完成。

run_attempt 必须为 1（本地显式运行可为 None）。已有 CI 尝试观察原结果。四个 x230 原请求的 UNKNOWN 不由本次重试、重置或关闭；新的 CI 环境不表示原安装已恢复。

## 留存与判断

先保存意图，再进入各阶段。构建、证明及各原生 API 返回都先保存后断言；首错、可得的部分证明、构建命令、源码前后状态与真实计数随结果保留。always artifact 留存 30 天，取回后将结果长期存入研究仓库。

成功要求原字节 Core 准入、构建返回、独立验证 complete/ok 均真、原五项义务 SAT 加四项 UNSAT、12 个确认终态均符合预期，以及编译器源前后不变。入口计数与确认子进程启动计数分开。build_returned/proof_returned 在保存成功后置真；为假不能反推 API 没返回。

普通 native runner 返回结构化观察及双流 SHA，不返回完整子进程原始 stdout/stderr。本结果不把完整 API 返回宣传成完整原始双流。

发布时为 SOURCE_ONLY。静态解析 e56940 exit 0 仅覆盖 AST/YAML；尚无原生或 workflow 实际。389 项独立保存数据检查也没有导入或执行候选。实际 CI 必须另留完整结果。

## 结论范围

通过后支持该固定 Core、固定 producer、独立有限模型验证器及 Linux x86-64 payload 的实现接合；不自动证明 selfhost、全语言或完整硬件精化。真实联合终值/费用、泛化、在线 CAS 与全模型训练效果仍需对应证据。有限 u64 精度不能直接支持无限缩步的渐近结论。
