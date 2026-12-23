# 有限 DAG 递归 NDU：首次六项功能检查

## 已完成

[源码提交6afe18a5](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/6afe18a573d9441f52302c67b4af50aa99ddd4d6) 的原 `test_recursive_ndu.py` 已直接执行一次。唯一native任务 `1a2a4d9a383-d253-1605f` 实际 succeeded、exit0；stdout0字节，完整stderr818字节，六项均为ok。三份源码在执行前后逐字节及版本一致，无重试或追加检查。

| 检查 | 关键核对 | 结果 |
|---|---|---|
| 兼容风险时钟 | 嵌套值等于terminal矩7/8对应CE | PASS |
| 不同节点风险系数 | 递归矩25/32与相同终端分布的矩13/16确实不同 | PASS |
| 共享后继 | 两父路径的child cotangent累计为6.5，核/回报/β梯度符合手算 | PASS |
| 风险参数边界 | κ=0的期望、−Var/2右导数、最小正κ与最大允许风险跨度 | PASS |
| 混合DAG方向导数 | c、γ、κ、r、β、policy logits、kernel logits的共同方向，两个预定步长，误差门2e-7 | PASS |
| 输入域与拓扑 | 环、未知后继、可变支持、非法终端β、非有限/越界参数拒绝 | PASS |

一般接口计算固定有限条件图上的

\[
V_s=c_s+\gamma_s\operatorname{CE}_{\kappa_s,\pi_sK_s}
\bigl(r_e+\beta_eV_{child(e)}\bigr).
\]

共享child只前向一次；反传按拓扑累积全部父路径。返回策略与条件核logits、边回报、延续系数和节点参数的一阶cotangent。物理质量πK与风险倾斜w分别保留。这使不兼容terminal CE化简的递归配置也有直接的数值值函数/梯度接口。

## 实际范围

本次是六个手算和方向导数案例的功能检查；没有训练策略、寻找全局最优、调用LP、媒体模型或数据集。κ的稳定KL核、支持/数值域以及偏好参数不应被同一效用最大化任意降低的推导见 [README_ZH.md](README_ZH.md)。

原脚本只使用Python标准库，unittest报告0.002秒；这不构成大图、神经网络或推理吞吐基准。首次执行限时120秒、CPUQuota100%、nice15。原818字节stderr包含正常unittest输出，不是执行失败。

原冻结文档、模块及测试的身份，以及原日志字节身份均在 [FIRST_TEST_REPORT.json](evidence/FIRST_TEST_REPORT.json)；完整原native回执9,855字节、SHA-256 `b57764f4c3d6fddfe7ab9af501a4f20dcb5b45c47faf7efdfaeb048c32e3f433` 保留于原执行主机。原stdout为空，SHA-256为标准空文件身份；原stderr完整公开。记录与实际任务状态一致，没有将“测试计划”视为执行结果。
