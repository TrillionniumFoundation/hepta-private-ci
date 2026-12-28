# V6 原始执行：HIA 完成，参数事务未进入

原控制器 `1a29d72cc88-d253-9be3` 权威终态为 failed / exit 2，控制 stdout/stderr 完整并已持久化。原 RESULT 保持 FAILED_OR_UNKNOWN，实际 wall 为 51.78895648289472 秒。本文仅覆盖这一次原运行，后继续接不能改写其失败。

实际完成 2 次 hia_verify、1 次 hia_emit、1 次 hia_evaluate_owned。原 worker 作业 `1a29d7377ac-161c-b` 的完整 1775 字节报告返回 completed、planned_workload_complete=true、termination_confirmed=true。两侧使用同一 HIA native artifact，结果 unchanged、adopted=false。这不是模型质量提升证据。

两项验证分别限定于 canonical Core 准入、同一已识别实现的完整编码重新生成。完整证明报告附有假设和未证明事项；不据此宣布整个 HIA 语言安全、独立 Core-to-machine 精化或任意行为质量通过。

评价回执 hia_read 已完整返回原 2142 字节，内容 SHA 等于服务发布的 artifact SHA。随后的 Python 排他保存因 evidence 父目录不存在而抛出 FileNotFoundError。因此原执行尚未读取、核验全部 measurements/cost 字；参数 inspect、patch、status、restore 均为 0。模型 forward、梯度训练、生产修改和安装均为 0。原 runtime 正常退出 0，驱动失败与全部费用原样保留。

六件 JSON/stdout 是逐字保留的原报告或服务回执内容；PUBLIC_CONTROL_PROJECTION.json 给出权威终态及完整 trace 的 size/SHA。不发布完整私有配置、owner custody 文件或二进制。全部整理是读取已保存本地证据，新增 HIA、参数、模型和远端调用均为 0。

后继续接必须保留同一实际 owner、原请求、累计费用与完整参数恢复门，不能重复 evaluate 或换 key 清空预算。即使一字不可变参数与逆工件成功，也仍仅是来源/存储机制资格：不闭合全 3072 字事务、有效父权重预算、NDU 或行为质量。子集科学状态仍是 UNQUALIFIED_PARTIAL_EDIT / NO_SCIENTIFIC_EVALUATION。
