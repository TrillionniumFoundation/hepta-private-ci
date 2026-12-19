# 持久成对 Hildreth V1：实际结果与完整原件

## 结论

正常单次四臂 job `1a28e610c93-774e-8a3b` 已 succeeded / exit 0，未超时、未自动重试，父进程已确认子进程组不存在。本次实验执行完成，但未取得修复改善：16 个 repair 均以 `solver_cpu_budget` 返回，未开始最终重构或 repair-after 验收。不能据此判定约束不可行或 F32 检查失败。

所有 16 个 soft 候选的 CE 门通过，四模态严格质量门 B 均未通过，文字质量仍为零。三个 gated 臂的 12 次决策均 HOLD 并保留初始 checkpoint；ungated 对照 4 次提交 soft 候选。最后一次 ungated 的音频质量增量为负，原件保留。

## 有效观察

| 项目 | 实际值 |
| --- | --- |
| 完整 sweep / 逻辑 group | 462 / 173,144 |
| legal rival 扫描 | 30,981,327 |
| dual 更新 | 166,448 |
| 成对 / 单行更新 | 144,974 / 21,474 |
| box 投影 | 332,896 |
| NNQP 候选比较 | 694,541 |
| 重构完成 group | 0 |
| repair 应用 / 拒绝 | 0 / 16 |
| CE 通过 / B 通过 | 16 / 0 |
| gated 提交 / ungated 提交 | 0 / 4 |

父进程 elapsed-before-publication 为 315.68432413740084 秒，父进程加已回收子进程 CPU 为 299.571136 秒。worker 峰值 RSS 523,370,496 B。原 4 CPU 秒 / 8 wall 秒 repair 子窗、64 sweeps、gamma=1/256、R=8、F32 权重盒、目标字节验证及 CE∧B 门均保留。各 repair 实际完成 24–31 sweeps，在重构之前到达 CPU 子窗。RLIMIT_CPU 的 480/481 不是聚合进程树 CPU 上限；原件明确该范围。

## 原始字节闭合

完整 490 文件共 75,992,784 B。远端数据专用打包完成后，ROOT 按固定 version 分 174 块接收，各块 SHA256 和完整 ZIP SHA256 均通过；中途 SSH transport deadline 只重读缺失块，没有重新运行科学实验。

- ZIP：7,985,905 B，SHA256 `6cc2d89126d94d0af4b6d8a1f7e8073ddf607fdca679733f2f632780f9450e9e`，Git blob `eadc96082fb70634b9a63d6e7476188ffb5327b5`。
- 206 个唯一 ZIP 成员、203 个不同原件对象、6 个相对初始 checkpoint 的 XOR 对象。ROOT 本地逐成员 CRC、编码 SHA、反 XOR 后 SHA、490 个路径及完整 manifest 均独立通过；恢复每一个原件，不执行归档内源码。
- 主 manifest：73,169 B / `2b5cc1078ef37273d4b5ca22b2e273a68931b68aef435512f8f1d9b32150df05`。
- calculation verification：139,489 B / `7e4173d195cc2f95b7ab988411386ba2ca66616c89eefd5462b4ac7c872d6b66`。
- 本目录单独提供全部 16 proposal、16 decision、parent receipt、verification 和索引，全部其余 checkpoint、实际媒体和逐树结果包含在完整 ZIP。

原生 H 文本按原字保存，stat 的大整数不经 JavaScript 数值转写。ROOT 派生汇总与原生证据分开。本地恢复后的 stat 不是远端原 stat；旧运行、未知和失败不覆盖。

## 下一算法增量

优先减少逐 group 的 Python / tensor 调用：跨独立输出槽批量计算 rival 分数和两行 box 更新，保持同一槽的条件顺序、共享 lambda 与 Dykstra 残差。跨槽的执行顺序和 F64 舍入路径确会变化，须新版本、重新定义截止前缀和真实工作计数。不能称原 V1 位级等价或预填提速；最终实际 F32、R8、全部目标字节及四模态质量门继续原值。

本实验仍使用冻结旧 coupled-mask 生成树，不能用此前独立 mask API 的回归替代训练接入。当前小模型和研发数据也不支持全模态基础模型优势或完全替代 BP 的结论。
