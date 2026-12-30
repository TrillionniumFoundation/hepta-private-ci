# 原 340-bit 四模态 law：最小私有 Colab CPU600 载体

这是独立新 namespace `ndu-four-modal-law-colab-29c21622-v1`，不改 39dc 原数学、checker、旧 225、ROG 源或任何实际结果。所有 allocation、functional、collect、saved actual 均为 null；没有分配云、调用候选、模型、HIA 或 H。

## 为什么不能直接派发旧 225 normal

旧 225 载体明确绑定其 task、作者 MF、私有文件列表、两概率/四原子结果 schema、分片计数及其独立 reader。仅换输入文件会被这些来源门拒绝，也不能把 225 的实际资格改名为 340。本包保留旧 source/protocol 原件并给完整五路径差分，独立接入原 340 七件文件。

原 340 checker 在每例写入前限制 `line<=32768`，总数至多 114，总流 `<=3,735,552 B`。单个 `ZIP_STORED` 加完整 descriptor 的严格额外帽为 5,120 B，故最大 `3,740,672 B<4 MiB`。此数直接满足现有 CPU600 的 FSIZE 与 work-file 限制，**无需 sharded checker 或任何数学/输出顺序改写**。只在原调用返回/失败后复制完整原字至一个 collect artifact。

## 原源和新接线

作者 MF 是 `39dc0208ec7db964b9ae900bc1b5dd6ed64642dcb06af51006abce7e8a20f467`；原 `four_modal_law.py` SHA 为 `50b2ac1171f4e9f2ab2df3126ba889e9c85776c77074c84b60f5585975061e93`，原 `check_four_modal_law.py` SHA 为 `e4403c05470232f5d2cdeb2a220c3f597d951b359ae5bc0e4a745b5724d2fd08`。七件 reference 全文在 `provenance/reference/`，全部保持原字。

- `COLAB_ENTRY.py` 验真实 private attestation、process receipt、源/根 review，再只调用原 checker.run 一次。它使用两个原模块的实际路径，不导入 host carrier。
- `source/jc_budget.py` 保留旧截止结构，只有 profile schema 改名；`jc_io.py` 与旧 225 同字。
- `source/jc_export.py` 保存整个 cases 流与完整原输出 descriptor。失败时保存实际观察到的全部字节，包括可能未完成的最后一行，并明确 `complete=false`；不存在的原文件不冒充空成功。
- `controls/MAKE_PRIVATE.py` 全源读回后创建私有清单，11 件含根 review。只生成 metadata，不触发 plan/execute。
- `saved/READ_COLLECTED.py` 完整读 9 个 artifact、全 ZIP 本地/中央目录与 SHA/CRC/EOF、平台身份、source before/after、原结果和全部案例；原 normal/status/collect/owned-release 的根准入仍单列，不能用 child 自报替代。
- `saved/jc_saved_moments.py` 从已冻结 host340 保存消费者精确提取 7 个函数，函数 AST 原样，使用全 16 中心矩和 4×16 导数矩唯一性，不重算原概率多项式或有限差分。

旧 225 与 host340 的完整 source ZIP、被复用的原文/完整差分均保留。协议源码为已有保存原件，未新读取现网；来源 pin 在 `data/PROTOCOL_SOURCE_PINS.json`。根实际 plan 必须继续接受明确 CPU600 profile 和 private protocol；若现网不同，拒绝，不注册或绕过。

## 资源和输出

| 层 | 明确合同 |
|---|---|
| 现有私有平台 | `private-ml-cpu600-as16g-art96m-v1`，600s，AS16GiB，CPU550/560，FSIZE4MiB，单 CPU，nice15 |
| 新 functional child | 原调用 120s；outer work180、close≤60、absolute240；AS256MiB，CPU180/210；同一 CPU/nice |
| 私有输入 | 10 个固定原字 + ROOT_REVIEW；共 11 件，逐件≤128KiB，总量严格低于原 8MiB/16件帽 |
| collect | 7 个自有 + 2 个平台 artifact；完整最大 6,755,328 B，实际 collect cap16MiB；平台原帽96MiB不变 |
| 保存消费者 | host saved-only；work60+close15/absolute75，CPU60/75，AS256MiB，FSIZE32MiB，仅保存其已读原件档；normal90s/512MiB |

9 个固定产物为 `CASES_ORIGINAL.zip`、`CASE_INDEX.json`、`FUNCTIONAL_RETURN.json`、`CARRIER_SOURCE_BEFORE.json`、`CARRIER_SOURCE_AFTER.json`、`PARENT_EVIDENCE.zip`、`EXECUTION_STATE.json` 和两平台 JSON。保存消费者另产 `READ_ORIGINALS.zip` 与 RESULT，保留所有完整已读文件及原绝对 locator，失败不作 full 资格；硬关闭只保证此前已 fsync 的前缀。

有限结果只涉及 114 个固定输入、原 340-bit law/导数/CDF 边界。无新随机数、频率实验、模型/codec、训练、物理 transition 或 HIA。每个正常请求独立且有幂等 key；没有自动重试或借用未知 runtime。

## 真正完成的资格还需要什么

根先审源及当前可用协议，再填写四个根 flags；source install、metadata、plan、owned execute、collect 和 saved 均须有实际原件。账户的一次 ready/0-active 观测不能预填 owned 分配成功。根应保持原 request-id 调和，只有可证本任务拥有的 runtime 才由官方流程释放。旧 ROG 仅源码安装不算本新任务的 scientific actual。

本地作者步骤仅复制原字、AST/差分/ZIP 元数据核验和源码封存。原 checker、saved moments 及本载体均未 import 或执行。完整 `ROOT_SEQUENCE_ZH.md` 与 delivery 六份 normal 给出根的操作边界。
