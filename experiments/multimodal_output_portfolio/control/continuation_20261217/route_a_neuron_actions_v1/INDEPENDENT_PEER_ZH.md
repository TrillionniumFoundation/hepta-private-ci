# Route A whole-Neuron 工程门独立静审
状态：本轮仅源码、JSON、身份和完整文本差分审阅；没有 AST/import/编译/test/fix/fmt/H/ref。
结论：在下列固定范围内未发现新增静态阻断，可交 ROOT 按原普通 push 门唯一触发；这不是运行通过。

## 固定身份
- 审阅包：7f5573021bf6a235543c01c61d208d541ee7cfca。
- helper：7a4d2942a2c610db5ce9aac77c8527ae4d29ae18，387 行，28,283 B。
- workflow：497501b65d4c4c71ccb69fe51e1d83c88c8a4dd6，114 行，4,640 B。
- RUN：e32b3fc83c8c16761d0cea0c9a684ed463d8f5ed。
- 协议：338208b33a93e7226c3733a92565d05e790be018，78 行。
- exact delta：d0f63330f96aab4438873f5662826cff637fe09c。
- 产品 source：fb486b6ae05b0fca18f63914ab0960d9a5977bbf。
- tree：38f952f06ba1013f982650f7ca23da8ef94f9914；实际直接父及 format base：d583413ebc4cbffbf8154f9388ebc2dd7ac7eb0a。
- 独立纯数据核：bc6528b3a33017ec092b47059dac69e5a7ce78c3，2,765 项；这些是身份/文本/树映射检查，不是测试用例。

## 实读与独立重建
全文读 helper、workflow、协议；读全 31 个 helper 与 13 个 workflow 替换。
正常重取旧 645 helper/WF/RUN，正向和反向逐字恢复完全相同；40 个 RUN 顶层字段按原键序双向恢复。
14 个仍在使用的辅助函数原字相同，包括进程组清理、单绝对窗口命令、snapshot 和 JUnit。
对作者提供的正常 Git 原树对象独立重建 57 个规范 tree SHA，逐层走完 282 个 pin。
实际 base→source 完整不同叶恰 10 路径，其中 5 Rust 与已审 Route A 实码/三前像完全对应；本次无归档 Rust。
我没有重新发 57 次 Git tree 请求，也不把这些身份检查冒称 105 份 Rust 的新全文语义审计。

## 测试和依赖范围
旧 280 路径全保留，275 tuple 不变、5 更新、2 新增；282 针合 6,187,333 B。
两项 Z 身份更新只是固定实际源，不能视作本门运行 NDU unit tests。
本门实际命令仅 whole codex-hepta-neuron，一次 normal just test，无 required-leaf 过滤。
旧 16 个 Neuron 必需叶全部保留；Route A 两叶、CellHead 三叶、Sparse 五叶共 26。
新十叶与原源码唯一声明逐项核对；全 crate 总数仍 null，须由本次真实所有 JUnit binary/日志确定。
旧实际 current_exe journal 子测试段另实读；三 Cargo 原字与 105 文件的有界字面扫描来源支持不预构建 codex CLI。
这个结论不扩大为全仓所有配置无外部进程；实际工具链和全部锁定 workspace 仍由普通命令验证。

## 预算、错误和后像
原 job90/step79 分钟、共享4500秒、test1800/fix600/fmt120、短命令30/cleanup2/final90均不增。
删除不用的 CLI1800 秒阶段没有把其额度挪给其它阶段；原短私有 TMPDIR、单构建/测试线程与运行环境拒绝门保留。
每次 owned group 清理不能确认时禁止后续命令；timeout 保原日志且不会进入下一阶段。
普通 fix 非零可继续 fmt 后最终失败；这不是忽略 fix 错误。
最终成功同时要求真实 whole test、原源码未变、fix/fmt 零退出、完整 final capture、允许改动域与 JUnit。
测试后像没有再次运行测试，postprocessed_content_tested=false；任何 patch 仍需 ROOT 按实际差分另审。
只允许 Neuron src Rust 后处理；所有 dirty/untracked 并入 bounded snapshot，禁止未跟踪文件或其它 crate 改动。

## 原件接收和产品边界
320 路径/单文件8MiB/快照源码64MiB保持；最初原件加五快照仅源字节至少37,123,998 B。
没有 aggregate artifact 硬上限。JUnit8MiB是验收门；finally 可保完整更大失败 XML，不能改写为失败保留硬cap。
旧16MiB receiver不能复用；真实 ZIP member/展开量/日志另冻结接收预算。
硬取消可能仅留前缀、无末 receipt；原共享窗口不证明所有 Python/hash/fsync 能在残余150秒完成。
成功不证明实际 producer、canonical Agentd、Group candidate 或共同训练 profile 已接线，也不提供新授权、完整成本或全局 NDU 最优性。
只允许 ROOT 发新独立正常事件；旧645/5fb/Z事件与原失败记录保持不变。
