# R4 v2：内部有理数编码的最小修复

本包修复实际 R4 的程序性失败，不更换原科学问题、方向菜单、阈值或对照。原 R4 作业 `1a299bcff98-d253-4e08` normal exit1，完成 48 新 F64 VJP 和 2304 新收缩后，在 LP 准入的内部半径解析处停止；solver0、actual trees0。旧失败 RESULT、child FAILURE、原 ANCHORED_MODEL、RADIUS 和原 child INPUT 均保留。

## 已定位的两处接线

半径由内部整数 n=120 和固定 1024 组成。120/1024 与 15/128 数值相等，但旧外部 parser 有意只接收规范约分的字符串 pair。

- child 的内部 rho 现在先核真正 int 且 1..127，再用 F(n,1024)。旧外部 fraction(value) 函数逐字未改，bool 和越界值不借修复进入。
- core 仅将 nominal_L2_radius 的直接 pair 拼接改成 pair(F(n,1024))。所有 48 basis 保持相同数值与尺度。
- 第一个修复单独施加仍会在首个 basis 的 nominal_L2_radius strict parser 失败，因此需要两处同时闭合。
- 冷验原代码已经直接 F(n,1024)，无同类数值修复。旧 core 的 anchor_norm_upper 和旧未调用 anchored_radius 其他字段没有被扩改。

完整来源与两单 hunk 位于 CHILD_DELTA.json、CORE_DELTA.json。真实模型回归另包 c57d7a31c394a0b018ccc0d544e824fddef1b635，必须由 ROOT 正常运行接收后才允许本 v2 科学启动。回归的派生规范化视图只用于程序回归，不供新科学复用原 A/VJP。

## 最小父链与新 namespace

父 source 只改 TASK 路径及两项 helper byte/SHA 针。冷验只改 TASK 与 PRODUCER_ROOT 两个路径。数据格式 schema 保持原含义；控制合同明确标 v2。ROUND_CONTEXT 只改本轮 task_root 与复制目标路径，10 份 R3/ROOT 原证据的 bytes/SHA/Git 完全不变。

新的生产目录：
/home/qian-qi/HeptaRuntimeTasks/ndu-full-theta-phase1-video-null-tail-v2

新的冷验目录：
/home/qian-qi/HeptaRuntimeTasks/ndu-full-theta-phase1-video-null-tail-cold-v2

20 个科学源中 17 个完整 Git 对象直接复用。变动的 3 件是两个修复 helper 和只有路径/针变化的父 source。SOURCE_CLOSURE 给完整 20 件身份；没有重新制作 17 份不变源码来冒充新实现。新 source 总 538851 B，仅比旧闭包增加 121 B。

## 三种身份保持分开

原始范数球心仍是 677ddee8…；proposal/VJP/b、16 首阶段 private views 和不变性比较原点仍是 R3 rejected full93 的 acac6818…；接受 filter 的 Hbar/Sbar 仍来自 ROOT 正式接收的 quarter 129e5fc1…（79/96 partial）。full93 没有因这次修复变成被接受点，更不是 θF。

四保护块、未写入词（含负零）、816 支持、48 选定 video 行、真实量化/feedback/state/policy 的不变性 sidecar 及所有原实际门均原样。sidecar 仍不是偷偷新增的原质量门；有限代理或 null residual 也不能替代真实输出。

## 科学和冷验仍须真实闭合

固定 48 fresh F64 VJP、2304 新 Gram、一个 LP/一个方向、λ∈{1, 1/2, 1/4}、24 树、288 真实 κ 坐标全部保留。两类代理 flag 不短路实际三点。原 H/S filter 与 H/S/norm/lambda 排序不变；0 heldout、0 objective arm、0自动采纳。

冷验仍是独立过程重新加载全部三个实际 checkpoint，构造全部 24 树和 288 行，核完整 archive/assessment/endpoint/decision 与三份不变性报告。COLD_INPUT_TEMPLATE 的 11 个真实运行字段仍为空，不能提前填成功。

ROOT 对本回归、新生产、独立冷验和最终接受分别执行和接收。任何一环 incomplete/unknown/失败都保留原状态；此静态包没有 θF 或部署结论。
