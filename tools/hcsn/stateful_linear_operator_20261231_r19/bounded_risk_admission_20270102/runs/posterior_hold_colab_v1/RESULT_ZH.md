# 共享漂移后验保持控制器：Colab 资格 V1

日期：2027-01-02。固定科学运行 1 次，HeptaRuntime 路由 Google Colab CPU。原科学 **4383/4383** 检查通过，独立原件回读 **5383/5383**。完整记录见 [SUMMARY.json](SUMMARY.json)、[READBACK_VERIFICATION.json](READBACK_VERIFICATION.json) 和 [HCSN_POSTERIOR_HOLD_V1_RESULTS.zip](HCSN_POSTERIOR_HOLD_V1_RESULTS.zip)。

本轮资格将共享漂移观察、实际动作统计、后验区间与原根混合风险预付账本组合起来。结论限定于准确观察模型及冻结有限输入；输入并未证明来自真实设备，实际动作执行也未观察。本件没有声明原 count/pair J 改善。

## 固定输入与原件

21 份科学来源保留原字节，包括此前 17 份观察来源及其 freeze；没有重跑旧质量积分、原梯度数值积分或优化器。本次组合协议首次固定自己的九组 ε；此前观察面板没有风险门，旧实验 ε 未被修改。

| 对象 | 固定身份 |
| --- | --- |
| 组合候选 | blob a408b00c0b34cf4ccb26772a7e2dc91a2e88a13f |
| 独立 driver | blob ab345567fb38fdc6d1f3bb34dcbab26eb389d8b3 |
| 协议 | blob b50187e8c8375c8d4200074d5aad67706d3231ac |
| 21 源 freeze | blob 71c7b9539fbfb10170aa002f92030055c7c985dc；SHA256 430e6e9b3ab8cb0f280b7d88c326f2903ba4d29a8e09f195dbb52c4d5d4228d9 |
| 单文件包装 | 125073 B；SHA256 197e5a6a4037c2dc25b70daa2220bfc72079438961e793c71d7fb0429cb8b538 |
| 输入 ZIP | 77477 B；SHA256 d012c4518dcb7c6494c2013e8fc7ab8d02fb9ce5e876313a609c70520f5152e6 |
| 原结果 ZIP | 497785 B；SHA256 c3857ba648d0071315dff5f1a63fdd2b3edb50ba8ec6d3041c64fa90c63118be |

结果 ZIP 的 18 个成员保留全部操作前后状态、拒绝、检查、原参考值、科学 stdout/stderr、依赖环境、实际限额和前后来源 ZIP。回收逐块校验固定版本的八个二进制块，并核整包 SHA256、CRC 和文件清单。源前、源后 ZIP 逐字节一致。

[FROZEN_SOURCE_INPUT.zip](FROZEN_SOURCE_INPUT.zip) 保留 21 来源加 freeze 的 22 成员原层级：根下 implementation、partial_observation、count_potential.py，以及 partial_observation/posterior_qualification。没有扁平化父目录引用；规范归档路径与运行解析守卫均限制在本任务根内。部分单文件的发布不能代替此完整输入布局。

## 实际覆盖

| 项目 | 原结果 |
| --- | --- |
| 主配置 | 9：单 Cell 学习、共享二 Cell、初始等待、零资源坐标、结构零余额、零幅度、先验 0/1、零时域 |
| 成功构造 | 12：九主配置加拒绝、有限段和深拷贝隔离三个辅助对象 |
| 成功操作 | 36 prepare、36 close、18 个 +U 观察空档，共 90 |
| 实际动作 | 34/36 次 stored action 不同于 nominal；28 次正预扣 |
| 提前关闭 | 20 次，含 10 次零时关闭；其中 8 次有正预扣，均不退款 |
| 完整观察 | 44 窗口，含 15 条命中、所有 Cell 尾段与等待/reset |
| 直接密度参考 | 88 份，逐窗口 200/240 位完整 killed/hit 密度乘积 |
| 显式共享原语 | 24 份条件风险下界、136 份梯度积分记录 |
| 拒绝 | 58：22 构造拒绝，另 36 条完整前后状态相同的普通拒绝 |

精确 QP KKT、最小 binary64 向 +U 舍入、实际存储动作费用和 S/A 观察统计均独立回核。等待不增加活动时钟，reset 位移不进入连续位移；动作来自 pending 或原 +U，不使用 nominal 伪造已执行动作。零幅度保有正余额但动作/收费为零；零余额保留 +U；零资源坐标收费系数为零但仍能提供共同环境信息；零时域没有伪造观察。

九主配置全部到原截止。下表仅作近似显示，精确根区间和有理账本见 [PROFILE_OUTCOMES.json](PROFILE_OUTCOMES.json)。

