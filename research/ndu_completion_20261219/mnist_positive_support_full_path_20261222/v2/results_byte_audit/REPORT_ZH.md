# MNIST 全路径新 profile：保存字节审计与无损分卷

本目录记录已经完成的全路径评价及其字节后处理。科学来源固定为 `782698d0e215caabd20d77a6fcacdbe3e2cf5882`，原 H 作业为 `1a2a302f616-d253-132f5`。本次后处理不解码 NPZ、不调用概率编译器、模型、评分函数或 RNG。

## 范围

原科学运行保存 Pstar 与 qplus 两个新条件律的完整结果。二者是对已经观察过的 MNIST 保存 forward 的事后评价，不是新 holdout，不与原浮点 P、旧 q52、selected-only 或 LHS 声称等价。固定编辑值仍为 seed 7103 的 −10、8207/9301 的 −8，baseline 为 0；没有重新选择输入或参数，没有改写旧 c_accept。

本次检查逐件核对原输出清单、原源码冻结、已保存 forward 与准备数据的 SHA256，并前后复核。PATH_AUDIT 仅作记录覆盖、上下文字段、成功标志、旧缺失掩码及已保存 CE 数值严格符号比较，不重建概率或重算 CE。320 叶和 19,200,000 路径对是固定源码布局与原 RESULT 工作账本的声明；每行审计记录并没有独立的“320 叶”字段。

## 阅读结果时应保留的边界

- 旧 7103 edited 的 96 条 q52 缺失仍保留在 old_q_available；新 qplus 完整不能回填旧法。
- seed 9301 的一条负 CE 差保留，严格按保存 F64 比较，不加容差。Pstar 与 qplus 各保留该条的两臂原审计记录。
- 保存的 quality 是期望质量指标，不能称为概率质量。路径质量相关记录是 exact_Pstar_total、exact_qplus_total_numerator/denominator、support_equal 等原字段。
- 新 qplus pooled ΔCE 为 0.00026167848477357225，期望质量差为 −0.0000020900167630632562，逻辑 MAC 差为 −11.427728975049265。三 seed 先对每个输入的指标取平均，再配对；不是把 seed 混合成一条律后计算 CE。
- 原科学完整主窗口 wall 为 625.995944004 秒、CPU 为 612.458434525 秒；编译单独窗口、其他 phase 和整体窗口重叠，不能相加。字节归档开销另记，不算模型节省，不擅改原费用系数。
- 原科学实际 H exit 0 与完整双 EOF 是外部退出观察。内部 RESULT、后处理 passed 和后处理 H 退出分别记录，互不替代。

## 交付结构

`ARCHIVE_INDEX.json` 列出四个无损分卷及每个原始相对成员。三 seed 分卷各保留 313 对自然批文件；元数据卷保留全部原顶层文件。所有成员只按字节读取和恢复核对，NPZ 未打开。四卷共同覆盖原完整 run；单卷均须实际小于 100 MiB。归档中的 mtime、uid/gid 和存储权限仅作传输规范化，原文件内容及原目录未改。

`BYTE_AUDIT.json` 给出实际覆盖、前后身份比较与归档阶段耗时。`PUBLIC_MANIFEST.json` 绑定顶层投影字节；原较大 JSON 采用 gzip 无损存放，原 PATH_AUDIT gzip 和 PER_INPUT NPZ 保持字节。完整原 H 回包与 nonce 留在 private 审阅目录，公开退出投影仅列必要状态、原 job、流字节身份。

原科学目录与 source_v2、transport_v2 均保持原样。完整流与逐成员索引通过校验后才给出以下实际交付。


## 实际保存核对

字节作业 `1a2a3191771-d253-134fc` 实际 succeeded / exit 0，stdout 711 字节、stderr 0 字节，双 EOF、durable、terminal confirmed，无取消或超时。后处理程序报告窗口为 9.52326035196893 秒；这是字节读取、记录检查、压缩与回读开销，不是原科学内核耗时。

原 run 为 1,888 件 payload 加 MANIFEST 自身，共 1,889 件、179,254,191 字节。全部原输出前后核 SHA256；12 件源码、960 件保存 forward（1,022,620,103 字节）、4 件准备数据及 5 件额外固定输入也前后相同。60000 行顺序与唯一覆盖为三个 seed 各 input_id 2000000–2009999 × baseline/edited；939 对自然批中每 seed 最后一批从 9984 开始、大小 16。记录中的 Pstar 正叶 F64 下溢数总计为 0。

seed 9301 的负 CE 输入为 `2003276`，batch_start `3264`、local_input `12`。Pstar 的保存 CE 为 baseline −0.032424133838393106、edited −0.03242413400899098；qplus 为 baseline −0.03242413383839314、edited −0.032424134008991065。两个 law 的原两臂整行分别保存在 NEGATIVE_CE_RECORDS，不删去其他全量记录。

| 无损分卷 | 原成员数 | 归档字节数 | SHA256 |
|---|---:|---:|---|
| RESULTS_metadata.tar.gz | 11 | 21223098 | `a26db454face5fba4e1bc85f8954bad50a9c961f02b3e39cf95efacd5bad6586` |
| RESULTS_seed_7103.tar.gz | 626 | 50690933 | `639da8cf56e4c206efedaa8c2f26b2bb5aa37c5369355f04a95672764c9aaf3d` |
| RESULTS_seed_8207.tar.gz | 626 | 51325705 | `37d1404b307efc889800c428062a48d55ecc53c4f2e669c0e534d8c94810c8a3` |
| RESULTS_seed_9301.tar.gz | 626 | 51493938 | `64c9f2a2fc105fbe117d3faa1ce51a74241dfaa0c0c2ef8f554b4a6d2fff6a4d` |

四卷共 174733674 字节，逐卷完整解压读取并核对所有 1,889 个成员 SHA；没有 NPZ 解码。四卷及完整 PATH_AUDIT.jsonl.gz / PER_INPUT.npz 留在 ROG 新归档目录，供 root 选择附件发布；本地只回收小件，未假称已下载四卷。原顶层 MANIFEST 与全部四张表可由本组恢复。原 START/IDENTITIES 与 939 对批 NPZ 则在四卷完整保存，未丢弃 provenance。

`PUBLICATION_MANIFEST.json` 只列本地这组小文件；`ARCHIVE_INDEX.json` 与单独的远端完整清单列 ROG 全件，不把本地小件误称完整 run。原公开核心的 PUBLIC_MANIFEST 绑定 17 payload，另有清单自身；PATH_AUDIT 和 PER_INPUT 的精确字节/SHA 已列在该清单。
