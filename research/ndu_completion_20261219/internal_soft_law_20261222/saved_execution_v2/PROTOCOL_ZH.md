# Saved-law consumer v2：严格 capture 清单接合修复

## 结论与固定范围

本后继仅修复实际 v1 的 whole_original_thirty_payload_map 准入错误，并使用新的 source、output、AUTH 路径和 idempotency key。原 v1 源码、H1、RESULT、MANIFEST 原样保留。v1 在数值 before-snapshot、8 例和 3234 行之前失败；这些新工作尚未运行。

原 capture SOURCE_FREEZE.files 恰为 30 payload；原 SOURCE_MANIFEST.files 恰为同 30 payload 加唯一 SOURCE_FREEZE.json。修订先核两个完整原文件的 bytes/SHA/schema/root，再要求 manifest 名集合严格等于 payload 集合加该唯一名字、31/30 数量正确、freeze 不在 payload 内、manifest 的 freeze bytes/SHA 等于已固定 freeze pin，以及全部 30 payload bytes/SHA 相等。返回原 30 项，既不把 freeze 当 Python/source payload，也不允许任意额外成员。

## 静态接合证据

ADMISSION_FIELD_AUDIT.json 记录完整读取的 v1 失败 RESULT 115568 B、18 例资格 RESULT 3609635 B、capture RESULT 3892945 B。分片与整文件 SHA 全部相同；原始字节保留，未通过 JS 数值重写纳秒 metadata。

共 40 个命名比较包括原 schemas/root、31→30 投影、资格 18 名称与零模型费用、source/input 首末 pins、capture 51 批费用、3 组 18 参数与 3 buffer、12 序列化输出、42 snapshot 成员及完整 capture profile。已知旧集合比较应为 false，其余预期均匹配。另有 8 个小型 JSON 集合/身份反例的独立结构核对；它们是源码审阅证据，不是新 H 资格，也未运行 candidate Python。

## 不变工作

27 个 native 文件、其中 17 个 Python，与 v1 完全同字；两个 Python 差分为 4 hunks、+12/−7。数学核、原8例、CASE 名单、same-live-rows callback、量化器、两个 folds、全部数值与路径费用门不变。原18资格只消费回执，不重跑。完整源依赖和18个原输入仍首末读取；不新增历史失败原件到 runtime 输入集合。

每次新请求仍先完整准入，再作数据准备、数值 before-snapshot、新8例、一次3234行和两个固定fold。首次失败保持余项 not_run、已付费前缀、完整 RESULT 与尽力 FINALIZATION_FAILED。最终成功仍要求全部源/输入相等、after-snapshot 完成、输出完整读回和全部阶段完成。

## 固定执行合同

- source：/home/qian-qi/.cache/ndu-internal-soft-law-282018167c22-v1/saved_execution_source_v2
- output：/home/qian-qi/.cache/ndu-internal-soft-law-282018167c22-v1/saved_law_run_v2
- AUTH：/home/qian-qi/.cache/ndu-internal-soft-law-282018167c22-v1/AUTH_saved_law_v2.json
- request key：ndu-internal-soft-law-saved-fold-282018167c22-v2
- H/work/final：900/720/840 秒；内存 2 GiB；CPU 200。
- native：32 件、416824 B；source 本次增 1805 B，首末 named 预约上界增 3610 B 至 60293524 B。
- 原 named 192 opens/192 MiB、loaded-runtime 2 GiB 与分片门、输出32 MiB/LAW16 MiB/RESULT6 MiB全部保持。

AUTH 的两个 review 布尔值和 source_publication 仍由 Root 在实际审核/发布后填写；新 H、8 例、3234 行结果均为 null。原 source schema/结果 schema v1 表示格式不变，source_revision 明确为 2。

## 交付与物化

MATERIALIZATION_MAP.json 给出完整32项及严格目的路径。后继 saved_source_prepare_v2 仅把这些原 UTF8 文本按固定 bundle 创建到新 source 目录；不 parse/import/exec candidate，不接模型。原首次 saved_source_prepare_v1 及任何失败目录均不覆盖。

本后继没有 H、宿主写入、ref 写入、模型/AD、LP、旧资格重放或新随机抽样。保存表/概率量化结果与真实物理执行、完整费用、未闭合的 decoder 接线继续分列。
