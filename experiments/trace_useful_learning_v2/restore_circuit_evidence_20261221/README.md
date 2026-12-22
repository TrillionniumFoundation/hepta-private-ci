# 跨进程恢复、真实 Circuit 与 learned-abstain：代码交付

日期：2026-12-21（America/New_York）。本提交把封存的 26 个 Rust 文件实际装入研究分支。实现版本化、有限容量的恢复 envelope，将持久来源 owner 的当前有效性重新带入恢复和路由，并把模型输出的停止动作映射为真正 ExitAbstain。

新 A/B 测试在独立进程中恢复三个 head，使用已保存的原签名 bootstrap，重新打开真实 Ledger、Memory、artifact owner，执行 Automation Decide 与 selected Exit。B 不签名、不拟合、不发布。live 与 Decide 后撤销两组共四个子进程；另外五组独立恢复场景保留十个子进程证据。旧测试的 B 仍重新签署 fixture trust/lease，不能和新路径混称。

## 实际验收

| 项目 | 结果 |
| --- | --- |
| Agentd decision_replay_binding 完整目标 | 29 PASS，2 个 ignored helper 由父测试显式调用 |
| Intelligence cell_circuit_route 完整目标 | 11 PASS，0 skipped，包括旧 6 项、新 5 项 |
| scoped just fix 与 just fmt | 两项 exit 0；无关样式修改已回退 |
| 最终代码来源 | 26 份格式前输入对应实际测试源码；相同 rustfmt 重现后的文件与交付字节一致 |
| root 独立安装核验 | 完整 codex-rs 10,415 条路径/type/mode/blob 一致，另核对 5 个根工具文件 |

功能门槛在 macOS arm64、Rust 1.96.0 执行。原始日志显示 --nocapture 使 Nextest 实际串行。Agentd 命令通过所在的早期组合 job 整体 exit 1，因为原生测试 helper 存在宏导入歧义；修正仅影响该 helper，随后原生目标独立通过。原始失败、后续成功、四次 Linux 服务取消及一次无法观测启动的正式退役记录均封存。机械格式化后按仓库要求没有重跑功能测试；格式重现不是新的功能测试或独立语义证明。

## 原始证据与范围

[完整封存包](restore-circuit-final-v2.tar.gz) 包含 148 个普通文件、19,530,481 个解压字节，包括最终 payload、安装 patch、全部实际日志、失败历史、测试源码清单、格式前输入与格式后重现。SHA256：03995f62c19fe77d39305d8ea5e2ecaee89d6a7bbbfab3d004ebf953b894c6e6。

[交付路径](final-paths-manifest.json)、[实际门槛](qualification.json)、[原独立安装](install-check.json)、[格式重现](formatter-reproduction.json)、[root 发布前核验](ROOT_INSTALLATION_CHECK.json) 和 [封包交付记录](delivery-receipt.json) 保持精确身份。原执行者 README 的“尚未发布”描述保存在封存包中，指当时交付时点；本目录记录 root 的实际安装提交。

恢复记录容量上限为 4096，数值累积另有 65536 行上限。sidecar 遵循 caller-owned 创建、同步、rename 与父目录同步约定；这不等于跨所有 owner 任意崩溃窗口的原子性证明。新 E2E 恢复的是 head 与来源，再启动 Circuit；它没有证明进程中断后的在途 Circuit frame 恢复。临时 owner 数据库已按 TempDir 生命周期清理，真实子进程日志保留。

本次验收关闭版本化恢复、当前来源检查与真实 Circuit 的组合缺口。跨多代的实际 installed-parent、外部教师在线接入、生产 effect 权限、公开 useful-work 清算、分布式加速及基础模型收敛仍须独立验收。主分支新增 population/feature 功能的实际组合门槛另行记录。
