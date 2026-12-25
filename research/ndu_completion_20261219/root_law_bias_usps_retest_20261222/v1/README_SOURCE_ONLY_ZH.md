# Root-law 三固定候选的 USPS 外部分布复测源码

本修订复用旧 49 件 USPS 评价合同；改变候选来源准入和范围标识，完整端点算子、整数 q+、指标、保存检查数值、Owner 和资源门不变。
新父请求 H 1a2a4be86fb-d253-15e5c 已真实成功，source 8b38f606ac57d838c4e7658a47cf0aa11fe87aab；三种子都保留，不在 USPS 拟合或挑选。
父训练均值门通过不代表逐点都改善；新域全部负行、区间未决和失败都必须保留。旧三 surrogate 候选的训练/USPS 严格负结果不改写。
同一官方 2007 输入已经曝光，所以这是固定外部分布复测，real_holdout_qualified=false，不是 pristine holdout 或泛化证明。
固定 12042 端点、3853440 叶、4624128 Dense、7784334144 注册 MAC；全部反事实审计、转换、编表、区间和 IO 成本都计入。
保留原每 seed mean conditional CE / quality / pixel 门；完整端点 CE 供单独均匀 root 聚合。只有新 root CE 与 quality/pixel 联合满足时才讨论该 root 目标接受。
候选源只五个 Python 文件变化；19 个机械父引用字节匹配，新 INPUT_BINDINGS 明确实际三候选和原 start/terminal 来源。其余执行逻辑沿旧评价原件。
PLAN.json 保留 1200/1320/1490/1500 秒，CPU200%、内存/输出各2GiB、3GiB初始空闲/1GiB保留；此处没有科学执行。
实际 runtime-extra 与 SOURCE_FREEZE 尚待正常 metadata 产生，不能把待生成文件写成已验证。根发布最终来源和具体请求后唯一执行。
