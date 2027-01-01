# 固定 Gate 的新 64 输入离线字节重放：R1 原始执行留存

## 结论与作用范围

唯一远端 R1 已完成：64 个有效 query 全部为 `outside_all_fixed_balls`，选择父输出 64 次、候选输出 0 次；64 份选中完整词表字节均与对应父输出逐字相同，严格保持门及 argmax 保持均为 64/64。没有 invalid、非有限或越域 fallback。此为对已保存 hidden 与两侧 logits 的离线字节重放；模型、tokenizer、新权重求解、RNE、原 76 个 Gate query 的重复运行均为 0。没有执行 native gated forward。

原静态候选的新 64 输入负结果保持原样：原 1/5000 门 0/64，argmax 63/64。新 64 现在已曝光，不能再作为未见测试，不能称为概率独立样本或总体保持证明。

须同时保留先前独立已完成的锚点证据：teacher 12/12 选择候选 W1，旧开发保护 64/64 选择父 W0。本次不重放这 76 个 query；它们与本次新 64 个 query 是不同执行。前次证据 blob 为 `130b7bb0252788d8b2144e48081bcb5d709c9345`，144992 B，SHA256 `1aa51ae1574997145711573e37077636e4befba27b8730fd3464e88a8a64faa8`。

## 唯一派发与终态

正常 H/ROG job 为 `1a2cf8d34e1-17916-1c2`，幂等键 `pft971240-retention64-frozen-gate-byte-replay-remote-v1r1`。权威终态 succeeded、exit 0，未 timeout 或 cancel，stdout/stderr 已完整、持久且无截断。这里只派发一次；原 local V1 永久保持未派发，不得把它写为本地成功执行。

R1 source tree 为 `79809d772d0332d9d86d13a2b696f51f09180e62`，Root 准入 blob 为 `d2d9426caadaaa75f4aead56061c285077920f60`。原 driver 与两个 Gate 模块逐字保持原件；仅运行环境、输入路径、输出目的地和显式 V8-schema 投影由已审 R1 绑定。规则、body、候选、半径均未修改。原提取 V1 的 KeyError 失败及其后 R1 提取均保留，不能算模型重试。

实际解释器为 CPython 3.14.4、Linux x86_64、little endian，/usr/bin/python3 -> /usr/bin/python3.14，7477160 B，SHA256 `52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41`，前后相同。affinity 为一个 CPU，nice 15。CPU soft/hard 为 15/20 秒、AS 512 MiB、H wall 40 秒。

## 输入及实际工作

原完整 ZIP 为 26850365 B，SHA256 `1c908c6393934978ee0b18d0d3be9ee722f6442444a39f8ca2afed814f1db4c8`；前后身份相同。固定 Gate body 为 7776 B，SHA256 `61ae99a3bbdfcab023833442ab3c9e2effd0cde38b4841c145db41a2661b8744`。原规则来自 6b3a5c9a147a8da05e23883e0dad0291989ae8a4，规则 SHA256 `4d408add4bf6764dd6daeea5272c6fe1ca68f3900f3ee6f39b815ea152acad01`。

本次完成 64 query、8192 个 F32 词解码及整数 ties-even 量化、768 个距离、98304 个坐标距离步骤和 294912 个显式距离算术操作。最大距离整数位长 47；没有重新求 minimum/radius。全部 source/input 前后相同。4 个 NPZ / 12 个 NPY 的原布局、完整词表 outside 字节、64 对 hidden 和选择后的完整输出均经实际读取与核验。

driver 的显式 I/O 记录为 22 次文件读取，54437502 返回字节；64 次 hash / 172161329 hash 字节；23 次 ZIP member 读取 / 78851609 member 字节。它们是实现所记逻辑 I/O，不能等同物理磁盘读取量；driver 最后 RUN 回执写入及 stdout 不在其自身快照内，原回执已说明该截止范围。

## 成本

同一拥有进程在最终 stderr/exit 之前的累计 CPU 为 user 0.21210099999999998 + system 0.044021 = 0.256122 秒，观察 wall 0.24176278400045703 秒，峰值 RSS 140736 KiB。该 wall 起点和进程 CPU 起点不同。driver 的较早快照为 user 0.206776、system 0.041954、wall 0.2125870070012752 秒，不能与外层相加。

H 权威终态确认成功，但没有给出覆盖进程最终退出的独立 whole-process CPU/RSS。因此完整字段 `whole_process_cost` 保持 null。这里没有速度胜利或模型加速结论。

## 原件和输出保全口径

RUN_RECEIPT_V1.json（70590 B）、REPLAY_REPORT_V1.json（66106 B）、stderr（4900 B）、stdout（258 B）均由本次 H 原件取得并完成 Git 全文 SHA/readback。三个 H 原响应保留原字符串，不经 JS 数字重序列化，以免破坏其中大整数身份。两份大 JSON 各分两段读取，并绑定同一远端文件 version 及完整 SHA。

选中输出为：

| 文件 | 字节数 | SHA256 |
|---|---:|---|
| SELECTED_A_LOGITS.f32le | 6438912 | c25ef94a06ba4b7b55db729901a576dfb58f1ed5ecdbdc99ca5fc97cff7f3768 |
| SELECTED_B_LOGITS.f32le | 6438912 | 7b9c180f107f509a6919a7669131fd762663662e1261a36abc2bfc883de3cfa9 |
| SELECTED_HIDDEN.f32le | 32768 | 989b2ad15f71bb45c96cbba3733e0495936811d71e84fffbbb18b794da0d7596 |

本次全部选择父输出，两个 logits SHA 恰为原 parent_a/parent_b NPZ 的完整 logits payload SHA；这由本次 64 行全字节比较及输出 SHA 双重支持。后续可从已经保全的原 ZIP 中提取同内容 payload，不能把这种物化写成新 H 输出的全字节读取。当前两份大 logits 仍在本次远端输出目录，待原 ZIP 本地完整原子交付后追加同内容 Git 对象；不读 .part、不重复下载原 ZIP、不再次执行 query。

hidden 已从原固定 capsule 的 parent_hidden_base64 建立同内容 Git blob `03e963a4b18c48955e44990644acde825275ed8d`；这不是一次新的 H hidden 全字节读取。Git connector 对该二进制 blob 的 UTF-8 readback 拒绝，未冒称全文读回；可按该 blob 与原 capsule 检查同内容。本批文字树不宣称尚未附入的两份大 logits 已完成新物化。
