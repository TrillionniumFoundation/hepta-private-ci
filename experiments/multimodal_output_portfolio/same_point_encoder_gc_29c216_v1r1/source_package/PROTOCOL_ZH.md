# 固定新 F → NDU → R 源码协议

状态：source-only；作者仅做文件/身份/AST/compile 检查，候选函数、模型、codec、native、目标、FD、区间运算均未运行。root 独占实际 normal 和 Git ref。

## 固定阶段

1. 两行 02、03 各一次原 desktop F，全部四模态，实际共享 W 原字相等；两行都用新 F，禁止用旧 embedding 补一行。实际 F normal、完整 archive/readback 和 source 在 root 准入中绑定。
2. 单次本包 `source/run_point_once.py`：读取八个原 observed 文件、同一个原 58-array checkpoint；完整读取两份 F 的全部 typed originals；一次真实 N2 forward；封存新 18 bundles/72 payload；然后读三个旧曝光导出并实际硬评分；一次 J+四 H objective；同一图一次五列 reverse；生成十份原 ep_boundary cotangent ticket。
3. 十个独立原 desktop R。每个 row/column 独立 cwd、normal key、输出目录。可按两列 J partial 先完成，再八列 H partial；每次只消费它自己的新 seed，保持同 W、同 F 点和原 replay 逐字门。NDU 不替 root 启动这些任务。
4. 新保存值函数 `eg_replay_sum.aggregate_column` 每列完整核两份 R 原件后相加共享 W partial。该函数须在 root 的独立 bounded normal 和 durable retainer 下调用；本包没有伪造此阶段的实际 normal/输出。所有 J/H 数值、R 词和失败原件保留。

本版不调用 proposal、不更新 generator/controller/W、不比较 trial，不运行 FD。硬词条件导数的边界见 THEORY；后续训练不能用本阶段标签代替 changing-generator hard closure。

## 不可省略的输入

- 原 observed 两行×四文件，全部 bytes/SHA 与旧公开 binding、observed manifest、embedding 元数据对应；实际 packet identity 必须为固定两行。
- 原 `CHECKPOINT_WORDS.npz` 7,039,982 B / `558bf5238b608f08e05fbf2aba05b0c12e6e8a516c5622c41e4d7bba9ed85bd7`。58 个完整数组均按原 metadata 核 raw words；只允许真实路径迁移。
- 当前实际候选 desktop provider science MF `1fbd42eaedb4e8a6ecb3a612c021a7eecc403b63976d84b421369cec566c48b1`，两个完整 F store/report/journal；每个 F ticket 与该实际 whole MF 一致。旧 Colab 环境不能替代它。
- 原三曝光 export 的固定身份见 `metadata/EXPOSED_EXPORTS.json`。这些 body 只在新 72 门之后读取；metadata 路径绑定可先读。它们不是新七视频目标。
- 当前 Python/NumPy/module 原件、实际 native binary/build/六命令兼容结果以及 source/资源/root origin review。模板中未知项为 null、默认不准入，不能把旧成功 normal 粘成当前资格。

## 固定返回账

| 段 | 唯一固定次数 |
|---|---:|
| 外部 F：processor / model_forward / pooling | 各 8（两行各 4） |
| 新 public Recorder | 18（8 read + 2 admit + 8 内部 decode） |
| 新统一 checkpoint Recorder | 63（1 read + 1 members + 58 arrays + 3 restore） |
| 完整实际 N2 forward / row | 1 / 2 |
| root input / initial / common actuator | 2 / 2 / 8 |
| active child / candidate / physical tick | 16 / 16 / 256 |
| readout-head pair / actor-feature / event-law | 18 / 16 / 16 |
| critic / policy / terminal provider | 2 / 2 / 18 |
| CE cell / 原 raw 或 zero CE / event-log row | 47 / 94 / 8 |
| 五列 active-context / candidate raw PB / child readout PB | 16 / 80 / 80 |
| common candidate PB / root readout PB / physical trace PB | 40 / 10 / 80 |
| initial / input / critic / event-law PB | 10 / 10 / 10 / 40 |
| native HELLO / LIN / VJP / QUIT | 1 / 8 / 8 / 1 |
| 完整 native callbacks | 71 = 36 wire + 3 lifecycle + 16 scalar + 16 reverse |
| hard bundles / hard rewards / serialize / decode / visible | 18 / 18 / 72 / 152 / 144 |
| 新目标释放 / 旧 export body read | 1 / 3 |
| 外部 R：Linear / pooling / 共享 W VJP | 40 / 40 / 10 |
| 本包 proposal / FD / optimizer / foundation 调用 | 均 0 |

