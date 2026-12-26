# HIA binary64 除法：原 q1 完成

本目录保存实际资格所用的 HIA 生成器、生成源、独立 Fraction 参考、冻结用例及执行结果。唯一原作业 1a2aff1681f-d253-2b01f 已可信完成，exit=0；结果没有通过重新运行补造。

224 个独立参考用例分别经过 Core 与直接机器码的 reference/candidate 两侧，合计 448 次 Core、448 次 native。全部返回状态、只读输入及完整工作/输出缓冲比较通过。用例包括有限正常数、次正规数、带符号零、舍入边界及非有限值、零分母、extent 拒绝；通过范围是这个冻结有限菜单。

生成算术使用整数恢复除法与显式 round-to-nearest ties-to-even；参考使用 Fraction 精确有理数及独立舍入，不调用候选恢复除法。它为 LDL159 提供除法部件，不构成整个 LDL 核或模型质量资格。

| 记录 | 实际数量 |
| --- | ---: |
| 独立 oracle expected | 224 |
| Core 顶层调用 | 448 |
| native 顶层调用 | 448 |
| model forward / backward / owned | 0 / 0 / 0 |

墙钟 10.013315085 秒，coordinator CPU 2.627728886 秒；后者不是所有子进程 CPU 总和。只进行了各一次候选导入、Core 准入、机器码生成及 encoding 重推。原协议 52,512 B，SHA256 0a9c6763393ae8d4946c238a68e6583b0946087b85b267b11d5f7310078829d2。原 measurement 1,562,122 B，SHA256 89a40f74947b3387176f2276b4de9c8b71e40819de4593e1f533f4639d19f329。

完整原结果摘要及其对象哈希见 [PUBLIC_RESULT.json](PUBLIC_RESULT.json)，数学范围见 [PROOF.zh.md](reference_prepare_v1/PROOF.zh.md)。准备文件中的未运行状态描述其冻结时点；本文件与结果描述之后已发生的 q1。private 原始归档 959,966 B / 4da68c4704e5813f86d51505007a887ee90a8382ac0543ac4abed3166771beb0 保留于研究目录，未把归档恢复计为新科学执行。
