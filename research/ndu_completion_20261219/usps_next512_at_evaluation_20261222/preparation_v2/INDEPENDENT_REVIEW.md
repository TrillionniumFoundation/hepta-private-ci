# USPS next512 preparation v2 — 独立限定源码审阅

## 结论与范围

最终候选索引 f026fd237e530ac484f7cc2478601d3628df08cc。本次只读审阅三新 Python 核、必要原父/原转换器/选择器/运行库，以及 v2 的 freeze、manifest、map、AUTH、request 和来源接线。28 个不同 Git 对象，共 301397 B，均完整读取并在收尾全文复读相等。没有执行 Python、AST、模型、八项资格、H、宿主写入或 ref 写入。

v1 中发现一项确定失败收尾缺陷 F1；v2 的唯一语义修改已关闭该源码缺口。在上述范围内，未见另一项确定的正常路径阻断。这不是八项资格通过、实际数据准备完成、完整历史重新核验或独立 holdout 认证。

## F1：原 checkpoint 失败被收尾 KeyError 覆盖 — v2 已修复

v1 run_prepare_next512.py 在 fixed_next512 返回 complete 后、archive() 初始化 archive_work 前调用 checkpoint()。该处超时会进入原 except 并保存首错；随后 stage_complete 直接取空字典的 archive_work["NPZ_complete"]，在最终 RESULT 写入 try 之外抛出 KeyError，覆盖原首错并阻断结果持久化。

v2 blob f7c995779698ce42a58a813b7b58f4297fc22823 将该取值改为 .get("NPZ_complete")。未启动归档时结果不是 True，后续 cleanup_errors 取值由 and 短路，原首错留给既有 RESULT/失败收尾。FINALIZATION_FIX.patch 5586366729464784eab338bae6f960bd54aa0fdc 四 hunk、+5/−5 已独立逐字正反重构；其中仅上述一处语义修改，其余为 source/output/AUTH v2 与 revision 标识。v1 原件不变；没有实际故障注入或执行资格。

## 原父与数据语义

- 原 run_at_profile.py 到准备入口：7 hunk、+105/−173；原 cases 到新 cases：3 hunk、+13/−4。两段按原 patch 的单个空行分隔后，逐字等于 EXACT_PARENT.patch。合计 10 hunk、+118/−177。
- checked() 和 put() 与已读父函数逐字相同。archive() 函数体和语句逐字相同，只在下一个顶层函数之前多一个空行；四数组 LAYOUTS、ZIP_STORED、NPY v1、小端 F64/I64、C-order 和完整读回保留。
- 原 usps_train_inputs.py 完整解码 7291 行；固定选择原行 [512,1024)，IDs 4000512..4001023。选择器核原前 512 数组身份、完整有序 ID、已知暴露三个字节域及块内冲突；冲突拒绝整个块，无替代样本。label 仅做合法值检查，不控制行选择。
- 八项具名资格仍为两返回、六指定拒绝；新增 observe/checkpoint 保存逐例部分工作，不调用模型。已读源覆盖 fixed_second_block、old_prefix_mismatch、raw_order_mismatch、public_duplicate_old_prefix、target_duplicate_inside_block、known_raw_duplicate、labels_do_not_select_rows、wrong_endianness。
- 八个历史输入 pin 与 EVALUATION_INPUTS.actual 的冻结投影相接；actual_H 使用原严格八字段闭合检查。本轮没有重新读取八个宿主数据原件或重放 acquisition/exposure/cohort H，原历史暴露不因下一块名字而消除。

## NumPy epoch 与预算

NumPyEpoch 只替换已加载模块集合要求：必须有 NumPy、不得有 Torch，仍逐项调用原 _module。原 14 critical + 两 current 系统库 + 两 defining source preflight、maps 路径准入、Reader 的读/条目上限及前后严格比较保留。它不声称实际加载 Torch，也没有移除未知映射或额外路径拒绝。

17 个 native 文件共 181650 B；15 payload 共 176024 B。freeze、manifest、map、源码根、输出根、AUTH 和 request 的 v2 路径/pin 逐项一致。八个原输入合计 9165427 B；两遍原字节读在原 32 MiB 普通输入帽内，另有固定源码和 AUTH 开销。时间 300/240/280 秒、512 MiB/CPU100、原 reader/epoch 上限未改。正常输出文件帽合计 7283590 B，低于保留 1 MiB 失败空间后的 7 MiB；加失败保留为 8332166 B，小于 8 MiB。没有新 forward、反向、训练、随机、exp 或 log。

## 必须保留的未决项

实际八案、当前运行库 preflight、原字节准入、数据转换/去重、归档写入及 H 完整收尾仍须 Root 的一次实际执行。即使执行成功，也只得到该固定已知来源/已知精确去重合同，不证明私人历史暴露完整或语义独立 holdout。AUTH 的实际审阅/发布/执行槽保持待填。
