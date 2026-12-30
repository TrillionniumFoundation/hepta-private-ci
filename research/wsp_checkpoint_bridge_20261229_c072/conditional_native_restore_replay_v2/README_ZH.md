# v2：已知历史质量决策触发原生工件恢复

**唯一 v2 执行成功完成条件链：native patch → HIA 实际拒绝状态 0 → 条件调用 native restore → 全部 9,988 字节回到原 child。** 本阶段重放已知三行历史 CPU 输出，新增模型前向、数据、拟合、训练和 HIA 编译均为 0。

原 job `1a2c5739c87-49c7-1d8f7` 为 succeeded、exit 0、output durable，未重试。协议 SHA `d537890d8bd066f48e57dfd0d4e7774e989018ed8e3dff8519d160936b9a9359`；原 RESULT 18,024 字节，SHA `7ccf5b7488124bc456b0f59187178ba99c24cafc5ea6cbcee8fd75fb1fd743e1`。

| 检查 | 实际结果 |
| --- | --- |
| native patch | 1 次，成功，reused=false |
| HIA ABI | 15 次：begin 2、row_first 6、add 6、decide 1、finish 0 |
| 三行分类 | child 0/3，候选 0/3 |
| 原 decision word | `0000000703000000`，低 8 位 status=0 |
| 条件 native restore | 1 次，成功，reused=false |
| stdio | 正常 EOF，exit 0，无 TERM/KILL |
| 同 config owner | 启动前、结束后均无其他 owner |
| 身份末查 | 22 项源码/输入/binary/config before/after 相同 |
| 资源 | peak 51,920,896 / 536,870,912 字节，0 OOM |
| 此回放耗时 | 约 0.69575 秒，不含新模型推理 |

## 真实工件与条件分支

patch 的实际 ID 为 `wa1_a67e359966b102ae1107c9b898dd60a266103b2575b636a62f0631d6ab7ab4de`，完整 SHA 为 `39f85685dbdbcc33a4468b330828cdf8a3be81d2176863bc9c752111f4698a68`，与原冻结无保护 direct 候选一致。768 个 A3 元素编辑实际改变 3,022 个文件字节，A3 之外逐字节不变。

43 个原事件中，事件 6 核验候选，事件 37 保存 HIA 决策，38 按实际 status 0 选择恢复，39 把**本次真实 patch ID**送入 restore，41 核验恢复字节，42 记录正常 EOF，43 记录终态。没有用预期值代替 HIA 分支，没有 finally 无条件恢复。

restore 实际 ID 为 `wa1_2cc2cfc776f98b0ca1f186b8a5f9b261953b4a27f1615b5a5e70929fe7aeec48`，完整 SHA 回到 `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`。运行后另以 H file_info 读取两份 native receipt 的实际路径，独立核对 9,988 字节、0600、完整 SHA 与 inode/version；没有以原 Python 候选冒充 native 产物。

原 EVENTS 为 9,976 字节/SHA `e34c9ab2b1fa1e819d8edd2eb2fce84f484730b22dbceab9a6eb40a76d0d3529`。原私有 patch/restore RPC 分别为 1,084/1,086 字节，其 SHA 和原字段投影保存在 `NATIVE_RPCS.public.json`；真实路径和原请求留在私有目录。

## v1 与限额修正

v1 的唯一执行失败、原源码、协议、结果和事件单独封存。其自加 FSIZE hard 16 MiB 与旧 parser 的 64 MiB 请求存在确定冲突；原通用错误未记录资源种类，不追溯猜测首个失败 syscall。

v2 在自身进程中实测五项修改前/后限额，并逐项检查兼容。AS、CPU、NOFILE 不变；CORE 为 0/0；FSIZE 为 **soft 16 MiB / hard 64 MiB**。旧 parser 仍设 AS 768 MiB、CPU 25 秒、NOFILE 64、CORE 0、FSIZE 64 MiB；原 binary/config/policy 不变。外层 cgroup 512 MiB、CPU 100%、nice 10、单核 affinity 和 180 秒时限不变。

另一个 getrlimit 作业只读取当前新进程，没有 setrlimit、parser 或 native 调用。v1 失败、只读快照与 v2 成功分别计数，不能合并为一项从未失败的执行。

## 独立复核与结论范围

根及 Runtime 同伴分别审阅冻结源。实际结果另经只读独立核对：15 条 ABI 的原参数/返回均匹配固定 fixture 的 IEEE F32 次序和状态位布局；43 个事件、真实 patch ID 的分支、两份原 RPC、22 项身份及原 durable 终态均相符。复核未加载 ELF、执行 harness 或运行模型，详见两份 `INDEPENDENT_*_READBACK.json` 与独立审查文档。

本链是 **Python 外层条件控制 + HIA 数值决策 + Rust native 工件操作**，重放原 `ec608408…78bf` 完整 CPU 实验中的已知结果。0/3→0/3 使严格分类收益门拒绝该候选，不能宣称模型能力、未见泛化或 NDU 收益提升。

Rust receipt 的 behavior_evaluated=false、production_eligible=false、source_modified=false 保持原样。没有新 MCP 质量路由、可信外部执行证明、active pointer、生产激活或生产 crash recovery 资格。原始权重、768 条请求、私有路径与原始生命周期不进入 Git。当前成功只关闭这个受控历史条件接线问题。
