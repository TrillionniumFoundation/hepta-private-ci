# Fresh-v2 主族独立结果验算

## 结论

唯一一次独立验算完成，记录 CPU **6.821317105 秒**。512 个固定世界、15 个标签（12 edits + 3 controls）、两套 law、pooled/IID/OOD 三个 cohort 的 **540 项精确指标**与保存的主输出一致。四个顶层 manifest pins、每类各 512 个 world/action/PMF 成员、6992 历史排除签名以及 12 份参数的身份和精确半径均通过。未发现主统计计算错误。

样本内 pooled 的两 law 均有 **6/12 标签**同时通过 E6 与 zero159 的四项预算；其中 original-support Adam base/bias 是同一参数，故为 **5 个不同参数向量**。六个 bias 标签中 **5/6** 通过；original-support direct bias 未通过 zero159 的 mean/risk，learned-law J 也未超过 zero159。OOD 独立报告中，只有 teacher-occupancy direct/Adam 两个 bias 标签同时通过两 baseline 的四预算。上述均为固定样本描述。

原预注册的 96 项 pooled 同时 Hoeffding 下界，**mean 0/48、calls 0/48 为正**。该界没有证成任何这类总体改善；这不等价于总体改善不存在。没有总体 CVaR/J 结论，没有跨研究迭代的联合 95% 声明。

## 放行、冻结与独立性

主线程显式放行后读取了其 `ACCESS_RELEASE.json`：声明 BP 参数冻结已验证、4096 training updates、primary12 family 未变，放行时间为 2026-12-25T11:33:21.058182+00:00。sidecar 仅核对该回执身份，没有读取或独立验证 BP 参数、训练结果、评估数据。

本验算器及 `FRESH2_RESULT_REVIEW_PREFLIGHT.json` 在第一次 fresh-v2 运行产物读取前冻结。此时仅已知主线程报告的完成状态/CPU、原177开发结果和旧 fresh-v1 暴露信息。新 verifier SHA 为 `8d9d9c65974aafde9a8226f0e6683210e93f943e46ebc67623351fa2092d6809`；依赖已验证、保持原字节的独立 CDF 核心 `regret_result_review.py`，SHA 为 `b8ff22cb6afc30e41c29ea8a5fb1149ec4c201f7439d1a6121a045a4b296008d`。没有导入主实验 `risk_summary`、重新计算 Actor、教师策略或路径 PMF。

BP 是后续独立 secondary family；本结果及 96 项主比较没有 BP 标签。参数别名未删，主族没有按新结果过滤或重选。

## 精确方法与已覆盖的检查

每世界 payoff PMF 使用有理数核对原子唯一性、正质量、完整质量为1、支持区间[-3,1]，再独立重算 mean。calls 从已保存的有理数期望精确聚合，并核对[1,7]。三个 cohort 各自等世界混合，不能把逐世界 CVaR 取均值替代 pooled CVaR。

完整 loss CDF 选择满足累计质量首次达到19/20的左 VaR，并在分位原子处分配尾部质量，计算 `CVaR = VaR + 20 E[(loss−VaR)+]`。之后独立计算 `J=mean−CVaR/4−calls/100`、固定 eta 支持值及 eta gap。90 组分布×6指标共540项与主输出的精确字符串/有理数身份逐项一致；pooled 四预算布尔值也逐项一致。两域预算为独立描述性补充，不是新增总体推断。

保留12个标签和11个不同参数向量；original-support Adam 两标签在参数、全部保存动作和两 law PMF 上相同。验证233637个物理状态与244899个 augmented states 的保存计数；没有动作合法性或原 Actor 重执行声明。所有已保存动作向量和 member pin 流的聚合 SHA 写入 JSON。全部512个记录签名不在固定6992历史集合内，保存的 proposal 前缀总数512，peer duplicate 数0。

## Pooled 样本结果

下表显示 learned-law 四指标，另列 independent-law J。完整两个 law、三个 cohort、全部15标签和精确数值均在 JSON 中；控制标签也逐项验过。

| 固定标签 | Mean learned | CVaR95 learned | Calls learned | J learned | J independent | 两 baseline 四预算 learned / independent |
|---|---:|---:|---:|---:|---:|---|
| All-policy Adam base | 0.209889443 | 1.209448411 | 4.653483855 | -0.139007498 | -0.124961938 | 否 / 否 |
| All-policy Adam bias | 0.208512251 | 1.202496850 | 4.341279696 | -0.135524758 | -0.121628894 | 是 / 是 |
| All-policy direct base | 0.206977552 | 1.209270006 | 4.645915443 | -0.141799104 | -0.127678436 | 否 / 否 |
| All-policy direct bias | 0.205122721 | 1.202536452 | 4.345511377 | -0.138966505 | -0.124983940 | 是 / 是 |
| Original support Adam base | 0.205793653 | 1.206906370 | 4.302267805 | -0.138955617 | -0.124049963 | 是 / 是 |
| Original support Adam bias | 0.205793653 | 1.206906370 | 4.302267805 | -0.138955617 | -0.124049963 | 是 / 是 |
| Original support direct base | 0.197400298 | 1.215323700 | 4.331481577 | -0.149745443 | -0.134633608 | 否 / 否 |
| Original support direct bias | 0.197310272 | 1.215031207 | 4.324266281 | -0.149690192 | -0.134553772 | 否 / 否 |
| Teacher occupancy Adam base | 0.199902236 | 1.219153069 | 5.124230859 | -0.156128340 | -0.143222054 | 否 / 否 |
| Teacher occupancy Adam bias | 0.212247133 | 1.190270462 | 3.948344743 | -0.124803930 | -0.110793898 | 是 / 是 |
| Teacher occupancy direct base | 0.210947093 | 1.217683666 | 4.804734345 | -0.141521167 | -0.127638796 | 否 / 否 |
| Teacher occupancy direct bias | 0.212393938 | 1.192512993 | 3.963185951 | -0.125366170 | -0.111114844 | 是 / 是 |

