# 完整 H2 源与实际执行边界

`SOURCE_ONLY.zip` 是完整可安装源：258 个成员，包含 187 个逐字继承依赖及当前 23 个执行模块。安装器逐件核 SHA、CRC、EOF，再只做 AST/compile。`reviewable_source/` 是便于差分审阅的当前执行模块镜像；执行使用完整 ZIP 安装后的 `source_package`。

固定源 manifest 为 `63655600cbde49eb77501c241a1fb0d355ff549d0c9678634b17171001ee23dc`，ZIP SHA 为 `bbca8d464f5c3da51a1b8670ae917ac3dab68da32277259fd736e0a29afa415c`。这次发布仍是执行前冻结。实际正常请求、进程原流及最终资格另行保存，不能从 source-only 同行通过推断数值资格通过。

V3R1 只修复原有进程组回收与 EOF 判定，原数学 profile、5 前向/1反向、两固定差分方向和资源上限不变。旧 V3 完整包继续保存为 HOLD，未覆盖。根的本地进程 I/O 回归复现旧 wall 失效并验证修复；原 harness 的错误断言及保存输出纠正一起保留，未重复三个 fixture。

当前完整资格绑定原 ROG 输入和环境；Colab 当前已恢复可用，另有符合 public CPU600 资源合同的独立、预先固定机制实验。此完整 H2 包没有被改标为 CPU600 或 96MiB artifact。
