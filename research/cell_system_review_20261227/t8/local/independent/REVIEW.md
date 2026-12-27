# T8 独立保存结果核验报告

## 结论与边界

**唯一原始执行的保存数值与主行为出口通过独立核验，异常数为 0。**
核验状态为 passed_saved_numerics_with_explicit_lifecycle_gaps；该状态明确保留生命周期尾部覆盖边界，不宣称全生命周期净收益或一般 RSI。

本报告核验的 attempt 为 222d-T8-primary-1，执行方式为 local-bounded，冻结提交为
60366fd8c451991e185c54c8b2bdc4eb9c125439，study 源锁为
04d99f3b5edf6d5a0b599ecf179c6f3e8fd0d358bb8b84e0d1c540d3a8f3deb2。

原始归档为 702,173 bytes，SHA256：
374b297519cb46ce18eda6474d6b2b8708759132511eca3b01ef54b0936fd5f7。
唯一 binding 的 SHA256：
34a539dbaf804bc5f8f8bdb75ce7001746cd8f81ce67231ae8fc5c6877111dd1。

此次独立核验没有调用 study fit、evaluator 或 guard helper，没有生成新 world、随机样本，没有运行 native，也没有重跑科学尝试。所有原输入在核验前后保持相同 SHA256。

## 主行为结果

24/24 族同时满足：

- guard 与 baseline 的最终 Q32 坐标完全相同；
- 完整接受状态序列完全相同；
- guard 候选序列为 baseline 的数值前缀，浮点字段按 binary64 位值比较，包括 signed zero；
- 每次实际 guard 停止具有独立核验的严格曲率与梯度界；
- 被略 baseline suffix 的每条 before/after 状态均保持 guard 终点，接受数全部为 0。

本次共有 24 次实际 guard 停止。baseline 和 guard 各接受 203 个候选；
baseline 拒绝 672 个，guard 拒绝 62 个。guard 少执行 610 个候选和
1,220 次 native 调用，保留 530 次 native。相对本次 baseline 的
1,750 次调用，减少 122/175，即约 69.7143%。

这些是**本次实际在线执行与原日志的比较**，不再只是旧 T7 保存轨迹上的后验可省调用。不过，新 seeds 仍是同一 24 族目录和三点支持上的新 draws。此结果不改写旧 T7 的 20/24 或 23/24 结论，也不把新 draws 称为新任务族。

| Arm | 候选 | 接受 | 拒绝 | 实际 native | 完整 fit CPU 秒 | 完整 fit wall 秒 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| baseline monotone_backtracking | 875 | 203 | 672 | 1750 | 21.825731018 | 65.535213155 |
| armijo_a_guarded_backtracking | 265 | 203 | 62 | 530 | 7.173112917 | 23.468311175 |
| fixed_monotone_gate | 200 | 176 | 24 | 400 | 5.023135563 | 16.756364633 |

guard 行已包含最终 guard close；proof、首次 helper 导入、逐次计算、
缓存记录及 proof/check/fsync 均位于已计费 fit 窗口内，没有再次加总。

本次 guard 相对 baseline 的已记录完整 fit 差为：

- CPU：-14.652618101 秒，约减少 67.1346%；
- wall：-42.066901980 秒，约减少 64.1898%。

24/24 族的单独 fit CPU 和 wall 均更低，未发现需隐藏的无收益或成本增加族。
这些是一次本地顺序执行、按族轮换 arm 顺序所记录的窗口比较，不是跨硬件或多次独立性能复现实验。

## 实际核验覆盖

| 项目 | 实际完成 |
| --- | ---: |
| 完整 fit | 72 |
| 保存候选判决 | 1340 |
| native intent/return 事件 | 5360 |
| 独立整数 oracle 核验的 native 返回 | 2680 |
| 严格 int 非 bool 字段检查 | 57700 |
| 保存 world 系数构造核验 | 1056 |
| 实际独立 world/policy 计算 | 2592 |
| 独立 dataset-state | 936 |
| 曲率 world 证明 | 72 |
| 二阶 AD 层转换 | 720 |
| Fraction 局部区间包含 | 3168 |
| 严格 guard 判决 | 289 |
| 不同 state/G 检查 | 227 |
| 同一 fit 内 cache hits | 62 |
| 有向区间基本操作计费 | 13512 |
| assessment 评分引用 | 3072 |

72 个实际 distinct training coefficient world 全部取得正曲率下界。
每族使用原十二个训练样本的真实重数，未将 unique worlds 等权替代原样本。
每层保存 y、d、h、kappa 区间均经独立 Fraction 局部包含检查，
全盒端点、最终 H 上界、正 kappa 乘积下界及向下均值均已复核。

G 使用原 current_bound 的 binary64 端点，并由独立 action-expanded
全模型的两个 partial 之和验证包含。每次判决严格验证

\[
(9/16)\,\max(|G_{\rm lower}|,|G_{\rm upper}|)^2/(2\mu)<10^{-12}.
\]

等号不能停止；未取得正曲率证明时必须继续原算法。
本次 24 族均取得证明，实际没有触发未证明 fallback。

所有 2,680 个 native 标量返回均与独立整数 oracle 一致；未发现未知 intent、
漏计、重复 range、bool 冒充整数、超预算或未匹配返回。
每次 accepted gate 的精确改善与正方向条件也通过独立完整模型核验。

## Assessment 与质量解释

全部 72 fits、候选、proof、guard、native 和成本文件与 preassessment barrier
哈希一致；冻结源码中 assessment 只在该 barrier 之后生成。
这是保存日志及固定控制流支持的先后证据，不是独立数据托管。