| 主配置 | 原 ε | 根上界约值 | 累计预扣约值 | 剩余约值 |
| --- | ---: | ---: | ---: | ---: |
| single_learning | 0.9 | 0.0647100403884 | 0.647349718699 | 0.187940240913 |
| shared_pair | 0.9 | 0.0910968042890 | 0.626899976676 | 0.182003219035 |
| initial_refractory | 0.9 | 0.0780646026724 | 0.636999932929 | 0.184935464399 |
| zero_resource_coordinate | 0.9 | 0.147606711840 | 0.583104798324 | 0.169288489836 |
| structural_zero_balance | 0 | 0 | 0 | 0 |
| zero_caps | 1 | 0.285375882006 | 0 | 0.714624117994 |
| prior_zero | 0.9 | 0.0689547826134 | 0.644060043475 | 0.186985173912 |
| prior_one | 0.9 | 0.246090956018 | 0.506779509086 | 0.147129534896 |
| zero_horizon | 0 | 0 | 0 | 0 |

## 风险和参考的边界

本账本采用段首真实后验与各环境全状态梯度积分的条件期望上界。最大结束时刻先确定、全额预付；实际停止可提前，但不退款。累计账单逐路径受余额约束；真实风险漂移的比较使用条件期望与 tower property，不能改称每条实际路径漂移的上界。根 ε、δ、资源规则与绝对截止均不因观察更新而重设，余额不补款。

最大保存后验宽度为 5×10⁻¹⁰⁰；200/240 位后验点最大差约 7.70113728792×10⁻²⁰¹。原 10⁻¹⁸⁰ 精度差门及 10⁻⁶⁰ 宽度门未放宽。高精度参考本身不是严格误差区间；两次精度接近也不构成一般严格误差证明。

floor/gradient/outward 层继续保持原冻结信任边界。回读没有重新评价任何密度或旧积分，只核已有参考的表达、身份及精确代数。保存小数的乘积核对使用相对 10^(−dps+6) 序列化容差，该容差不改变原候选区间或原精度判定门。

## 回读初稿修正

只读回核 V1 在 381 项中通过 380 项后停止：索引仅列活动记录，遗漏原参考保存的 wait=1 因子。直接读取原件确认两个环境的等待因子均为 1 后，V2 补齐完整等待索引，并新增双环境因子等于 1 的核对。未修改科学来源、协议、结果或阈值，没有重做科学。

[POSTERIOR_HOLD_SAVED_READBACK_V1.zip](POSTERIOR_HOLD_SAVED_READBACK_V1.zip) 同时保存两版脚本、V1 原失败与检查记录、V2 全部检查和 [SAVED_READBACK_CORRECTION_NOTE.json](SAVED_READBACK_CORRECTION_NOTE.json)。四项对象隔离突变断言保留为原科学证据；回读未伪称重做突变实验。

## 实际资源与释放

| 项目 | 原回执 |
| --- | --- |
| 科学墙钟 / CPU | 4.778010777 s / 4.768175261 s |
| 子进程峰值 RSS | 41488 KiB |
| 科学前准备墙钟 / CPU | 0.523553353 s / 0.441376334 s |
| CPU / 地址空间 | RLIMIT_CPU 180/180 s；RLIMIT_AS 1073741824/1073741824 B |
| 单文件限制 | RLIMIT_FSIZE 67108864/67108864 B，即 64 MiB |
| 子进程 / 请求墙钟 | 210 s / 240 s |
| provider artifact 总额 | 32 MiB，与单文件 64 MiB 不同 |
| 目录预算 | 512 MiB，周期观察逻辑字节，非文件系统 quota |
| 归档前目录观测峰值 | 3982963 B |
| 环境 | Python 3.13.18、mpmath 1.3.0；87 份包来源前后相同 |

限额在科学导入前和 finally 后均读回，见 [CHILD_LIMITS.json](CHILD_LIMITS.json)。未声明 cgroup 强制，未现场安装或切换依赖。profile 名中 600 秒是 profile 上限，本请求为 240 秒。[PUBLIC_EXECUTION.json](PUBLIC_EXECUTION.json) 保留不同约束的范围。

runtime、kernel、science、release 均提交一次，原路由 COLLECTED、owned release 已 released。完整日志与 ZIP 已保全。两次只读 SSH 中断保留原回执，后续只查原 job/固定文件版本，没有重派发。

本任务独有源码目录核对身份、两文件 SHA256 和四原操作 inactive/dead 后删除，共 125453 B；后继独立查询确认不存在。没有清理其他任务或重放旧 UNKNOWN。原路由状态及收集原件继续保留；公开终态见 [PUBLIC_RESOURCE_CLOSURE.json](PUBLIC_RESOURCE_CLOSURE.json)，含账户和安装路径的完整原回执单独保存在私人 Library。

已闭合的是此准确观察模型下的有限组合资格及本次资源生命周期。真实观察来源、物理执行、漏失/噪声观察、一般未知物理、完整原费用优化和全局部分观察解析 FBSDE 仍需各自证据。风险预付账本不依赖错误的全状态对数线性化。
