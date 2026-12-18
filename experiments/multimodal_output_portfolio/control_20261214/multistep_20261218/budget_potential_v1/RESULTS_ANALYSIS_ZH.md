# 预算势变换：一次冻结协议的实际结果

## 1. 已完成的工作和可复核结论

科学源在提交 a9629157a68ac36a921380ed2c1b3925b4795c02 冻结后，使用已审 RUN_ONCE.py 唯一执行一次。240 个完整已知联合 law profile、9 个确定性策略/profile、8,160 条完整物理路径，共输出 2,892 项记录；16,090 次数值比较和 5,535 个布尔条件全部通过。最大绝对差为 6.861808021958838e-15，低于事前冻结的 2e-12。RESULT.json、完整 CASES 归档和原始进程收据是结果依据。

实际进程运行于 2026-12-18 14:37:59.944361–14:38:08.565734 UTC，exit 0，墙钟 8.634955952 秒，child user/system CPU 4.394986/0.331943 秒，峰值 RSS 18,520 KiB。约束始终为 90 秒墙钟、60 秒 CPU、512 MiB、BLAS 单线程；Python 3.12.16 和 mpmath 1.3.0 已准入。科学源前后 SHA 完全一致。没有模型 forward、训练拟合或新旧内容评分。

这闭合了有限 profile 中“正确预算势变换是否保持全路径原目标、其非负奖励是否确实控制指数 critic 续值权重、独立全路径读者是否同意”的实现缺口。它没有把有限数值核验提升为任意 law、无限时域、全 binary64 域或模型学习泛化的结论。

## 2. 与原全局目标的关系

对同一实际联合原子，物理预算满足 C>=0、0<=B'<=B-C，折扣 D∈[0,1]，收益 -lambda C<=r<=0，终端质量 q∈[-L,Q]。取 P(B)=lambda B+L，同时修改阶段收益和真实终端支付：

