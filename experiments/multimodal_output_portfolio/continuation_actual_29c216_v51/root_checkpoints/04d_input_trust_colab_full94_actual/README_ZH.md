# V51 checkpoint04d：输入信任更新、原盒上界与 FULL94 实际进度

**最新状态：FULL94 独立 saved reader 已终态 `failed / exit 1`，总体尚未准入。** 唯一已报告关闭错误位于 `source_after`：`Already imported incompatible module n4_fraction`。内部返回已完成 124,110 个原归档成员、73 个保存仓、72 个节点 lane 的 typed／保存关系检查；该内部 `passed=true` 不能覆盖正常进程和最终 receipt 的 `passed=false`。此次失败不是 deadline，也不是新科学计算失败。

本追加候选在原 checkpoint04d prepare 快照之后增加上述真实失败。原 17 件候选的内容字节全部保留；其中原 README、FILE_MANIFEST、MEMBER_INDEX、PUBLICATION_STAGES 移到 `prepare_originals/`，其余 13 件保持原相对路径。历史 README 中“reader 尚未纳入”的文字仅表示原快照时点，以本入口和 `full94_reader_failed/SUMMARY.json` 的后续终态为准。原 prepare 目录未修改。

## 当前已证实与尚未闭合

| 链条 | 本次证据支持的状态 | 不能据此主张 |
|---|---|---|
| e668 两候选输入信任更新 | 实际接受一次有限共享 W 更新，1/512 候选的完整 J 词严格增加；四 H 全部报告 | 四 H 全部不降、全模型训练完成或外部已采纳 |
| 11826 独立 saved reader | 实际完整读回三 scope，正常退出；0 新科学调用 | 后继 continuation producer／reader 已实际通过 |
| b370 原盒紧界 | Colab 实际计算、collect 与 owned release 完成；机器上界仍 `BOUND_INCONCLUSIVE` | 原四槽已被无条件证明不能改善，或支持扩张已被证明必要 |
| FULL94 data V2 producer | 原 producer 正常完成，报告 `ACCEPT_LOCAL`；共享 W 不变，只是该新 profile 的 94 个文本 bias 更新 | 与 e668 跨目标比较，或其独立 reader 已最终准入 |
| FULL94 独立 reader | 内部完整归档与 typed 检查返回 true；最终 source-after 身份冲突，normal exit 1 | 以内部 true 抹去整体失败，或以失败推断原数值质量被否决 |
| 4e76／aa2e 后继 | 源码已冻结；安装或前驱 metadata 成功不等于新科学调用成功 | 把旧 e668／11826 的成功转记为新 continuation 的实际成功 |

完整原始结果、公式解释及历史失败见 [原 prepare README](prepare_originals/README_ZH.md)。本入口不改变冻结目标、费用、接受标准、实际数字或原工具封套。`SOURCE_ONLY_FOLLOWUPS.json` 的“source-only”限定的是新科学仍未执行，并不否认独立安装或前驱 metadata 已完成。

## 新失败的完整小原件

`full94_reader_failed/SELECTED_ORIGINALS.zip` 包含七个原字文件：原 request/start 封套、终态 status、完整 logs、三件文件的原 read 封套，以及完整 RESULT、FULL_READBACK_RETURN、最终 RECEIPT。每个封套保持原始 UTF-8 字节及内部 u64，不格式化或重构。

`full94_reader_failed/SUMMARY.json` 记录全部成员大小、SHA256、Git blob 身份及实际关系。正常进程为 `1a2c0612b1f-49c7-12500`：work 606.909231373982 秒，whole 636.7175535999995 秒；stdout 3028 字节、stderr 0，输出完整且持久，非 timeout，0 新科学调用。最终记录包含 114,396 个保存关系检查及一个 `source_after` 错误。

producer 原完整档为 334,383,622 字节／124,110 成员，SHA256 `540a5e092aff6c38b0f785cf7422b7513fda714485950385ec6efb64e808a0bb`。reader 自证档为 40,415,036 字节／16 成员，SHA256 `3ca52370908337a577d1a80260aeed4640a1d302f5ee52ef99d85941920b8fdd`。这里仅保全指定小原件及其声明的完整档身份，没有下载这些大档，不能声称本候选构建器另行读过它们。

## 导航与发布条件

- `FILE_MANIFEST.json`：本追加候选的精确路径、内容 pin、原 17 件映射；不自我包含。
- `PUBLICATION_STAGES.json`：全部新路径的分阶段清单，每阶段新增文本不超过 489 行。
- `prepare_originals/MEMBER_INDEX.json`：原五组 91 个选中原件的完整索引，范围保持原样。
- `e668/`、`reader11826/`、`colab_b370/`、`full94_dataV2/`：原实际正文及完整小原件 ZIP。
- `pending_runtime_boundary/`：原安装 effect_unknown 和三 scope 账目失败原件，仍保留。
- `SOURCE_ONLY_FOLLOWUPS.json`：后继源码身份，原文件逐字不改。

下一实际动作是独立版本修复 FULL94 reader 的 source-after 身份冲突，并依旧保留原失败；修复源码或安装本身不算 reader 通过。本包不预填修复结果。

本候选作者执行范围仅本地原件读取、JSON／SHA／CRC／EOF／元数据一致性及打包；H、reader、模型、native、codec、目标计算和 Git tree／commit／ref 写入均为 0。发布前由 root 刷新并核对实际 branch parent，采用原既定 lease 流程；本包没有修改任何已发布路径。
