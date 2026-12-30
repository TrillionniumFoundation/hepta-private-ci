# Bellman 正常测试已完成

ROG 原 job 1a2c4713df4-49c7-1b95b：H0/succeeded、durable 完整双流与第二次 EOF。
120 个不同测试通过，0 skipped。新增 strict 输入重排完整产物回归实际通过。
--success-output final 使 PASS 状态行在汇总后再次出现，总240行仍仅120个测试；最初Root计数器的拒绝保留，没有重跑。
原 stdout 6325B、stderr66394B 全部保存，包含编译警告、所有状态和完整成功输出。
实际编译 test profile12.95s，nextest汇总0.229s；这些不是本轮端到端物理成本估算。
测试源为 PR8844/2ac049 的整个 codex-rs tree；独立构建target，不复用旧target。
随后唯一正常阶段：just fix -p codex-hepta-bellman-operator，固定同环境/H上限；完整终态成功后再fmt。
按仓库合同，fix/fmt后不重测；最终源另做全字节capture并如实报告任何变化。
