# f64 候选的成本比较口径

本文件只解释已保存的旧事件，不运行新的统计模型、求解器、梯度或基准。新f64核心和精确checker尚未编译/执行。

## 1. 原exact共享分解的实际工作

原共享Schur唯一事件job1a29e295a70-d253-afb9，LAUNCH_RESULT中的CPU为1.684292132s、wall1.8256205648649484s，峰值RSS49636KiB。四Cell的原整数Gram构造合计CPU0.840935700s；公共21维分解+3RHS+Schur合计0.227671878s；小面解+重建0.035512211s；全部面验证/对照/序列化0.296714148s。其余读取、哈希、输出和收尾仍计入外层，不能删掉。

它每Cell只求v及两个gain方向的3个RHS，不维护完整逆矩阵P。全部16面与旧大面解及实际f64系数逐字一致，原native226结果仅在整个旧profile/输入/系数身份不变范围内引用。该事件没有新的CE运行或新确认输入。

来源：reference/cost/shared_LAUNCH_RESULT.json、shared_RESULTS_20261221_ZH.md，原件分别SHA37c9255690dcf522280831aa7cf73189cc6206e4bc9e8ebe345eb764c0449ee2与a57d8ea71778358ded963edcbcabbb9e18c4e15000e192abfac45d5ccd73fad8。完整原PHASE_TIMES仍在原包，不把摘要当重新测量。

## 2. 原online路径并非都快

joint对原171条STAGES作只读解析，未重跑算法。下表均是同一次四Cell记录：

| 阶段 | 每次算术attempts | CPU均值 |
|---|---:|---:|
| 已缓存moments的full_factor | 27,574 | 222.858ms |
| 单行追加 | 4,322 | 62.327ms |
| 一次8行Woodbury | 33,164 | 424.431ms |
| raw-moment merge并重新分解 | 26,904 | 217.132ms |
| 四个活动面求解与选择，另计 | 26,777 | 146.733ms |

online full_factor包含P的21列、v的一列及R两列，共24个RHS。它不重扫原2560行、不重建Gram，与新按行QR和旧3RHS离线求解的工作不同。

8行Woodbury本次比cached full_factor慢1.80–1.95倍，并多20.27%算术。它只是相对8次single累计的34576attempts、约491–513ms省4.08%算术和约14–15%CPU。加入新8行矩构造的raw merge约222.5–227.3ms，本次仍更快，虽然组合算术数36320更大。Fraction约分、整数大小及操作分布会影响成本，不能仅按操作数定性能因果。

这8行是固定t0重复特征，不能推广为八个独立方向。四Cell是不同问题、同一次非独占CPU事件，非独立重复基准。单更新/merge不含另计的四面、目标构造、当前owner、网络和发布/采用。online总CPU23.748941s含多种重建、验证和拒绝控制，不能除以行数称生产单步成本。

来源：reference/cost/ALGORITHM_COST_INTERPRETATION_20261221_ZH.md（SHA63f16bfa9fe731e30c635cd13fbd5822a19bb8bfc5442cd9d502b5a47f4a6b17）、STAGE_COST_COMPARISONS.json（SHAd2951b9f36612e9e6e03b1a8460e13d3e753fa31df6a2ae6c5eaf199f788234c）；原STAGES身份在两文件中完整保留。

## 3. 新f64路线究竟想测什么

新QR从原行数据出发，读取、缩放、反射、三个RHS、四面和实际f64残差均计数/计wall。它不构造整数Gram，独立精确checker使用已保存且来源核验的矩；这种复用是显式输入条件，不是Gram取得成本为0。若系统没有合法缓存，取得矩的成本仍需要另计。

精确checker要对全部16个实际theta做独立完整矩求值、同面二次型、合法性、余量和源后检；这些成本属于本次总资格，不能只展示QR内核而隐藏验证。它不复用oracle系数作为新候选，也不调用精确分解。

Rust逐阶段Instant是wall，不能放在旧CPU列当同量纲。新外层单次user/system CPU和wall只能作固定实现、固定输入的一次观测；不提供稳定速度比、置信区间或多用户扩展速度。

## 4. BP同质量与尚缺的端到端账

旧固定24步的同226/92 BP：T child CPU0.657969s，包含800次226 forward、768次VJP与61440 reverse steps；还另有编译、Q资格、source/runtime复验、序列化和运输。Q本身763次226 forward、1次166、3次VJP，不能藏进训练或删掉。原编译失败与后续codegen1成功均保留。

原direct和BP24在旧已曝光32例上的mean CE分别0.9382032984669352、0.9275535873021395，正确数都是21。SSE和free-forward CE是不同目标；BP endpoint24已经满足固定direct CE门槛，但不能据此倒推未预注册的早停时间。

本次f64若系数变字节，CE仍Unavailable；若相同，也只在全模型/输入身份一致后引用旧CE。当前可以比较数值生成与精确验证的实际成本组成，尚不能宣布端到端同质量速度优势：原目标的标签梯度/逆问题/内部collocation成本、系统当前性与通信成本必须计入，历史未单独计量处明确Unavailable，不能用0代填。

来源：reference/cost/BP_RESULTS_README.md（SHA d7f81e92022e09aadd7724b1394bbf83bb6e3220a4f2324de77b59f7cebec006）；原完整BP包仍独立保留，未重跑。
