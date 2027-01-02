# ACT R2 发布前完整复核

用户工作日期：2026-12-31（America/New_York）。执行平台的原始时间字段按原值保留。

主审已完整阅读 R2 工作流、协议、资源计划、R1→R2 控制差异及完整 stdlib 修复。随后使用独立只读脚本复算 40 件发布负载的全部字节长度、SHA256 和 Git blob 身份，并逐项核对 33 件 capsule、32 件 manifest 负载与 5 件审阅支持文件。该脚本实际终态 exit 0，没有导入候选、调用官方编译器或执行 native。

## 已确认的变化

原 R1 在环境 probe 阶段拒绝超过 32 MiB 的普通 stdlib 静态归档，native 阶段未进入。R2 只将初始 stdlib 清单和冻结清单复核改为完整分块读取：仍保留 192 MiB 总额、4,096 件文件、精确 EOF、普通文件及 fd/路径前后身份门。16 项实际文件回归的完整结果与历史 14 项不完整修订一并保留。

原 common 的 25 个函数中，23 个 AST 相同；只变更 stdlib_inventory 和 audit_environment，加入 stream_file_pin 与 audit_frozen_stdlib。3 份 native 控制源码与 10 件数学输入的原身份完全一致。完整数学 ZIP 的所有成员 CRC 通过。4 份 CI 文件只变更当前操作身份；prepare 中 reused_native_source_files 的描述由 4 改为 3，与实际修复范围一致。

主审将保存件读者中的 8 个操作身份 literal 反向替换后，整份源码与原 R1 逐字相同。所有数学、完整 owned buffer、ABI、环境与源身份判定保持不变。整个 workflow 除 R2 操作身份和新 capsule manifest 身份之外，也与 R1 逐字相同。原 scope、official_pipeline、ABI、action_encoding、budgets、static_source_CFG_bounds、acceptance 和 failure_custody 字段完全保留。

主审第一版只读比对脚本曾将整份文本中的 R2 全局替换为 R1，误改了本应保留的旧数学 R2 文件名，因而 exit 1；修正为源码差异中确切的 8 个操作 literal 后 exit 0。两版脚本与原控制记录均持久保存。该修正未改任何候选源、数学输入、预算或工作流，也没有额外 native 执行。

## 下一次执行的确定边界

本次 main 提交包含标记 [ACT-NATIVE-R2-ONCE]，只准入新专属 workflow 的 attempt 1。原 R1 目录、工作流和失败结果保持原样。固定计划仍为 8,633 次 native，预期 8,591 success、39 Core refusal、2 ABI extent refusal、1 ABI alias refusal；0 新统计样本、拟合、VM、owner 或采用调用。

完整接受仍要求实际新环境准入、原 systemd InvocationID/pidfd/cgroup 终态闭合、冻结保存件读者成功、原 GitHub run/job 成功、唯一 artifact 的完整下载及嵌套 manifest/CRC/SHA 复核。当前结论只是可以执行这份固定版本，并非 R2 数值资格已通过、生产 owner 已采用或 RSI 已实现。
