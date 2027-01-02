# Gaussian migration A+B1+B2+C1+C2 首次 featureless 结构门 R0

这是独立固定 dcf5832b31b24b0d8463a5d5b29901f5515d0f44 的首次候选控制，尚未派发。原 combined19 的通过只属于原 19 源；当前 48 源由 37 个增量与 11 个不变上下文组成，不能继承其测试成绩。

所有候选正文与原 9711b0fbc30380b6f8dc9b376f9d19bfe15ae770 胶囊逐字相同；新的 SOURCE_CAPSULE 仅明确固定生产 base、26 个原父、22 个新增与执行所需字段。候选保留真实 File/witness/replay、A 的完整 private lineage、B1/B2 的专用单目标 Unissued genesis、C1 独立 origin、C2 tag11。HPTAGU01 不隐式转换成 HPTAGF02；没有 selection/clock/native issuer 或可写 target activation。

## 实际门与控制复用

原 13 命令、版本、CPU 2 / memory 12 GiB / tasks 4096、7185/7200/7240 秒、0 retry、完整 source 与 ELF 保管保持。命令包括原 just fmt/fix/fmt-check、完整 locked/offline metadata、含 tests 的 scoped Clippy、同源无默认 feature 的 Neuron lib build、真实 nextest listing 和原 just test。52 项为 27 个新增与 25 个原兼容回归，完整清单在 EXPECTED_TESTS.json。完整库存、忽略和过滤数量只由本次实际 listing 决定。

三个 fmt/fix 阶段可改变的只有 37 个增量；11 个已资格 context 必须逐字保持。每个阶段保存完整 48 源与 diff，之后才允许 build/test。语义改变即使通过仍需 root 另审才能晋升；失败保留原码、输出与已有证据，不循环修补重跑。

完整固定树元数据容量已单独核对，58,632 文件共 1,525,117,952 B，最大 22,313,323 B。64 MiB/3 GiB 原限额不变。唯一 120000 链接按 readlink 的七字节 COPYING 计算身份，160000 在固定树不存在，运行时仍拒绝未绑定子模块。实际 checkout 字节仍由原 source_guard 检查，元数据报告不能替代它。

## 派发与保管

本包仅供 root 审阅。发布时使用独立控制 commit，push 标记必须为 [GAUSSIAN-MIGRATION48-R0-ONCE]，attempt1；显式 manual 输入也必须等于完整控制 SHA。控制 checkout 与固定生产 source checkout 分离。没有当前 ref、运行或 job 身份，不能由本文推断执行过。

完整 test ELF 在测试前归档并全字节 SHA/CRC 读回；执行后 ELF、全部 source、工具与归档再核。只有原 outer0、RESULT、无 FAILURE/CUSTODY_FAILURE、真实 cgroup 闭合和完整上传共同满足，才可称本次结构门通过。缺少任一项保留失败或 UNKNOWN。

结构夹具允许创建并冷开明确 Unissued 的持久对象；它们不授真实数值迁移、owner 采用、跨重启时钟或新的任务收益资格。本文中的 native、worker、model 调用保持 0。
