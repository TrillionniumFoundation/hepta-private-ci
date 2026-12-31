# 原失败实验的唯一最小续算 v2

## 身份与范围

原 LOCAL 实验保持失败：原 ZIP SHA 为 `1e0289ae3fcc37076d7d4f05619d53d0809fc1af777e9279f7aada00f9b806ba`，原 wrapper elapsed 为 240.11971519999497 秒。原 main return code 字段缺省，不冒认成功或显式 null。外部 wrapper exit 1 仅作为先前保留总结记录；原 outer receipt 正文字节未恢复。内部 timeout 有原字证据，二者分开记录。

原 30 项源码、SOURCE_FREEZE、6 项字段资产和所有输入按原 RECOVERY_INPUTS 校验。29 项科学内容不变，旧 execute 也原字保留。恢复阶段会话目录被清理，未派发 v1 的四源及 owner 正文字节失联，保留其最后观测 SHA。v2 是明确的新适配器身份，不冒称恢复了 v1 正文。

仅补原 g5/double_switch 的 pair 96..127，mirror +1、-1，共 64 条。种子使用原 SEED_SCHEDULE，无新 namespace、候选或训练。直接调用原 run.predict、tasks.episode、known_process_score 与 contract.summarize，每条 history 在原 predict 中重新建立 ObservationBank。

## 前缀、门槛和原 checker

1472 行前缀为 6,549,448 字节，SHA `a8295272853f7eb65e5e97c36f4485f9e4d6a09279ccd8c0321a2da7bcbc2cfd`。选择只依据完整 mirror pair。使用 stream.write(prefix) 原字写入新 gzip，最终解压前缀须完全一致；后缀须等于单独 SUFFIX_64.jsonl。

原前五家族 summaries 原值复用，仅完整第六家族调用原 summarize 一次。12 门不变：两静态家族净修复至少 13/256，四动态家族至少 -5/256。已记录 high-hazard 两个失败门保留。

固定首行 features、joint 和原 cold_score_names 的 16 项 scores 恢复 COLD_EXPECTED，core_calls=130。原 COLD_INPUTS.npy 不变。独立 leaf 进程真实运行原 run cold 入口，再独立 leaf 运行原 verify，绝不修改 checker。

## 逻辑和实际分别计账

ACTUAL_EXECUTION.json、MAIN_ACTUAL.json、每阶段 intent/result 是新物理执行账。unique_panel/RESULTS.json 明确标记 LOGICAL_UNIQUE_PANEL_PROJECTION_NOT_PHYSICAL_EXECUTION_RECEIPT，唯一面板计数只供原 checker 使用。投影计时为 null，不代表原失败实验已完成。原 checker 要求的 cold_stage_pending=true 只保留兼容字段，真实 cold 状态由新 owner 单独记录。

64 条 main 实际 Core 12,544，cold 130，新增 12,674。原失败实际区间 [239,556,239,752]，完成后累计 [252,230,252,426]；唯一面板 252,034 单列。新增浮点 bank 6,208、hypothesis 74,496。checker 实际有 1536 次确定性生成器重放、1536 条整数参考与 6 次 bootstrap，不能记 RNG/生成器调用 0。没有冻结计划之外的新独立种子。

## 唯一派发、预算和清理

launcher 使用固定 execution ID，以独占目录和 O_EXCL intent 防重复；flush、fsync、读回后重新计算外层绝对期限的剩余时间，用它构成实际 GNU timeout 命令并 exec。实际命令随环境传入 owner 回执。owner 自入口到打包和终态 fsync 保持绝对期限保护，再核终态 deadline。科学 owner 和 sequential leaf 继承同一 payload PGID，不另开 session；科学 leaf 不生成子进程。Popen 注册期间阻塞 stop signals，取得句柄并建立 finally 清理后恢复信号。

main+cold 最多 60 秒、checker 最多 59 秒、新科学阶段最多 119 秒，原加新最多 360 秒。前两阶段共用绝对 monotonic deadline。每段 intent fsync、spawn、import 都计入；Popen 返回后重新算 wait 剩余时间。checker 同时受自己的 59 秒和新增总 119 秒约束。返回后分别重核两个阶段及总量。

单 CPU，BLAS 单线程；owner 地址空间 64 MiB、同时最多一名 960 MiB worker，总应用上限 1 GiB。外层 170 秒，证据 ZIP 最多 32 MiB。失败时终止并 reap leaf，保留部分输出，不重派。生产写入 0。

## 冻结与独审

prepare 只用 stdlib 核字节/元数据，不 import 科学代码或生成观测。先冻结源码、原数据和环境，再取得独立 review_pass 及 freeze SHA。launcher/owner 均复核；最终分别报告执行完成、数值资格、12 门统计和生产采用。
