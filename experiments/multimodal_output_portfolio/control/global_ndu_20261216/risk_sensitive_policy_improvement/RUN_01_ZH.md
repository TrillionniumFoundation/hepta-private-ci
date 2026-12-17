# 固定环境 policy improvement：单次有界验收回执

## 运行身份

冻结源码为 verify_policy_improvement.py，Git blob 8c4a8ecb80d2fd85a2f109c98fe407d4591d5b42，21,951 bytes，SHA-256 为 8856a3bbe28d9b58edb0c93bf7646cf7cf44961408cca34266f303e28a006079。执行前后源码身份一致。

父任务完成源码审阅后，授权唯一一次固定 cohort 的标准库工程运行。run_count=1，exit_code=0，7 组验收全部通过；没有改输入、调容差或再次执行。

| 项目 | 实际记录 |
|---|---|
| Python | 3.12.16 |
| 资源合同 | 单 CPU affinity、256 MiB 地址空间、10 秒墙钟、10 秒 CPU rlimit |
| 监督器墙钟 | 0.11756647299989709 秒 |
| 子进程 user + system CPU | 约 0.115427 秒 |
| 峰值 RSS | 13,824 KiB，约 13.5 MiB |
| stdout / stderr | 正常摘要 / 空 |
| RNG / training / scientific trials | 0 / 0 / 0 |
| 自然模态执行 | 0 |

## 实际检查与结果

1. 五条完整结构路径的直接期望与 Bellman 倒推一致；八个确定性策略全部枚举并保存各自五条路径，包括零概率分支。
2. 旧 partition 为 19/16，一次 Gibbs 更新后的 partition 为 134/135。正权重 performance difference 精确为 -421/2160；误用普通 occupancy 得到 -23/135，二者确实不同。
3. 以每组 Khat 为中心的四组宽区间，tight gate 结果为 true、true、false、true，simple gate 为 false、true、false、false。第三组 worst margin=1/48，被明确拒绝。所有区间顶点、矩形最大值、原策略 fallback 与窄区间均保留。
4. Jeffreys 恒等式、三点 KL 恒等式、比较动作界及逐状态 forward-KL 投影的通过/失败案例，在 Decimal 80/120 位分别成立。
5. 估计误差 e=1/10、1、2 的精确最坏情况分别呈现改善、相等和退化；共享投影例的训练 KL loss 虽下降，实际 root partition 却从 2 变为 94/45，展示了需要逐状态验收的原因。
6. 全八策略的最优 partition 为 3/4。旧策略、新策略和最优策略的统一 rho 传播界分别为 15/16、7/27、0；真实 partition gaps 分别为 7/16、131/540、0，均在界内。
7. eta=0 时 partition tilt 为原策略；独立的 reward tilt 得到 (2/3,1/3)，期望奖励增加 1/6。80/120 位对应指标的最大差为 4.861918888883626124827180722949038192031e-80，小于预声明阈值 1e-70。

该结果验证本有限树和固定代数 cohort。它不等同于连续 Hepta 状态的全域 policy improvement，不证明 147 参数图的真实质量改善，也不提供真实 sampler 的置信区间覆盖率。

## 完整原始产物

| 原件 | Git blob | Bytes / SHA-256 |
|---|---|---|
| verification.json | 5a34b36d5dfb475f665d40e562e5bbb74b8a7f11 | 55,321 / 350aff4807074fb1fb330db82a07ecfc749e55c13c113ff8aa7cb70c46ec621f |
| run_receipt.json | dc52ac7deb9b314d917b839ad54cc85193163348 | 3,071 / aba48f5cb9ab59b3dd5ea7a40da940572fc41ecd6968908b4fb0af99abc8aa95 |
| stdout.log | 9fd00ff0948bdf1bd956b5c8db4c3e9e953bf4d0 | 204 / 49b054df02d2f644e294178476f94851ed59a130d9dffea4ff9664bef35da6d2 |
| stderr.log | e69de29bb2d1d6434b8b29ae775ad8c2e48c5391 | 0 / e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 |
| launch_manifest.json | c53f51a4a12b1f20c58aa19d4007fd5b34dd6abc | 1,191 / bdcf30b15ff0f3c3d6c8abdac2f2b2438ed29d80e130278f29e4dd3788bf10a0 |
| started.json | ae100b748d9a9436c7bded0c950cf3d05558c29d | 250 / cbb47971654f9609e91db080bf454088f44a25550e6dc4713d1442dcf7d5508a |
| run_policy_oracle_once.py | ac9d57149662cf794fb1fae25ca6596e73d839af | 5,673 / 89208b51278cadabccf990307b1cb75eec2177f0d399032aa686146ba7bfae59 |

各 Git blob 由磁盘原始 bytes 上传并与本地 Git-object SHA-1 对照；完整 JSON 不是按摘要重建。运行目录为 /tmp/hepta-risk-policy-improvement-20261216-v1/run_01。

本回执不包含 actual just fmt 或仓库 CI 的通过结论；那些检查有独立来源和状态。