源内 `eg_contract.counts()` 在各完整原返回 ACK 后核上述 NDU 账。Codec 的 152 decode 包含 public 的八次。元数据读回、来源 hash 和后续 R 原件读取另计，不伪装成模型调用，也不按次数冒称独立科学实验。

## NDU 单次 normal 与保全

完整入口：

```text
<actual-python> source/run_point_once.py --root <physical-source-root> --source-sha <whole-MF-SHA> --binding <actual-absolute-binding.json> --binding-sha <whole-binding-SHA> --output <new-absolute-output>
```

入口显式 bootstrap source，允许 root 采用 `-I`。normal key 固定 `ndu-encoder-gc-same-point-29c21622-v1r1`。实际 binding 的 root review 另存，`input_identity` 仅排除 review 描述符，既有输入和实际 source 仍全绑定；不包含前瞻 archive SHA。全局首跑声明为 null，须对该 key 的已知尝试诚实对账。

本 NDU normal 保留原 GH 资源上限：一 CPU，AS 3 GiB，CPU soft/hard 4200/4500 秒，work 3600 秒、close 900 秒、absolute total 4500 秒，父 normal 4800 秒。free disk 门 64 GiB。数值子进程原 20/25 秒 CPU、128 MiB AS、每命令/累积 I/O 门不变。F/R 仍是作者 desktop 自己的固定 CPU1380/16GiBAS/96MiBartifact profile，不能塞入 public600，也不能借 NDU 上限取消 provider 门。

所有返回继续原 GH/GC lossless Store：完整 alias/stencil/dense 表示、每返回原 ACK、全原件读回；不得只留梯度摘要。保留旧 evidence/raw/archive 上限 24/23/25 GiB、16,384 entries、200,000 files、单文件 64 MiB、每图原节点/池边界；附加侧元数据最多 128 件/128 MiB。归档 STORED，全成员 SHA/CRC/EOF 回读。这里没有用压缩率或实际较小结果推断资源足够。

两个 F readback 顺序进行，第一份导出的 H/hidden/mask 树校完即释放，原 F journal 不删；只长期保留新 embedding、票据和共同 W 原词比较所需数据。共享 W 每个 F32 梯度最多 `768×2048×4=6,291,456` 字节，F64 和最多 12,582,912 字节。这是数组字节上界，不是 Python/Torch/RSS 上界，NDU hard AS 和 root 现场准入仍必要。

唯一绝对关闭截止为 `min(entry+4500, work_end_or_timeout+900)`；工作 handler 先安装 `_exit(124)` 再抛错。source-after、archive、receipt、stdout flush 共用这一截止，不取消闹钟或另获时间。硬 CPU、deadline、OOM、存储失败只保证此前已 ACK 的 durable 前缀，不承诺事后补成完整档。所有失败保留，禁止自动重试或更改矩阵。

## 实际结论的限制

内部 passed、全部十个 seed 和求和库源码不等于十次 R 已实际完成。实际 F/NDU/R 的 normal、完整流、source-before/after、archive 和外部 origin admission 由 root 另行取得；未取得者明确缺失。其后若进行训练，仍须同一规范目标/费用与实际 hard endpoint 接受规则，不能把本条件导数当作质量改善、全 encoder 训练或全局最优证明。

### Desktop 准备来源边界

原 V1 `cd801f74…` 的准备已由 root 报告网络失败，0模型，不作为真实 F 来源。完整 V1 仍原字保留在 `dependencies/projection_desktop_v1`。当前 V2 复制在 `dependencies/projection_desktop`。运行时 whole MF 从实际 F 和绑定共同取得；七算法/九 helper/环境薄边界/entry 严格同字，实际完整 provider source、controls、环境、normal 和输入仍必须 root 独立准入，不因数学相同自动通过。

### V1R1：独立 worker 先决来源修复

旧same_point_v1全部原件与MF保留于provenance/same_point_v1。实际GC数学、F/R算法、8 LIN/8 VJP主链、费用、计数及资源原字不改。新NDU namespace是ndu-encoder-gc-same-point-29c21622-v1r1，与旧未执行版本分离。

旧包的可选eg_worker_check.py不由NDU入口调用，但仍含被真实wire拒绝的非归一RowB。此处逐字采用独立worker V1R2的合法dyadic RowB及预调用域检查；仅这个未调用辅助函数有数学输入变化。真实兼容前置由独立ndu_native_worker_six_v1r2完成，source、旧失败历史与新实际结果由root分别准入；本包不调用它，不将源码审阅填作passed。

WIRE_DOMAIN_ADMISSION_ZH.md与原审计说明8个实际LINEARIZE均经过原adapter有限p/child盒与q补权门；8个VJP仅消费同一次issued primal。源级包含关系不是未来输入数值或全IEEE已通过。
