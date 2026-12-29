# 已保存 J-priority 两端点的三角归因：有界一次入口

本包只消费 ce498 原角程序产生的 baseline、trial_control_baseline_hard、trial_actual 三个完整结果。原 `source/interval_split.py` 8955 字节、SHA256 `cac92accd9cf7355a56f4e737f114ef5e9a4cedd3ad5f20195664a3a374b34e3` 逐字继承；一次调用 `analyse` 返回 J_raw、H_T、H_I、H_A、H_V 的严格有理 A/B/C 包络。作者只做源码、AST 和文件身份核对，没有调用这个函数，也没有重新运行任何角、模型、目标、native、codec 或梯度。

## 1. 输入与信任边界

固定旧 PROJECT 为 19195 字节 / `8b689c5e92b2f0815432e1d53b4044382820de75747bc4db8b609390677c87cc`，TRIAL 为 8548 字节 / `ce9fe5f49eff5f92d87be2e555a31d187211069e633f6fc15c9dc7f004f60fc6`。两者完整原件随源携带，不以投影值代替。这里只分析已保存的 J-priority 一个实际 W 变化，不把三个角说成三个新模型端点，也不扩成其他臂的归因。

每角提供完整 request、START、终态 STATUS、offset=0 到 EOF 的 LOGS、外部 RECEIPT、PROCESS、138 行 RECORD_INDEX 及 `run/records/137.original`。三个结果须分别被最后一条 `corner.result` 的字节数与 SHA 钉住。normal 的 job.id、源入口、ce498 MF、两 literal SHA、共同 origin SHA、目录、资源及成功/完整/耐久终态全部相连。已观察 CPU-only preexec 的一行 JSON 完整保留并精确分类；只允许这一明确前缀，其后 stdout 须逐字等于外部 receipt，stderr 须为空。

另外提供两 literal 全文和同一 ORIGIN_REVIEW 全文。ROOT_REVIEW 默认六项 false，必须由根线程依据真实原件填写；它同时钉本包 MF、整个 BINDING 原字 SHA、三个真实 job、完整 archive descriptor、normal/receipt/process/index/result pins 和 1–4 件完整归档审阅证据原件。未来占位值、其他 profile 的 PASS 或未绑定的 true 不能替代。

30 秒入口不重新遍历三个大数学归档。根线程须先完成其完整 SHA/CRC/EOF、成员全集、独立文件同字及 SOURCE_BEFORE/AFTER 原 ce498 闭包审阅。本包保存审阅证据和根的明确签认，并直接核小原件关系；这是公开的 caller 信任边界，不冒称本入口重做全部数学 trace 或大档读回。

ce498 原 SOURCE_ORIGINALS.zip 与 MF 随本包保留。运行完整读所有成员并逐 SHA/CRC/EOF 对应原 MF，核本 core 与原成员同字。不会加载 ce498 的模型或区间 evaluator；唯一数学入口是纯标准库 `analyse`。

## 2. 资源、保全和失败

工作上限 30 秒、收尾上限 15 秒；唯一绝对收尾截止为 `min(entry+45, work_end+15)`。工作 SIGALRM 先武装硬收尾 `_exit(124)` 再抛异常；finally、ZIP 隐式 close、stdout flush 均不能延长。正常路径保持定时器直至 flush 后 `_exit(0/1)`。RLIMIT_CPU 为 15/20 秒，AS 256 MiB，禁 core；normal 为 60 秒、1 CPU、512 MiB、nice 15。SIGXCPU 默认终止，CPU/墙时/存储失败只保证已耐久前缀，不能承诺最终 ZIP 或 receipt。

输入最多 31 个引用：每角八件共 24，共同 literal/origin 三件，归档审阅最多四件。按逐类上限，其总量不超过 2896 KiB；连同 binding/review 与固定 PROJECT/TRIAL，完整原输入小于 4 MiB。源闭包不超过 2 MiB。写入开始即占用总预算，失败部分写入不返还额度。工作文件总额 8 MiB，最终 STORED ZIP 上限 12 MiB，预检 32 MiB 空闲，不假定压缩率。完整输入以一个 STORED INPUT_ORIGINALS.zip 成批 fsync、目录 fsync 与全字读回，完成前不调用数学。

输入/源前后完整字节再次核验。请求、结果、错误、PROCESS、文件清单和完整原件包保留。最终 ORIGINALS.zip 包含当时输出目录的所有文件，包括未完成写入前缀；RECEIPT 归档后单独保存并打印，不在自身归档中。FILE_INDEX 是已完成耐久返回的清单，不涵盖失败部分文件；完整归档按实际全集另行构造。

固定计算为一次 analyse、五列、十五个已保存 Q192 根区间、十个 F64 词与十个已保存有理数解析，以及五列共 80 个显式 Fraction 加减。原 138 记录/288027 运算只是角输入的来源，不是本包重算量。无 exp/log/cubic/native/模型调用，无随机、搜索或参数更新。

## 3. 根执行顺序

安装后按 BINDING.template.json 填真实绝对路径/字节/SHA。`BUILD_REQUEST.py --source-root <source_package> --source-sha <本MF> --binding <完整binding> --out <新metadata目录>` 只做元数据核对，生成六项 false 的 ROOT_REVIEW.draft 与不可准入请求。builder 不导入 interval_split，不运算角。

根完成来源与大档审阅后，另存 ROOT_REVIEW.actual，保留 false 原稿；对另一新 metadata 目录加 `--review <actual>` 重用 builder，得到可由根唯一启动的 NORMAL_REQUEST.json。固定输出 `<ROOT>/first_attribution_v1`，key `ndu-shared-W-gap-attribution-29c21622-v1-once`，不覆盖、不自动重试。Python 标准库即可，不依赖 NumPy、Torch、旧 venv 或网络；旧 venv 路径只用于核三个角的原 argv。

本包实际有理分析成功、三个角成功、旧 PROJECT/TRIAL 判定、模型收益或全局最优是不同事实，不可互换。当前 actual 槽为空，作者 source-only。
