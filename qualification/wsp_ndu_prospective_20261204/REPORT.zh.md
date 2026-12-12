# v2 一次性新 world 前瞻挑战：FAIL，反例完整保留

## 结论

冻结的 39-word v2 在两个随后一次抽样的新 world 上，未通过预声明的全状态、全累计费用非退化资格。两种 law 都得到严格负区间，未决区间数为零。**应拒绝 v2 的这次研究资格申请；没有修改生产模型或签发 owner 权限。** 失败后没有再拟合、改门、补抽 seed 或增加模型请求。

这关闭了一个问题的判别：在原来两个已暴露 world 上通过的 651 条有限动作约束，不能推出当前 v2 对同一任务 profile 的新 schedule 普遍保持性能。它不推翻原冻结域的正确有限证明，也不证明所有直接权重编辑或全域保留目标在数学上不可行。

`evaluation/RESULT.json` 的原始 SHA-256 是 `d5b45df4388a19b663b3848953a258f62718a5d26b7749f52f44843e5acad910`，公开包以 lossless xz 保存。`DIAGNOSTIC.json`、`MINIMAL_COUNTEREXAMPLES.json` 和四份完整 domain 记录均可对应到实际 native 响应。

## 1. 真正改变了什么，怎样冻结

候选 v2 固定为 `ea8b040ff293ed1894f569ceb7f272c3771c2506782d19ece91e35f7027516fd`。它与 joint `1ef287f2…` 只相差 39 个 continuation readout float64 坐标；encoder、环境 law、terminal head 及其余参数保持原样。B49 `be7bdcc1…` 与 derived-original `d64fe724…` 同时固定。该参数范围由 owner 输入读回和独立审查确认；公开响应重验本身不认证未公开权重。

独立源码审查通过后，最终 PLAN `cb03233d54502c84203140ff25f172774b523895d0bb0ecacc587f0705517572` 与 23 个输入 pins 冻结；随后才执行一次显式 32-byte entropy draw。FREEZE 的本机 monotonic 时刻比 SEED 早 15.21531358 秒。原 generator/profile 的 fit53、law、fee、动作和数据分布设置不变，仅替换 `confirmation_seed_base`；每个 split 完整调用一次原 cohort、count=1。公开 world 只增加预声明 id namespace；原始生成 public 同时保存。

两份新 schedule 对 17,076 条已知历史哈希均无碰撞。另 512 条原历史证据缺失，所以这里仅称“v2 冻结后新抽样且无已知重合”，不能称“全部历史完全隐藏”。原始生成源码和 lost-evidence 记录都保留。IID/OOD 是原 profile 的两个 split，不是两个新任务族。

新 native 共执行三次：B49、joint、v2，各对同一两份新 public，original 均为同一固定基线。复用已构建 reader，不编译、不训练。三份新响应的 baseline scores 独立重验一致，derived-original 不借旧 world 动作。共重新核对 3,624 个 raw F64 legal-mask argmax。所有请求均真实 exit 0，无重试、超时或输出截断；原 native additive cohort gate 三者仍为 false，该事实未被 NDU 评价替换。

## 2. 两个最小具体反例与机制

这里“最小”指从每个 world/law 保留的负 contexts 中按最小 upper endpoint 选出的具体见证，不是全局最短轨迹或最小状态数定理。所有完整反例仍在结果中。

以下四组差值的严格负结论来自 JSON `lo` / `hi` 的精确有理数。文中的十进制端点和 JSON `display` 仅为最近 F64 的近似显示，未作十进制向外取整；不能把这些显示值本身当作包含真实值的严格区间证书。精确界以 `MINIMAL_COUNTEREXAMPLES.json` 的有理数字符串为准。

**IID state 23，累计费 `1138166333/2^32`。** tick=3、budget=1、未 broken，历史两次观测均为 1（可靠性 0.65、0.85）。original、B49、joint 都 CALL/submit1；v2 改为 READ。joint 的 READ=0.42870917281875104，CALL=0.42873642821094293，旧合法动作间距仅约 0.00002725539219。v2 将 READ 提高到 0.4441017093191285（约 +0.0153925365），CALL 不变。REPAIR 的 v2 分数虽为约 0.460599，但此 state 不 broken，REPAIR 非法；决策只取 legal mask 内最大值。

