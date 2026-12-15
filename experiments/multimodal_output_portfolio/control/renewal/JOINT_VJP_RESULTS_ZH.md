# 联合 reset law 八参数梯度：实际验证结果

已按 [冻结协议](JOINT_VJP_PROTOCOL.md) 一次实际执行，全部预定门通过。
这是常系数 reset 条件 law 的数学/数值成果，没有训练或修改任何生成器。
推导见 [完整联合链式与中心 entropy 公式](JOINT_LAW_VJP_ZH.md)。

| 验证项 | 实际执行 | 结果 |
|---|---:|---|
| count reward/eta 导数 | 96格，384个90位双步长差分 | 全通过 |
| 联合8参数导数 | 48格，768个90位双步长差分 | 全通过 |
| 原漂移联合密度积分导数 | 8格，128个双步长差分，积分128/256阶 | 全通过 |
| r=qb Gaussian约束切向 | 16格 | 全通过，未把独立barrier偏导误设为0 |
| r=q=0、非零reward导数 | 8格 | 全通过，J_r=E[N]、J_q=E[V]保留 |

1,152个高精度导数比较的最大绝对误差为7.644321094907586e-12；
144个高精度值的最大误差为3.557174356425763e-14。
原始联合密度积分的128个导数比较最大误差为2.0589945637361495e-8。
这些均按执行前的逐分量实数尾界加独立数值容限验收，没有事后放宽阈值。
实际覆盖zero-risk variance、zero reward、centered entropy、tilted mean四条数值分支。

近零eta的算法不通过两个O(1)值相减再除eta，使用已推导的中心entropy恒等式。
sigma/q/eta改变tilted drift、barrier/q改变有效count reward的链式项均进入实际实现。
全过程没有假定N与V独立，也没有对一个采样整数N直接反传冒充law梯度。

## 实际计算与证据

HeptaRuntime ROG唯一科学作业1a276521897-10ced-1af46：succeeded、exit0、
output durable；前置字节/compile预飞作业1a27651be08-10ced-1af42也成功，
预飞未计算任何科学格。预冻结源和实际输入字节绑定保持。

科学wall9.58684911893215秒，CPU9.538796645秒，峰值RSS89,481,216B。
运行于Python3.14.4、NumPy2.3.5、SciPy1.16.3、mpmath1.3.0，单CPU线程。
实际55470次高精度CDF、430份参考概率表、2448次参考值，
6690816个原密度积分点；264次双积分阶值比较。
零神经Linear MAC、零训练步、零GPU时间不表示零总计算成本。
源上限300秒、外部330秒、CPUQuota100%、MemoryMax1GiB，均未触顶。

完整数据保留在 [joint_vjp_results](joint_vjp_results/)，包括1553572B的
analysis.json、1429B的summary.json和206B的partial.json。
原manifest SHA256为53e0e57509da23364da04d2a2a3e4b24faae95ae42168ba4e85b9e0f689c0948；
summary SHA256为fc183775e86d25d2d1e2d0a1a30c156c61947cc85ec6af98c61f5c0060dd45d4。
原始逐格参考、两个步长、尾界、容限、全部残差及运行成本均可复核。

实数级数尾界不包含F64舍入与特殊函数求值误差；有限高精度网格不等于全域机器数证明。
原密度积分有阶数/步长收敛检查，没有声称获得全域截断和quadrature认证误差界。
这一成果补齐固定一维联合payoff的训练导数接口，尚不闭合连续自适应Core、
多神经元联合分布、非线性decoder continuation、实际生成质量或全局训练最优性。
