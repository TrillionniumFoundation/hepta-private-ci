# P v11 PyAV 19.1 最小兼容修复独审

结论：PASS_STATIC_FOR_ROOT_SINGLE_NEW_P。本增量没有剩余静态阻断；没有执行候选，不能据此声明新 P、E 或四模态业务已成功。

## 实际绑定与阅读范围

- 最终 DELIVERY：3c109f5b8e3b303173164a759a94c2292b531459。
- media：4cb5612adcb230f6de51143502be0525395e6af1，264 行 / 14,653 B。
- closure：eb64b5551820aa2f75b2cd2e0e02f98cc16d02e2，7,102 B；shim：f6d21fb5fef8b0213dd7828c26c5f120c57f41dd，158 行 / 8,570 B。
- P PROCESS：03ab331dc606c4ccac8556f0dd8a27183519b464；协议 d436d9f7d4b7638e4818e0006afdc57132dc2955 全文 50 行。
- 完整读取新 media、shim、协议、P/E 参数和 closure；17 个包原件独立核 bytes/SHA/Git，11 个 CREATE 原字载荷共 139,887 B 与目标路径/清单匹配。
- 两份 PyAV 官方源分别 166/75 行全文：c08a843755052d438c1636b81d3bdb02add0e6d8 与 f35f6444ee68ceab39ead26357e1abd305b7b32c；另从 PyAV-Org/PyAV 固定 commit 91ae9870e771b8c37e5bd101d3b6852cf4dc8283 正常取回两路径，逐字与私有保全原件相同。

## 因果与唯一语义差分

实读原正常 status 4a3867790ccd105a8b96da52d9061f97d3cd7caf 和完整 result a855bb7bd0f3ea9e2800eecd518772f35d42c9af：failed/exit1，非 timeout，实际 PyAV19.1；首上下文记录 side_data 时 Type 没有 type 属性。没有完整 decoded context，不等于未做 FFmpeg 解码或前置全视频哈希。原失败、成本与前缀保留。

固定官方实现明确 Mapping 按 Type 键迭代，values 经 __getitem__ 返回 SideData，而 SideData.type 存在。因此唯一 `chosen.side_data`→`chosen.side_data.values()` 修复匹配原失败。Mapping 可能按 type 合并重复位置条目，合同已限定映射值，未声称枚举全部底层位置。

旧 media474b→新4cb 的单替换正逆逐字相同，只有 +9 B；audio 没有第二处同类访问。PTS/duration、五查询、中心像素索引、线性音频插值、32767 量化、损坏/codec/阈值等原字不动。不增 fallback、catch、安装或跳过元数据。

## 路径、身份与限额

旧 shim6435→新f6d 仅 BASE/SELF/CLOSURE 三常量，正逆逐字恢复。固定 ASM10 输入目录、P d803、E07ba、support596b、codec7f2 及七 transport 元组与旧 closure 全同；closure11项字段变更完整重放一致，无隐藏第十二项。

P 正常请求保持原 executable/cwd/env/600s/4GiB/CPU100/nice5；stdin 原字= P_BINDING，argv 两 SHA 分别对应新 shim/binding，路径为新 v11；same-PID affinity→exec 与576秒扣时逻辑原字不改。未将旧任务/输出路径覆盖或借作新结果。

原445路径读集 + media9B + closure1820B = 5,730,161 B，小于8MiB；这是基于同分支的静态差量，不是本次实际 receipt，也不替代重复IO/RSS/FFmpeg内部先分配的内存风险。输出4MiB/152、E8MiB/295均保持。

closure 的既往环境事实由完整正常 status ac69f0d6 与 receipt4ae898 支持：restored=true、39包、science/model import=false。它不是未来不可变租约；未重新独立验全部安装叶或媒体。E MemoryMax、P result/manifest和stdin仍null，不可派发；训练旧媒体针也不自动升级。

## 核验范围

独立 `TEXT_CHECKS` 为 90 项纯文本/JSON/hash谓词，全通过：114487c836b10c9480e413d1b370b31f5ac5d52b。这不是作者216项的重命名，也不是候选或科学执行。
本次 0 AST/import/运行/模型/解码/H/ref；所有新增产物只作 Git blob，未声称本地保存。ROOT 独占最终资源准入、一次新 P 派发、真实原件收件与后续 E 决策。
