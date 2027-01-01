# NDU 83 例实际结果独立保存证据审查

## 结论

PASS：本轮固定合成组件已经执行完毕，保存记录、原始源码身份、归档清单和退出/释放证据相互一致。本次审查没有重算数学，不是新增实验、真实收益评估或生产采用许可。

原科学 execution_id 为 wsp-bd719729-ndu-moment-control-finite-v2；正常云路由身份为 wsp-bd719729-ndu83-public90-tomas-v2。Root 保存的 H 终态投影指向 1a2d3624ddf-5600-27f7，succeeded、exit0、output_complete/output_durable/terminal_publication_confirmed 均为 true。本审查没有重新调用 H，也没有读取投影省略的 capability 原值。

## 字节与来源闭合

原 NDU83_RAW_CUSTODY.zip 为 1403110 B，SHA256 28b5042f5dd235ba8f41fa1b8fc04bad4f7f264b313ba9c4b87a4d1b6de20407。其 43 个成员为 42 件原件加 RAW_CUSTODY_INDEX。逐件 CRC、长度、SHA 与命名集合完全通过。原 ZIP 未改写。

内嵌的原科学 NDU_MOMENT_CONTROL_EVIDENCE.zip 为 194400 B，SHA256 672646fb5f18ca1c506663da28ff64fbeae5c37c8bdeeb1af1135edb5d55c9d2。其 21 件原件加清单共 22 项也通过 CRC/SHA；每件重复科学输入/输出与外层保存副本逐字相等，未重新包装原科学 ZIP。

新审同时核对 12 项源码冻结描述、22 项保存清单描述，以及原实际 admission。原科学 freeze 为 37728332b663af6f854fbbc62ff80c67af92128f77c75208e9b67404f15a2614。此前 Pocket 独审的 Git blob eaf38492fb4664992f7a950520e22e11fb829f0f 已重新只读取得，与归档 14628 B 原审查逐字相同。历史 finite_v1/control_v1 内容仍在；不以本次成功追认旧版本。

成功原目录声明 FAILURE.json 不存在。本审没有补造该文件或任何缺失原件。

## 保存记录和断言

RECORDS.jsonl 为 990717 B，SHA256 91b594bc834988aae4313bd5aa92289d70db37ee874f5b17f890ba4de502413e，末尾完整换行，共 1180 条 JSON 记录。记录组成、固定病例 ID、原输入/手写预期、原分支标签及原拒绝错误相符。

保存的应用计数在 RESULT、TERMINAL、PACKING_TERMINAL 中一致：

- 83 attempted / completed cases；73 顶层原 API 尝试、61 返回、12 拒绝。
- 29 原 interval method 尝试、28 返回、1 拒绝。
- 两个控制模型各 16×32 个网格单元，共 1024；每单元保存四个值，原计数为 4096 Bellman action values 和 4096 F identity checks。
- 每模型四份完整策略 law 均保存；两份 summary 与 RESULT 原字结构一致。
- 16 次独立 exp 尝试/完成、2048 项；114 为原 integer-sqrt 调用位置计数，不提升成所有内部算术操作总数。
- 二项式 k=0…64 的 65 项原记录完整，tail summary 与对应保存记录一致。

本轮只检查这些保存值的身份、结构、原断言状态和计数一致性。没有再次调用 Fraction、求根、对数、策略枚举、checker 或原 API。数学正确性的执行断言属于原冻结程序；其源码已有独审，不冒称这次又独立算了一遍。

## 终态、正常路由与成本

云端科学子进程真实创建一次、终态观察一次并回收，exit0。主机 plan、execute、inspect、collect 各一次，四个进程均 exit0 并回收。collect 原始 stdout 的 SHA 与主机进程回执相符。

正常 Colab 状态为 COLLECTED，compute_succeeded=true，cloud_execution_stopped=true。release.phase=released、effects.release.status=confirmed，owned flags 保留 true，release 的 key 与本次 allocate/bind 一致；没有账户轮换、人工修改外来资源或自动重试。PUBLIC_ML 合同的 max wall 为 600 秒，本次云任务请求 90 秒，两者未混同。

原 RESULT 记录科学 wall 前缀 6.539366060000248 秒、进程起点 CPU 1.355350532 秒；PACKING 前缀分别为 6.613197370000307 和 1.409167056 秒。云 wrapper 收尾前缀为 6.904297045000021 秒，回收的科学子进程 user+system CPU 为 1.4267509999999999 秒。主机整条正常链 terminal-fsync 前缀为 91.88634469499812 秒，包含分配、执行、查询、收集和释放。

这些区间相互重叠、起点不同，禁止相加。主机链约 91.89 秒也不是科学子进程超过其 90 秒请求。没有额外重建未知的全端到端总成本。

实际 runtime 观察为 CPython 3.13.18、x86_64、CPU affinity [0]、CPU soft45/hard46、AS256MiB；只列九个关键运行库，明确不声称完整标准库/OS 闭包。本审没有再到云端读运行库，而是核对原 observation 身份及原执行前后不变声明。

## 科学与公开范围

两份控制 summary 都明确 close_to_optimal_gap_claimed=false：本例的粗全局上界不能被表述成已得到很小最优性间隙。cluster 例是预先固定的 n=64、每对完全相同、Bernoulli1/2 解析诊断；原记录保留 uniform-member law、正确 cluster 数和错误 2n 独立性假设。没有抽样，不能转化为真实总体显著性结论。

公开聚合只按白名单复制已保存的计数、合成结果、耗时与状态。运行 endpoint、session/kernel capability、账户绑定标识及私有原工具内容不进入公开包。完整原 ZIP、主机 RESULT、collect.stdout、TERMINAL、Root 的安全外部观察投影另留私有包。该私包覆盖本次已提供文件，不声称包含 Root 会话中未提供的完整 capability-bearing H status 或全部 router 安装源码。

新的保存字节审计实际 exit0，tool chunk 786464；它只执行 ZIP/CRC/SHA/JSON 库存。前一次展示脚本因 tuple 作为 JSON 字典键而 exit1，随后仅修展示格式；原工具观察保留，属于审查显示错误，不是原科学失败。所有新数学、模型、RNG、H、SDK、VM、HIA native 调用为 0。
