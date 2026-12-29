# 配对统计组件：唯一合成资格结果

## 结论与范围

新的五比较、三 cohort 配对数值组件通过了一次冻结的确定性合成资格。它关闭的是数值区间、配对平方、整数累计与输入绑定的实现门；没有完成原 512 世界重放，没有得到新独立 holdout，也没有评价或修改任何模型。

唯一作业为 1a2af48b4a1-d253-29ecf，key wsp25-3b67-pair-synthetic-component-q1，可信终态 succeeded / exit 0，stdout/stderr 完整持久化且 stderr 为空。源与协议原字执行，未调整断言或重复资格。

## 实际检查

| 项目 | 本次实际结果 |
|---|---:|
| 固定数学 pair / 原始记录 | 8 / 16 |
| 二点有限测度描述 | 128 |
| 完整坐标数 | 15,150 |
| 独立 Fraction functional 包围 | 121,200 / 121,200 |
| 独立 Fraction 平方包围 | 121,200 / 121,200 |
| Python 整数 vs Q32/u128 moments | 15,150 / 15,150 |
| 独立均值 / 方差标量 | 15,150 / 15,150 |
| 独立重建完整比较报告行 | 30 / 30 |
| 输入、拒绝与绑定检查 | 10 / 10 |
| 运行输入前后原字身份 | 27 / 27 |

两半先用 pooled 的共同网格与共同 candidate η 计算 functional，再以向外区间平均并单次累计。实际保留 D−A 三类交叉项见证。最容易核对的一项 calls：左分量 −5、右分量 2，真实 Y²=[(−5+2)/2]²=9/4；若错误地平均两个平方则得到 29/2。mean 与 risk 的精确分数见 q1/RESULT.json。

原始记录的 262,144 B 上限在 JSON 与 Fraction 解析前检查；记录原 SHA、pair_id、cohort、index/name 映射随后一同验证。拒绝 oversized、原字改变、错 pair、交换 cohort、质量为 2 的非法概率、源身份不匹配、缺 pair、重复 pair；一次累计失败后的实例进入 poisoned 状态。同时验证公开 binding 返回的 detached 副本不能改变内部绑定。

27 项 after 只涵盖本次实际运行输入：协议、qualifier、pair_gate、7 个数值与设计文件、fixture manifest 和 16 个 raw record。proof、diff、fixture builder 等审阅文档由启动器在执行前核全部 freeze 身份；不把它们误称为上述 27 项运行结束重核。

## 实际成本与边界

CPU 1.632421084 秒，内部 wall 1.772570962 秒，峰值 RSS 58,548 KiB。使用既有隔离 Python 3.11.15、NumPy 2.3.5；未导入 Torch。实际记录的 RLIMIT_CPU 为 [60,65]，RLIMIT_AS 为 2 GiB，RLIMIT_FSIZE 为 16 MiB。外层请求 1 CPU、512 MiB MemoryMax、nice19、120 秒；本次未另外捕获运行中 cgroup 值，不把请求字段当成独立的运行时 cgroup 证明。

以上只衡量这个合成算术资格，不能外推为 4,096 个真实世界的 PMF 或模型计算成本。没有新熵、真实世界、模型调用、模型策略 PMF、训练、LP 或 native 调用。合成记录不是 IID 数据，不具有物理费用/收益轨迹声明；所有人口资格与生产采用字段均为 false。

## 身份与审阅

- pair_gate.py：18,657 B / 91dd55be25e9470f9dc1f102ba4d4cb49edbb78b2bd39db0c6eb45fc98ef78e3。
- qualify_synthetic.py：21,185 B / 5f4098e32fc9e18b3e34bc67afc80652a42f7745f7265ac3db7285489a1ce089。
- SYNTHETIC_PROTOCOL.json：4,751 B / 05331cb2f16ee60dc3432502c82aea4a814308c5a7b4192873543726a14dd3ce。
- q1/RESULT.json：16,406 B / e7478a1318c38dfd36faaec75be00491737b14b6783ace913858cb81a6c8e627。
- q1/MOMENTS.json：1,189,231 B / bc7db604f8435750a0a95f674634b38a2c63bf098188a03af60bf0cefb623d16。
- q1/SYNTHETIC_NUMERICAL_REPORT.json：26,063 B / e3f5f3598658ce0ca0aa1e712726491f61b379cae430b284031b89aa5fc3c59c。

原 proof 的“每坐标双侧 EB”措辞已在 PROOF.v2.zh.md 更正为单侧 LCB，并用 Maurer–Pontil COLT2009 Theorem 4 的反射归一化和 §1.2 样本方差定义说明。原 ba89efeb 版本与精确 diff 保留；数值公式和资格没有因措辞修订而重跑。独立审阅记录为 INDEPENDENT_STATIC_REVIEW.zh.md（1,977 B / 9f82f97bdea3eda20c3dc13afd9c1d089de9bd57e6e0242a8de8a9de5ffa362a）。

## 尚未关闭的原实验物料

原 D 与 A 最终 1,272 B 参数、原 422,639 B 完整 PMF stream 仍未恢复。本次合成资格不能替代这些原件，不能测原 PMF 行的实际存储量，也不能把已有曝光结果变成新 world 结果。

E6 checkpoint 已按原 gzip SHA 恢复；原核心 source closure 已从固定旧文件逐字复制，原历史生成器及 v1/v2 runner 源也按已有 Git/冻结 SHA 取得。公开 regret/budget-bias 结果给出的参数文件名、SHA、范数等不能推出 159 个参数，未据此反推或重拟合。准确术语仍为：D 含解析梯度与导数线搜索，A 为同 159 坐标的一阶 Adam；model-backward=0 不是严格无梯度优化。

未来真实配对实验还需独立冻结完整抽样、工件、逐行来源、异常处理及容量合同。固定候选 η 和全源网格的数学界保持；数学组件资格不承担原参数恢复、随机独立性、完整世界评估或 Laya 交易效果的证明。
