# Point 首次资格入口（尚未执行）

本入口取代历史 build-only workflow 的执行行为；原 SOURCE_LOCK.json、README.md 和旧协议字节均保留，作为准备阶段记录。
活跃输入锁为 INPUTS.json；独立语义协议为 independent/PROTOCOL_V2.json，v1 未被覆盖。
新源码、独立 reference/qualify、workflow、全部实际 Model 项目依赖、原 HIA 和两个原模型均在 18 项输入锁内。
四个 namespace 包的 __init__.py 必须仍不存在；foundation 的实际 __init__.py 明确入锁。
INPUTS 自身字节与真实 Git source HEAD 的 blob 比较，摘要另存前后记录，因此没有把自己的哈希写进自己。

## 一次执行

仅 PR opened（同仓库）自动触发一次；synchronize/reopened 不触发。保留 workflow_dispatch，但本轮没有调用。
SOURCE_SHA 取实际 PR head，不取 merge SHA；run_attempt 必须为 1，不自动或同 run 手动重试。
两仓都是真实 checkout；compiler 必须 dc7c2d68440cc030426054e19665b6f20a85290a / tree4d61e95…。
原 token fallback 与 contents:read 权限保持；numpy 精确 2.3.5，pip 安装报告单独归档。

run.py 验证 HEAD/clean/INPUTS 后，只启动一次 build 子进程。
它保留完整 stdout/stderr、argv/cwd/pid、exit、时间和失败 traceback；每子阶段 180 秒。
只有构建成功、源前后相同，且 actual compiler loaded source 对固定 Git blob 的独立复核通过，才创建 ADMISSION.json。
ADMISSION 位于 build 目录之外、create-only 且只读，绑定该次独立捕获的成功构建；不接纳用户指定的任意旧 build 目录。
此处的外部信任来自经审核的 PR HEAD/INPUTS + 实际固定编译进程，不是待验 build.json 自己宣布新哈希可信。
随后在一个新的 Python 进程运行独立 qualify.py，传入已冻结的 admission 和固定父子模型。
所有阶段后检查源/原 build 包/admission 是否变化；首轮失败和 partial artifacts 保留，不换权重或阈值重试。

## 准确的资格范围

4716 是预声明有限点位案例；9432 是对应适配器 FFI，尚不是已取得的结果。
9 个模型在同一个资格进程内分别冷绑定，成功绑定会共享 sealed library 缓存；不是 9 个独立 OS 冷进程。
13 个 generic raw ABI 案例比较完整 u64；当前面板没有主动触发非零高 32 位 ABI 状态。
90 个几何拒绝和 27 个 Python 类型拒绝在 adapter 层；通用仿射核不是几何验证器。
已有 Program native/Python 结果不复跑或并入本计数；不接新的 Session point_backend，也不运行设备/应用。
AST/静态审阅只证明源码准备状态；构建、冷加载和语义资格以本次真实日志为准。

## 主要原件

INPUTS_BEFORE.json / INPUTS_AFTER_BUILD.json / INPUTS_AFTER.json 保留实际源摘要。
build.PROCESS.json / qualification.PROCESS.json 与对应 .stdout/.stderr 保留真实子进程。
BUILD_BEFORE.json / BUILD_AFTER.json、ADMISSION.json、RUN_RESULT.json、ARTIFACTS.json 保留身份链。
build/ 内有原 HIA/Core/ELF/构建回执及命令；qualification/ 内保留逐案 TRACE.jsonl、RESULT.json 与拒绝用副本。
ARTIFACTS.json 只排除其自身，避免循环摘要。workflow 无论成功失败都上传全部已有证据。
