# 371 前瞻质量样本的任务身份和成本核对

以下步骤重组并校验压缩包。原始说明附后。

~~~sh
sha256sum -c SHA256SUMS
cat part*.b64 | base64 -d > intake371.zip
echo "da1c19cb2f881f6f3d7bdbf411ea9f55f130bd19264726661fac13311b8c18a1  intake371.zip" | sha256sum -c -
~~~

# 自然输入的来源与盲评收据复核

结论为 HOLD / NO_UPDATE。它只校验已经产生的收据，不能释放留出数据、产生标签、评分、鉴定签名、修改部署或发放权限。本目录的元数据约束是可选研究性补充，不改变原资格条例。

## 已验证的历史事实

固定私仓 24bc6b3d7f50cb6fad647b50b2218c488c79b545。project371.py 仅需该版本下七个给定程序、登记或统计文件，不读像素、录音、权重或用户题文，也不导入上游代码。首次跨进程准备投影时调用方未及时取回终态，重开后读取已存投影。之后独立重新输入七份原文并逐字段匹配该投影，bindings.json 列出原文字节数、SHA-256 和 Git blob。known.zb64 的 801 个历史摘要包含重叠层级的来源、集合和处理单元，不得当成任务数、完整训练清单或不同人的数量。

|已见来源|实际登记与复核|拒绝计作新盲题的理由|
|---|---|---|
|文字|同一书籍 12 章按 8、2、2 分配，复核首个训练章节、偏移和选定检查点|没有第二本书，也无新章节|
|图像|按固定 2951 和官方域次序重建 2048、256、256 个 u32le 索引，合计 10,240 字节与三项摘要相等。首训练索引 31757|官方训练及测试尚余 57,696 和 9,744 个未选索引。来源标记整库曾曝光，未登记独立保管|
|语音|三组 4、1、1 人互斥，384 条登记各有唯一的原文件及前缀摘要。原登记称检查 3,000 条，不在此重读音频|剩 2,616 条仍来自已有六人，不能供给新说话人|
|跨模态调用|三条输入全部匹配 train 和原有检查点。七条历史训练轨迹按验证集在 0、50、100 中均选择 100。两次各 36 操作来自同一应用代次|七条轨迹不构成七代，两次执行没有新增变体或未来时间窗|

每次成功范围的账面向量依次为 2,532,864 MAC、20 次调用、171 事件、19,536 输出字节。完整资格过程汇总父子进程已计前向为 7,853,056 MAC、61 次调用、541 事件。整轮输出字节缺证，保留 null。两组计数范围不同，不能相加，也不代表含训练、调参、失败、保留、能耗及付费的全成本。历史 119/190 与 125/190 的任务、目标与这些多模态试验不同，未产生新同题配对。

## 原生资格边界

* 私仓 qualification/module-execution-dossiers/LEARNING_EXPERIMENT.md 第 25 行的联合 ESS 下限为 max(400,ceil(0.1n),其余更严格注册下限)，仍需独立簇与功效设计。试题数不能代替该计算。
* codex-rs/hepta-intelligence-eval/src/artifact_product_runner.rs 第 39、123、224 行提供 ≤16 MiB 工件约束、freeze_product_artifact_evaluation_plan_v1 和 evaluate_artifact_temporal_comparison。原生流程先由 FencedFinalHoldoutOwnerV1 记录消费，随后交 ProductArtifactHoldoutProviderV1.release_after_consumption。PRODUCTION_CONTRACT.md 第 24、29、99 行要求真实资格入口 qualify_and_persist 及适用的多写方围栏。product_cohort.rs 明示六个边际集合没有承诺联合行关系。longitudinal_time.rs 第 52 行的 2 至 32 个时间窗要求真实来源时钟与独立见证。
* 私仓历史联合分支 bf1f93f60ca416cf1da3511f14674e276ec4a3cb 含 phase_82_quality 和 phase_147_historical_lineage。本程序按原始摘要加载 review37.py 的封闭字段、非零身份、退出状态与计数规则和 lineage.py 的 task_id / commit / compare。原 82 的三次更新、三分类、多对照与预先登记的门槛继续有效。147 仅复用该程序的逐行绑定函数。未执行 147 的旧评分器，未将 17 个旧提交当作完整历史，也未将 NLL 或 MSE 改写为分类准确率。
* 本补充只核对元数据账面一致性。不能证明提供者控制权分离、别名归一、历史无遗漏、来源合法、真实计时、时序签署、实际结算或正式统计。尚缺独立保管、原生签发、完整跨代同题收益、支持度及保留和遗忘证据。即使所有字段匹配也只会报告待认证。

