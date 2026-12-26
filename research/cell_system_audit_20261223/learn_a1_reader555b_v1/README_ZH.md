# A1：555b Reader 与 HIA 局部更新资格结果

本目录保存实际构建、原生执行和 Reader 数值资格的来源。执行底座是产品提交 `555b6055d7ff17abf1e503821dd95f9839213511`，附加独立研究 example。

## 实际结果

| 项目 | 实际结果 | 原始记录 |
|---|---|---|
| Reader 构建 | Cargo 与外层任务均 exit 0 | `build-attempt-v1/` |
| HIA native | 106 次确认返回：38 接受、68 拒绝且零写入 | `qualification-attempt-v1/artifacts/QUALIFICATION_RESULT.json` |
| Reader | 52 次实际 forward，22 eligibility 与 30 update 对照 | 同上 |
| 主机提前拒绝 | 6 项 | 同上 |
| 原件独立复核 | PASS，未新增模型或原生调用 | `qualification-attempt-v1/independent-check/CHECK.json` |
| 数据集训练 / owner 参数采用 | 0 / 0 | 原始结果与范围声明 |

这些结果闭合 A1 算术、ABI、来源一致性，以及更新后的参数进入真实 Reader 这一层。人工链只改变 bias：原始 score 从 8,388,609 变为 12,582,913；标签 1 的 Brier 改善，标签 0 的 Brier 恶化，双方原始分子均保留。另 14 项梯度效果记录属于合成 ABI 输入。它们不能替代真实数据的学习收益，也没有构成 RSI。

构建外层耗时约 389.416 秒，资格外层约 9.674 秒。子进程 CPU 是包含嵌套子进程的累计量，单个子进程最大 RSS 不等于并发总内存；不得把内外层重复相加。

## Git 中实际交付的文件

24 个冻结源文件已分六次提交，位于 `source/`。本次追加实际构建、资格、guard、原件复核、共享 target 释放记录，以及冻结清单与历史版本差异。

完整原始证据包共 **1,285 个成员**，压缩后 **3,812,761 字节**，展开 **14,802,164 字节**。八个分片在 `publication-evidence-v1/parts/A1_READER555B_RAW_V1.tar.gz/`；完整成员清单是 `publication-evidence-v1/MANIFEST.json`。收集阶段已经抽取并校验各成员，见 `ARCHIVE_CHECK.json`。发布只复制原件，没有重跑科学实验。

按分片文件名排序连接得到原始 tar.gz。连接结果 SHA-256：

`c8a503fdaf5abbaeb83b353425b4862160ceee739c38548c634d7a3cb50665a4`

## Reader 二进制保留位置

实际使用的可执行文件为 58,565,368 字节，SHA-256：

`a8a58852db3db2deac6c7ef76d54faa52ba0c900234196756fd29d949a559589`

原始文件、13,581,775 字节 gzip 和 29 个 gzip 分片完整保留在 Pocket4 任务目录，**未上传到本 Git 目录**。原收集索引 `PUBLICATION_INDEX_V1.json` 同时列出原始证据包和二进制包，描述主机上完整收集的范围；Git 可获得范围以 `ROOT_PUBLICATION_SCOPE_V1.json` 为准。原索引字节保持不变。

## 下一层验收

A2 仍需通过唯一 owner 验证 CURRENT、输入、提交及冷启动连续性；真实 HAR 实验须遵守冻结的七算法、八 seed、两代采用和唯一 E 释放约定。A1 结果没有提前完成这些验收。此前失败或取消的构建继续保留在相邻 `learn_a1_build_attempts_v2/`。
