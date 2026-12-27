# 三根 WAIT：31 次真实 H 捕获与 2272 行新输入

本次已完成唯一的 31 行 BP4 Actor 捕获，所有 155 个新输出字段均与原保存结果逐位相同，三个旧 root 的 H 直接复用。新输入含 2272 行，唯一旧标签修改是三根 SUBMIT_1→WAIT；其余旧数据逐字保持，追加 31 个此前缺少 H 的状态。仍没有新权重解或模型采用。原始结果见 [RESULT.json](output/RESULT.json)，实际成本见 [EXECUTION_RECEIPT.json](EXECUTION_RECEIPT.json)。

| 世界 | 原 combined root 行 | 三根新标签 | 旧 root H 复用 | 新真实 H |
|---|---:|---|---:|---:|
| iid_43 | 1847 | 5→1 | 1 | 8 |
| iid_49 | 1948 | 5→1 | 1 | 8 |
| ood_51 | 2202 | 5→1 | 1 | 15 |

## 已核验的事实

- 31 次真实 Actor、31 次原 head、31 次被动 tanh 捕获；q、belief、logit、mass、bank 共 155 个字段逐位一致；31 个 BP4 原动作一致。
- 三个旧根 H 未重算；其原保存的 15 个字段与原 FULL_FORWARD 一致。原 root-only 闭包与完整 2241 身份均核对，新增 31 身份完全不重叠。
- 原 NumPy/Python/BLAS/libm/libc/fenv/线程/affinity 数值 profile 前后仍精确为 91eb9712…0df3a。原 Actor AST、BP4 四张量、解析物理模板均绑定。
- 原数组前 2241 行的全部非标签字节保持，三项旧标签之外不改变目标；新行按冻结顺序追加。设计域仍 1387 行，新 fresh 域为 885 行。
- 相对 BP4，全部目标共 21 个动作变化；追加 31 行中 4 行偏离 BP4。2272 个 H49/mask/固定 terminal 字节键全部唯一，0 alias 冲突。最小非零 H 原始 dyadic power 为 −69。
- 0 新 Boolean/value DP、support traversal、优化、梯度、native、entropy、世界或模型 checkpoint。完成的捕获不等于共享 Q147 可行。

合并和来源变化的完整记录在 [MERGED_INPUTS_FROZEN.json](output/MERGED_INPUTS_FROZEN.json)；[EXACT_ALIAS_DIAGNOSIS.json](output/EXACT_ALIAS_DIAGNOSIS.json) 只排除完全相同输入要求不同动作这一必要障碍，不证明一般线性可分或半径内 F32 可行。

## 执行与保存

原 desktop venv 的唯一执行 exit0。worker CPU 1.673531434 秒、wall 2.237656059 秒；launcher 区间 CPU 1.811687668 秒、wall 2.680738685 秒，进程总 CPU 计数 1.838827705 秒，RSS 89224 KiB。hard CPU30/AS512MiB/wall60 与原 affinity0…47 保持；后者不称单物理核。

原完整证据档 1,065,103 B，SHA f337ec02a5477f1c0cbb949f859069023a1702189bbfa729e014d91ac54fe41a，43 成员/42 manifest 内容全部校验。归档没有新科学计算。固定版本二进制取回共 24 次读取，17 个成功块、7 次 SSH255 失败全部留存；另一次批量文本读取失败也原样保留，未重启 Actor。原字节、传输验证器、失败回执和成本包含在一次保存的完整 Library 外包中。

完整外包 1,140,323 B，SHA 99b399d7a3e7c10dced7267bc31a391d210aec3e4027d81d43840645449bc3b5，Library ID：libfile_fde3_f-fa451e89b06481918f0e8d14b66aa7d1_8da960a3c0b48191a74898256d846263，version0。保存回执见 [COMPLETE_LIBRARY_SAVE_RECEIPT.json](COMPLETE_LIBRARY_SAVE_RECEIPT.json)。

## 仍需证明的部分

本次新 NPZ 为 927081 B，SHA 03556e8d51d5df67fa319f4bd8ecfd14ce6985ecac2dbe6e1ddf4ca0431eb41a。它与原 2241 标签是不同且明确版本化的问题。原旧标签的不可行性证明仍成立；不能把旧证明套到新标签，也不能由新标签无 alias 冲突推断共享头可行。

三个抽象 WAIT 策略的闭包与每个原固定 law 的单步包络见证已由之前 Boolean v3 冻结。本次只使完整目标所需 H 可用。只有之后的共享 F32 Q 真正通过半径、所有合法比较、原 Actor 闭包动作及不变字段门，才能继承这些条件性的有限图根值结论。此集合已曝光，不是泛化样本，两 law 也不是独立世界。

此 Git 载荷保留原源码、协议、审阅、原输出 JSON 与全部哈希。五份真实 NPZ（三个逐世界捕获、FRESH31、COMBINED2272）仅在完整私有 Library 档中；[ALL_EVIDENCE_MANIFEST.json](ALL_EVIDENCE_MANIFEST.json) 仍列出它们的原身份，不以本目录代替私有数组。

