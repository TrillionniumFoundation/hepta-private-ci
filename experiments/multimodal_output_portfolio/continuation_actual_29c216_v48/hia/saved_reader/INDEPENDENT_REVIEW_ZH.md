# HIA 保存 reader V1R3 限定独立增量审阅

结论：ADMIT_SOURCE_ONLY_P01_JSON_ORDER_BOUNDARY。原0872生产者与其真实成功原件不改；失败旧reader仍为失败。这个结论允许根继续新的保存值reader，不声称本片已执行reader或独立重验168个数值词。

## 审阅范围

全文阅读read_once.py、reader_contract.py、READER_ONLY.patch、read_saved.py改变点及其上下游、原c3_origin.same/JSON编码、继承Budget。全31payload/32ZIP原字、11 Python AST/compile、0warning已独立核。未运行任何候选、fixture、interval、H、reader或数学函数。

## P01修复为何合法

原PUBLIC由sort_keys JSON编码，EVENT保存typed dict的插入顺序；把这两种表示都变成保留插入顺序的token再比较，会把同一能力误判为不同。新代码只把两条完整lease关系改成原c3_origin.same，按排序后的完整JSON字节比较。

本片另外只解开了两份真实EVENT的lease元数据子树，并与PUBLIC_LIFECYCLE的acquire return和owned.lease比较。每个lease有id、slot、generation、artifact四个顶层键；artifact是含id/sha256/uri的嵌套字典，全部叶值为字符串。完整树的类型和值全同，唯一差异是字典键顺序。此有限域内canonical JSON没有删除字段、转换数值或忽略列表顺序，故这两条修复不放松能力身份。它不是允许任意typed图忽略alias或容器类型。

read_saved其余typed数学token比较不变；168F64词、8新tape、48完整buffer、原71callback、8独立PUBLIC原字、2acquire/2release与能力释放关系全部保留。same的一般tuple/list投影能力未用于此真实lease域。

## 新reader与原producer的身份

read_once只把执行源/输出根改成新reader_contract。传入verify的source_raw明确来自原PRODUCER_SOURCE_MANIFEST，而非拿新reader manifest冒充实际生产者。原source SHA0872、71855字节receipt/397ae97d和4564320字节archive/abe06ca5全部固定。旧生产者路径仍由原replay_contract给出；新reader不能启动或重跑旧生产者。

新reader自己source before/after完整核；work300、close60、总360、CPU240/270、AS1GiB、normal420/2GiB均未放宽。timer保持至stdout flush和_exit。源安装与未来实际运行仍由根负责。

## 限定

本次只对冻结实际的跨JSON元数据排序缺口作修复审阅，不是all-input lowering/refinement证明，不扩大到400state生成链，也不重算旧native/HIA数值。新reader实际结果仍待根运行。原失败结果和此前HR-B01/B02修复同行均保留。