E6 的 learned/independent J 分别为 -0.175285406 / -0.163916430；zero159 分别为 -0.149310483 / -0.134840931。固定 eta teacher 是参考控制，两个 J 为 -0.034962357 / -0.020096294；未将它作为 edit 或加入96比较。

| Cohort | Law | 同时通过两 baseline 四预算的标签数 | 说明 |
|---|---|---:|---|
| Pooled | learned、independent 各自 | 6/12 | 5个不同参数；Adam重复标签保留 |
| IID | learned、independent 各自 | 6/12 | 标签集合与 pooled 相同 |
| OOD | learned、independent 各自 | 2/12 | teacher-occupancy direct/Adam bias |

## 主统计与 bootstrap

96=12 edits×2 laws×2 baselines×2方向。mean 取 candidate−baseline；calls 取 baseline−candidate，正值才表示改善。alpha=1/20，配对范围宽度为8/12，采用 `log(96/alpha)<8`；degree20的正项指数级数严格超过1920。80-bit向上 dyadic sqrt 复算原 Hoeffding radius，三个保存量 empirical/radius/lower 及 positive 布尔值全部一致。

mean radius约0.7071067811865476，calls radius约1.0606601717798212。最好的 mean 下界仍为 -0.6746923042683948；最好的 calls 下界仍为 -0.46369855403677845。因此原主族同时下界没有阳性比较，原 Hoeffding 文件保持未改。

保存的 bootstrap 为4000×96个 F64 draws，seed声明202612251124，内容 SHA 与 RESULT pin 一致。独立逐列排序，按1/40及39/40作精确有理数线性插值；所有192个保存 percentile 值均在固定2^-36舍入容许内，最大绝对差 **1.4988010832439614e-16**，精确值 `27/180143985094819840`。

本次没有重新生成 bootstrap 权重或 draws；paired/stratified/seed 的来源保证来自冻结源码与保存声明，不能说独立重放了 RNG。bootstrap 仍只是近似、逐比较的描述性区间，不能替代96项 simultaneous Hoeffding。

## 保留的 source-closure 缺口与边界

冻结源 `fresh_evaluation_v2/inputs.py` 第21行读取 `ndu_ray_search/PROTOCOL.json`，第22行用其加载 reference，第23行只交叉核对 eta。该 JSON 未以预期 SHA pin，且 `fresh_evaluation_v2/run.py` 第67至71行的 source identities 未收录它。当前 source-only SHA `050d8d4e5bf32ee4d23676152bc41211ec511b134dc993d0a195903aba6be552` 与此前审阅版本一致，所含 scientific/evaluation 协议 SHA 分别为 `d4614bd44dfef980d168f26dac99e2c5ce0b63cf0618ff9917ff99ce12e20cbe` 与 `816261dec454f0d3075a65a6de8f7b76c685d13515d300745ec61356c85796bc`。

这是仍保留的 provenance 闭包限制，未观察到科学定义变化。本审阅记录现在的身份，不能追溯证明运行前已 pin，未改冻结代码或重跑主实验。未来独立新版本可显式 pin 并收录该依赖，或从已 pin 的上游 protocol 读取同一协议身份。

另外，calls/fees/completion 是已保存的逐世界汇总；本次独立聚合但不重放路径。world 文件逐个哈希，不重新解析图、检查特征或重算原 Actor；历史排除根据保存签名，不重跑 generator/entropy。文件身份和源码顺序不能独立认证历史墙钟时间。没有新数据、entropy、训练、Actor、PMF rerun、Git 或 Library 操作。

## 复现与文件

同目录保留独立 CDF 核心、verifier 和冻结 preflight，在已获 root 放行后运行：

```sh
python3 -B fresh_v2_result_review.py --run "$FRESH_V2_RUN_DIR" --preflight FRESH2_RESULT_REVIEW_PREFLIGHT.json --outcome-access-released
```

脚本仅 stdout；未传放行参数时，在触及 run 路径前返回等待状态。Python标准库即可，CPU soft/hard 55/58秒，协作检查52秒，内存1GiB。唯一实际验算成功，没有验算重试或失败；准备阶段门禁测试的exit2为预期拒绝，记录在receipt。

原主 RESULT SHA `110c7f53449eb05108736968d6718601af572fd6ad448b4193718729110e43f3`；原 STATISTICS_RESULT SHA `20e7085cd8b22b45e3b05a1a0b8968ce424b9bab0889a6b70c658ee265b0c4ba`。完整独立聚合 JSON、来源和费用回执一起进入公共白名单；原world、逐世界PMF、动作原字节、参数数组、entropy及输入descriptor均不发布。
