# 标量 NDU 最优控制：80 案例实际资格

原先仅有解析归约和源码的直接控制器，现已完成一次冻结菜单的独立资格：**80/80 案例、1233/1233 检查通过**。所有成功与失败路由记录分别保留，科学入口只执行一次。

## 验证了什么

对应 main `31d260c8bfb49391f11be8cf73d928e331c7e391` 的同质四生成过程、两日期、完整八事件非 entropic NDU 问题。解析消元给出完整20维 early/late策略；参考仍独立计算全部20维，而不是只验证对称子空间中的两变量公式。

- 62 个完整配置：原24训练、36已公开开发、known regression和合法高价边界。
- 12 个阈值例，包括 α=2^-40、2^-600 的稳定分支。
- 3 个活动集/接缝例，3 个 K=1/2/4 小网格对照。
- 124 个预定20维 SLSQP起点、1240 个独立梯度差分坐标、38998 个支撑顶点。
- 2677 次独立完整策略价值、13448 次实际 Brent求根请求。

完整计数、运行身份和原始结果索引见 [RUN_SUMMARY.json](RUN_SUMMARY.json)。

## 关键观测

| 指标 | 本次最大观测 | 原固定门 |
|---|---:|---:|
| 候选完整20维 Γ 绝对值 | 3.341632526243643e-13 | 3e-9 |
| 穷举支撑与原聚合 Γ 的差 | 0 | 3e-11 |
| 完整梯度链差 | 8.881784197001252e-16 | 3e-10 |
| 独立20维差分误差 | 1.1256590885105888e-10 | 4e-8 |
| 候选与 SLSQP 价值差 | 1.2434497875801753e-13 | 3e-8 |
| SLSQP 自身 Γ 绝对值 | 4.045035631797256e-7 | 8e-6 |

本次0模型forward、0backward、0训练。science为原记录的1.909139305秒，单次owner为2.124970512秒；这不是匹配工作量的硬件速度比较。数值结果是冻结有限菜单的F64证据；完整实数全局性来自相应凹性/单调性证明，舍入区间保证仍单独处理。

## 资源与原件

首先使用正常 HeptaRuntime 路由：Colab返回 NO_READY_ACCOUNT / ACCOUNT_OR_REQUEST_BUSY，Kaggle返回ready=false/authenticated=false及HTTP_ERROR，两处均未进入科学入口。随后使用ROG已有Python3.14.4、NumPy2.3.5、SciPy1.16.3，未安装依赖。H请求600秒、CPU100%、MemoryMax2GiB；没有将ROG执行写成Colab成功。

原ZIP的14个固定版本数据页已全部回收，完整SHA及最终远端身份相同；87件成员逐一核size、SHA256、CRC及压缩size。原83件科学产物、父审计、双流和SOURCE_FREEZE完整保留。

- 完整归档：[Hepta_NDU_Scalar_80_Case_Evidence_R342.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-1b8dba4c0ad88191b25bf780228786c4_8da960a3c0b48191a74898256d846263&account_id=personal)
- ZIP：889985 B / `c0a0a61f0e9c95a5840b7565ee5064013252d1d5c62104b41dbbed6d702bc278`。
- 原QUALIFICATION：262238 B / `da9dcbc9fcdc7fc4b4252ebcd0451f7aa96eba4ed1d353ff362a87f7ee870b5f`。
- 源码：[scalar_recourse_v1](../../../experiments/multimodal_output_portfolio/scalar_recourse_v1/)。

此结果闭合了上述固定模型的直接推理控制器资格。七参数value VJP、异质/多目标控制、encoder非零初态和真实四媒体模型各有独立问题定义与资格；它们的状态不会由本次80-case通过自动继承。