- stored-native utility：joint 约 0.15198904116，v2 约 0.06401293279；差值严格为负，端点近似显示为 `[−0.08797610837208585, −0.08797610836585357]`。
- normalized-CTMC utility：joint 约 0.21009284054，v2 约 0.11767941031；差值端点近似显示为 `[−0.09241343022503301, −0.09241343022503264]`。
- 合法反事实前缀为 state0 READ→2，WAIT→7，READ→23；Q32 fees 分别 542239621、53687091、542239621。

**OOD state 18，累计费 `944892805/2^32`。** tick=3、budget=1、未 broken，历史两次观测均为 0（可靠性均 0.55）。original、B49、joint 都 PUT/submit0；v2 改为 READ。joint 的 READ=0.42401106218357193，PUT=0.4267415943402664，旧间距约 0.00273053216；v2 READ=0.4670563296835883（约 +0.0430452675），PUT 不变。

- stored-native utility：joint 约 0.19538597562，v2 约 0.06778859624；差值端点近似显示为 `[−0.1275973793823156, −0.12759737937803145]`。
- normalized-CTMC utility：joint 约 0.22702586176，v2 约 0.09605119116；差值端点近似显示为 `[−0.1309746705964389, −0.13097467059643872]`。
- 合法反事实前缀为 state0 READ→2，WAIT→6，READ→18；Q32 fees 分别 85899346、42949673、816043786。

两个见证在四个固定策略的各自 root support 中都不可达，沿合法探索/其他行为轨迹可达。所审目标本来包括全 legal state/cost 域，不能因为 root 未访问而删除反例。两处三个基线动作完全一致，且两 law 都确认损失，因此并非被迫在冲突基线间选择，也不是单纯替换 CTMC law 产生的表象。

651 条旧约束仅来自原两份 public `1b51c51f…` / `16cf08ad…`。新 schedule 与它们存在公开输入字段差异，没有给本次新 world 添加动作约束。旧约束仍间接约束所有共享参数，不能称新特征“完全无约束”。未导出新 hidden feature，也未计算 feature span、碰撞或线性独立性；可证的是实际 39-word 改动使新 legal argmax 越过原小间距，而有限旧门未保证保持这个间距。

## 3. 全部计数与正结果

每个 law 中 IID 有 382 native states / 2,627 累计费 contexts；OOD 有 222 / 1,387。费用域从每个 native state 的 c=0 起，对所有 legal continuation fees 闭包；不把所有这些零费起点冒充真实 root 路径费用。费用用 exact IEEE→Fraction→Q32 ties-even；终端 utility 为 `max(-1, payoff−total_fee)`，gamma=1。同 action 差值使用同 law 的耦合递归收紧。

下表“非负”以 lower bound≥0 计，“负”以 upper bound<0 计，“正”以 lower bound>0 计。正包含在非负内；每项未决均为零。不同 world/law/comparator 不可当作独立样本相加。

| 域 | 比较 | c=0 非负/总数 | c=0 负 | c=0 正 | 成本非负/总数 | 成本负 | 成本正 | root 差值近似区间 |
|---|---|---:|---:|---:|---:|---:|---:|---|
| IID / native | joint-B49 | 374/382 | 8 | 87 | 2596/2627 | 31 | 523 | -0.04059777479…-0.04059777478 |
| IID / native | v2-B49 | 372/382 | 10 | 86 | 2589/2627 | 38 | 520 | -0.04059777479…-0.04059777478 |
| IID / native | v2-joint | 380/382 | 2 | 0 | 2620/2627 | 7 | 0 | 0…0 |
| IID / native | v2-original | 360/382 | 22 | 84 | 2499/2627 | 128 | 501 | -0.04059777479…-0.04059777478 |
| IID / CTMC | joint-B49 | 374/382 | 8 | 87 | 2595/2627 | 32 | 522 | -0.04210233028…-0.04210233028 |
| IID / CTMC | v2-B49 | 372/382 | 10 | 86 | 2589/2627 | 38 | 520 | -0.04210233028…-0.04210233028 |
| IID / CTMC | v2-joint | 380/382 | 2 | 0 | 2620/2627 | 7 | 0 | 0…0 |
| IID / CTMC | v2-original | 365/382 | 17 | 89 | 2532/2627 | 95 | 534 | -0.04210233028…-0.04210233028 |
| OOD / native | joint-B49 | 191/222 | 31 | 0 | 1254/1387 | 133 | 0 | -0.0132020087…-0.01320200869 |
| OOD / native | v2-B49 | 192/222 | 30 | 0 | 1259/1387 | 128 | 0 | -0.0132020087…-0.01320200869 |
| OOD / native | v2-joint | 220/222 | 2 | 2 | 1380/1387 | 7 | 9 | 0…0 |
| OOD / native | v2-original | 192/222 | 30 | 0 | 1259/1387 | 128 | 0 | -0.0132020087…-0.01320200869 |
| OOD / CTMC | joint-B49 | 191/222 | 31 | 0 | 1254/1387 | 133 | 0 | -0.0134697309…-0.0134697309 |
| OOD / CTMC | v2-B49 | 192/222 | 30 | 0 | 1259/1387 | 128 | 0 | -0.0134697309…-0.0134697309 |
| OOD / CTMC | v2-joint | 220/222 | 2 | 2 | 1380/1387 | 7 | 9 | 0…0 |
| OOD / CTMC | v2-original | 192/222 | 30 | 0 | 1259/1387 | 128 | 0 | -0.0134697309…-0.0134697309 |