## 可重复使用的接收流程

Python 3.11+，仅标准库。独立目录需同层原版 review37.py 与 lineage.py，或在上述联合分支的两个原目录中直接复用。自测仅在内存中构造小型元数据，不保存试题或资格样本。

```sh
python3 -IBO intake371.py
python3 -IBO test371.py
python3 -IBO project371.py "$PINNED_CHECKOUT" > rebuilt.json
python3 -IBO intake371.py --prior "$PRIOR" "$PRIOR_PIN" --as-of-us "$CUT_US" \
  --window "$PLAN1" "$P1" "$ROSTER1" "$R1" "$LOCK1" "$L1" "$TERMINAL1" "$T1" \
  --window "$PLAN2" "$P2" "$ROSTER2" "$R2" "$LOCK2" "$L2" "$TERMINAL2" "$T2" --require-qualified
```

每个 PIN 是独立给定的 SHA-256，输入为 json.dumps(obj,sort_keys=True,ensure_ascii=True,separators=(',',':'),allow_nan=False) 的 UTF-8 编码，不带换行。时间为同一权威纪元下的整数微秒。完整封闭字段见 intake371.py 的 fields 与 test371.py 的 fixture。默认历史核对成功返回 0，输入矛盾为 2，显式 --require-qualified 时合法但未获资格返回 3。严禁用成功检查作为更新触发。

1. prior 保存基准工件、封账时间、外部接触记录摘要和去重排序的 history，至少覆盖已知 801 项。缺失历史不能由接收方补签。
2. 每窗先读 plan 与 roster，可止于此。训练水位早于验证选择，选择不晚于冻结，冻结严格早于本次测试。原任务、来源文件、内容与归一化单元标识、说话人、主体及 episode 按联合行校验，重用文件、说话人或主体必须保持同一簇。collection 作为集合级接触证据，同一新集合内仍须按文件和个人拆分。任务与规范化输入不能重复。同窗不能跨分割，此前测试身份不能反馈到后窗训练或选择。候选必须从上窗声明的原工件继续，两个完整窗形成三份候选序列，不能推断已经实际采用。
3. 可另附 lock，保留 completed、exit、timeout、aborted 和 missing 的完整分母，固定双臂原生结果摘要、原始生产者逐行承诺、保管消费与释放顺序。十个逐项非负整数量纲见 AXES。前四项承接已有逻辑账；其余为此处额外要求的 CPU、按动作累加的耗时、输入与输出 token、微焦和指定币种微单位。峰值字节单列。训练、验证、调参、保留、参考和其他费用单列、不重复归属。累计动作时间不能当墙钟时间。未知不可填零。缺完整成本只提交前两件，任何未完成都保留成本与分母，不继续下一窗。
4. 最后可附 terminal，在锁定后独立揭盲，保留同任务标识、标签回执摘要和原生统计证据引用。只有前序一致才读取当前配对文件。程序不读标签、不发起观察，后续仍须独立验证真实来源、时钟、统计计划与原生权限。

## 证据归档

私有平铺归档中的 verify371.py 另需 git，使用临时目录检查 intake371.patch 可独立应用及运行，复核原始历史入口和新程序两种 Python 模式。运行 sha256sum -c SHA256SUMS 后执行 python3 -IBO verify371.py 并与 runs.json 比较。bindings.json 可与上述 rebuilt.json 比较。没有七件原文时只可从已固定投影重建概要。source.zb64 是新目录文件的路径至全文映射，按 Base64、zlib、JSON 顺序解码。证据归档只保留不含题文的投影及代码，独立核对七份原文需有权限的原始仓库。