三臂在 24/24 族中相对各自初态都有正 assessment gain。
guard 与 baseline 的 assessment 值逐族相同，均值 gain 为
9.237132292070119e-7；两者完全相同来自相同 endpoint，
**不能解释为 guard 提升任务质量**。fixed gate 的所有结果也完整保留。

保存系数从实际 jitter 与预定构造独立核验；没有重放 PRNG。

## 成本与生命周期

核验器 v3 在读取科学数据前锁源，唯一修改的函数是 verify_cost_records。
原 v2 和所有预检字节保留。v3 将本地执行与独立进程归档分开：

- inner child 完整 CPU：34.777690 秒；
- inner child launch/wait wall：106.989271739 秒；
- 外层 children user/system CPU：36.228744 秒，已包含 inner child 与 launcher；
- 外层 supervisor CPU：1.239959028 秒；
- 独立 packaging CPU：0.185753913 秒；
- 独立 packaging wall：0.223182084 秒。

不重复加 inner child 的测量前缀 CPU 为：

\[
36.228744+1.239959028+0.185753913
=37.654456941\ {\rm seconds}.
\]

外层 active wall 窗口为 107.570149872 秒；另列 packaging 后，
两个 active 窗口之和为 107.793331956 秒。
inner execution 结束到 packaging 开始的实际 gap 为
46.36945199966431 秒。该 gap 独立保留，未当作算法训练时间，
也没有与可能重叠的外层尾部窗口重复相加。

finalization 已按原 inner EXECUTION.json 和原 outer EXECUTION.json 的
SHA256 绑定；打包时间顺序、实际差值、非负成本和 archive bytes/SHA256
均通过核验。没有把两个独立进程伪装成同一个贯穿的 launcher 时钟。

仍明确未包含在这些 prefix 内的范围是：外层 supervisor 最后的收据写入、
packaging 测量窗口之外的进程工作、finalization/binding 最终写入、
远端发布及随后收集。因此不声称完整生命周期的净收益已经证实。

独立核验本身另行计费：完整 checker child CPU 为 19.188832 秒；
review supervisor 观测到 child 退出的 wall 为 29.070066522 秒。
核验预算 CPU180/wall300，没有扩大，也没有再次运行科学尝试。

## 每族完整主出口

| Seed | baseline 候选 | guard 候选 | 少调用 native | 被略 suffix 接受 | 主出口 |
| --- | ---: | ---: | ---: | ---: | --- |
| 278001 | 31 | 5 | 52 | 0 | 通过 |
| 278002 | 31 | 5 | 52 | 0 | 通过 |
| 278003 | 31 | 5 | 52 | 0 | 通过 |
| 278004 | 31 | 5 | 52 | 0 | 通过 |
| 278005 | 31 | 5 | 52 | 0 | 通过 |
| 278006 | 31 | 5 | 52 | 0 | 通过 |
| 278007 | 31 | 5 | 52 | 0 | 通过 |
| 278008 | 32 | 10 | 44 | 0 | 通过 |
| 278009 | 36 | 10 | 52 | 0 | 通过 |
| 278010 | 36 | 10 | 52 | 0 | 通过 |
| 278011 | 36 | 10 | 52 | 0 | 通过 |
| 278012 | 36 | 10 | 52 | 0 | 通过 |
| 278013 | 36 | 10 | 52 | 0 | 通过 |
| 278014 | 36 | 10 | 52 | 0 | 通过 |
| 278015 | 36 | 10 | 52 | 0 | 通过 |
| 278016 | 36 | 10 | 52 | 0 | 通过 |
| 278017 | 42 | 16 | 52 | 0 | 通过 |
| 278018 | 42 | 16 | 52 | 0 | 通过 |
| 278019 | 42 | 16 | 52 | 0 | 通过 |
| 278020 | 43 | 22 | 42 | 0 | 通过 |
| 278021 | 42 | 16 | 52 | 0 | 通过 |
| 278022 | 42 | 16 | 52 | 0 | 通过 |
| 278023 | 43 | 22 | 42 | 0 | 通过 |
| 278024 | 42 | 16 | 52 | 0 | 通过 |

## 证据与复现入口

完整机器报告：saved-review-1/REVIEW_RESULT.json，1,716,642 bytes，
SHA256 e0fda8609a14ed5a05be21d55dc5d5e2d6c356f40c53a0d1847ba6d31a7e94b6。

执行收据：saved-review-1/EXECUTION.json。
原始 stdout、stderr、EXECUTION_PLAN.json 一并保留。
实际使用的 checker 为 verify_t8_saved_results_v3.py，95,149 bytes，
SHA256 5ac787cc601d949252b9439f5572f157d22abd6837c1d6775607ae5a153c0a7a。
其源锁为 REVIEW_SOURCE_LOCK_V3.json，SHA256
7b36898b1efa743b3d8262fe9d8e0241f8d1527c8f91407a3c1d85d379f35116。

原数学 core SHA256 为
6364cc51fe5c4614947cd69b2853919cc0c3db9cb1f79566f216ee145b69c8b7。
固定 plan、数值门和所有预算与 v2 保持不变。
v3 在实际结果核验前通过同一组固定代数/AST 预检，见 preflight-3。

本报告只支持该有限、已知、tied 两状态模型上的行为保真与记录窗口效率结果。
没有新增 production acknowledgement，没有采用到 Agentd 生产路径，
没有一般 agent 质量、仿生有效性或真正 RSI 的证明。