604 个新 native states 中 v2 相对 joint 只改变 4 个动作：IID23 CALL→READ；OOD18 PUT→READ；OOD19、45 READ→PUT。IID 相对 joint 的负 state 是 7、23；OOD 是 6、18。两 law 都保留 OOD19、45 的正改进，共 2 个正 state / 9 个正 cost contexts。这些改善不能冲销预声明逐状态非退化门中的严格负项。

四个 law/world 的 v2−joint root 差值均精确为 0；joint−B49 的 root 原本已负，v2 继承同样 root 损失。IID 的 native/CTMC root 损失约 −0.0405978 / −0.0421023，OOD 约 −0.0132020 / −0.0134697。不能把 inherited root failure 归给这次 v2 编辑，也不能以 root 与 joint 相同声称新 world 已合格。

本次只有 original、B49、joint、v2 四策略。11-word v1 没有这两份新 world 的现成 native response；记录为不可判断，没有为补表新增 v1 请求。结果中 839 是三项主比较×两 law×两 world 的负 cost-context 计数总和，含多重比较重复，不能叫 839 个独立失败用户/任务/state。

## 4. 证据链、资源与未解决事项

实际 h job 为 `1a241ad51de-e37d-a386`。原 START/READ/STATUS 返回、EXECUTION 与三个 raw/gzip response hashes 保留，bootstrap 解码与冻结 runner 完全相同。独立 Chain 审查重建 private requests 后核对 raw/gzip/request/source/model 身份，复核全部 raw argmax、精确区间符号与计数；未重跑 DP，也未调用 native。其结论是 **evidence consistency PASS / scientific FAIL**。公开包仅有 private input hashes，公开 archive checker 的较窄结论不能替代 owner 字节审查或硬件执行认证。

记录 CPU（父进程写最终 receipt 前采样，加已 wait 的全部 child）：生成 0.803707 s，三 native 含 parent 0.186347 s，评价 3.657486 s，新阶段合计 4.647540 s；加入旧暴露 fixture 的 preseed 4.356970 s，总 9.004510 s。三 native children 自身合计 0.110673 s。0 GPU、0 solver、0 training。55 s 是列明进程 hard caps 的和，不是实际消耗；工程准备、数据运输、打包和工具服务不在上述测量内。独立 readback 另约 0.105086 s，Chain review 另约 0.138 s。

native parent/children 受 frozen RLIMIT_AS 与 CPU limits；工具启动请求声明 4 GiB MemoryMax、100% CPUQuota、nice10，但原返回没有 cgroup 属性实测，不能声称已观察到整组 RSS 限额生效。旧 fixture preseed 的确切已执行源 SHA 与最终源的 guard/diagnostic 追加分开记录；最初在 entropy 前发生的 preexec 限额继承错误也保留，未覆盖。

`GATE_DECISION.json` 导出研究资格拒绝，没有 owner 授权、实际部署、回滚或 fallback 成功。真实跨用户迁移、持续在线学习、全域保留及 foundation-model 目标仍未闭合。下一步应由这个保留反例定位需求和可证明域，不能把继续向已暴露点添加约束误称为已获得前瞻泛化。