r_tilde = r+P(B)-D P(B')，
q_tilde = q+P(B_T)。

每条完整路径满足 R_tilde=R+P(B0)，因而同一初始状态的 CE 增加同一个确定常数，最优策略保持。所有联合相关性与风险推进 eta'=eta D 均保留；此变换不等于拆开 reward、discount、cost 和 quality 的边际分布。

本次结果中，原 U 与独立全路径参考的最大差为 3.262604446902214e-16，变换 U 为 4.573960666716339e-16。原 CE 为 3.769236665894125e-16，变换 CE 为 6.861808021958838e-15；CE 平移恒等式最大差为 6.661338147750939e-15。准确有理路径展开中的 telescope 差为 0。

240 个 profile 的参考 root 最优选择是 A 200 次、FINISH 36 次、B 4 次。原与变换实现的最优选择 ID 没有不同，实际所选完整策略的独立 CE regret 均为 0。这里的 ID/次数只描述预先构造的有限控制树，不能转述为真实多模态内容上的偏好或节省。

## 3. 权重控制得到什么，没有得到什么

原指数 critic 的传播系数为 D exp(-eta r)。在负运行收益下，该系数可以超过 1：本次 84 个 profile 出现此情况，所有原系数的最大值为 2.718281828459045。预算势给出非负 r_tilde，变换系数 D exp(-eta r_tilde) 的实际最大值为 1.0，符合已证明的非扩张界。

若进一步所有含未知续值的 D<=beta<1，才得到严格收缩。有限层误差界还需要可达域统一 residual，而不是只把这 2,892 个点当成 uniform residual。终端近似误差需按层数传播，不能默认为零。

变换 U 反演到 CE 仍有指数条件数；本次注册域 eta(P+Q)<=6.5，没有测试更大值的表示饱和。变换也会把相应线性平方损失变成带状态权重的损失，并不自动改善参数条件数。后续直接 CE/logmoment 工作独立冻结，不修改这次源或阈值。

## 4. 全部反例和边界都保留

- **漏终端势会改目标。** 指定例原 CE=0，正确变换 CE=2.25，遗漏终端修正得到约 1.25。因此不能只改变阶段收益。
- **不同初始预算不能直接比较变换值。** 原 CE 在 B=6、8 都为 0，变换 CE 约为 1.5、2.0。两者必须分别减自己的 P(B0)，否则把坐标平移误报成收益。
- **原系数可以超过 1。** 单独负收益例原系数为 exp(.5)=1.6487212707001282，变换后为 1。
- **联合 law 不能换成边际乘积。** 指定联合例 CE=0.3798854930417225，错误独立乘积得到约 0.17201106075713025；eta=0 的均值也从 1/2 变为 1/4。
- **D=0 保留真实费用。** 例中 cost=2、next budget=4，数值 child callback 次数为 0；物理预算先验证。这里是数学费用核验，没有冒称已执行真实模型 owner。
- **正的极小 slack 没有被静默裁剪。** 第一项使用准确 Fraction 处理，实际保留 2^-55 的正奖励，避免大项相减吞掉它。
- **六类非法输入均拒绝。** D0 超预算、预算退款、reward 低于合法下界、不完整质量、终端质量越界、把物理有理费用以 float 输入的情况均保留原 ValueError。

这些反例是预先冻结的检查，未根据运行结果追加或调整容差。

## 5. 资源路径的真实状态

优先云资源的流程没有转化为另一次科学派发。当前主机 run 前，root 明确授权使用先前本 session 正常 Colab 的 NO_READY_ACCOUNT/ACCOUNT_OR_REQUEST_BUSY 原件及 Kaggle HTTP_ERROR 报告作为 fallback 依据；当时新的资格 refresh 尚未返回。本地 PRIMARY_FALLBACK_DECISION.json 如实记载这一时间边界，未宣称当时最新云状态。

随后 runtime 代理明确：被中断的上一轮没有派发新的 Colab evaluate/plan、allocation 或 science，没有新云 key/job 需要协调，也不会再为这次已完成的科学任务派发云运行。Kaggle 的原始错误在本代理这里未独立复读，故没有将 parent 的报告冒称成本代理的实测。完整 primary 实际进程仍是唯一一次。

## 6. 完整记录和读取方法

原 CASES.jsonl 为 **8,712,013 字节、2,892 行**，SHA256：

5b9c92b881074fb540e4afaf5a0459aff40f8337e30efc1112b9e2aad7dea13c

确定性 gzip（level=9、mtime=0）为 **1,068,663 字节**，SHA256：

11d63620186be7fd863814b9d55c096134c36ad3df6febeccede5bb64d0b35ba

为遵守现有单 blob 大小门槛，仓内交付五个完整有序分块 CASES.jsonl.gz.part000 至 part004。它们是同一完整 gzip 的连续字节，不能分别解压。PUBLICATION_MANIFEST.json 给出全部 Git blob、大小与 SHA，COMPRESSION_RECEIPT.json 给出分块顺序及逐字节验证。

在 results_v1 目录可用标准 Python 读取；这个读取过程不重新执行科学实验：

~~~python
from pathlib import Path
import gzip
import hashlib
import json

parts = [Path(f"CASES.jsonl.gz.part{i:03d}") for i in range(5)]
packed = b"".join(path.read_bytes() for path in parts)
assert hashlib.sha256(packed).hexdigest() == (
    "11d63620186be7fd863814b9d55c096134c36ad3df6febeccede5bb64d0b35ba"
)
raw = gzip.decompress(packed)
assert hashlib.sha256(raw).hexdigest() == (
    "5b9c92b881074fb540e4afaf5a0459aff40f8337e30efc1112b9e2aad7dea13c"
)
records = [json.loads(line) for line in raw.splitlines()]
assert len(records) == 2892
~~~

原 CASES 本地保持未改。压缩归档脚本在已写好完整 gzip 和五个分块后，因一次 Path 下标笔误导致自己的拼接断言未执行；随后仅做只读拼接、SHA 和解压逐字节复核，全部通过。该归档错误已写入 COMPRESSION_RECEIPT，未重新运行科学程序、未修改任何结果，也没有删减案例。
