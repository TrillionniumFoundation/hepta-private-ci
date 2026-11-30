# 跨实验室放电预测：EPFL 源模型和 31 名 Allen 人体供者

在 EPFL 皮层神经元的噪声刺激数据上拟合后，指数移动壁算子的 5 ms 放电预测迁移到 Allen 人体供者时，负对数似然高于同输入固定壁。随后用第一批人类供者直接写入概率校准表，在另外 16 人上把移动壁的负对数似然从 0.22127 降至 0.11040。简单的人群发放率得到 0.10905。两次事先定义的物理模型对照都未通过双重优势判据。[首次预测协议](PROTOCOL.zh.md) · [二次校准协议](CALIBRATION_PROTOCOL.zh.md)

## 原始记录、因果输入与参数锁定

EPFL 2007 年 Challenge A 使用受控噪声电流刺激并记录实际胞内膜电位，每种刺激重复四次。本次只读取公开 training 目录里的实验电压和注入电流，从电压上穿 −20 mV 定义源事件。档案另含参赛程序生成的测试尖峰，本分析完全不使用那些输出。按刺激编号，00、04、05、06、08、09 的 24 条记录提供 31,870 个拟合窗，其中 9,896 个含尖峰。源内评估留出刺激 11、12 的全部重复，共 10,625 个窗、1,151 个阳性窗。源拟合阳性率 31.05%，两种留出刺激等权后为 10.84%。源记录的刺激重复不能当作独立供者。[官方挑战](https://lcnwww.epfl.ch/gerstner/QuantNeuronMod2007/challenge.html) · [官方原始 ZIP](https://lcnwww.epfl.ch/gerstner/QuantNeuronMod2007/dataA.zip) · [作者的电流单位与 5 kHz 采样](https://lcnwww.epfl.ch/gerstner/PUBLICATIONS/Jolivet08.pdf)

Allen 记录使用已知的 Noise 1、Noise 2 注入电流和原 NWB 里的审定尖峰，利用此前两批互不重合的人体供者。每窗输入包含已经完成的电压、电流、已发生尖峰历史，以及该窗的计划刺激电流。这样可在真实硬件刺激给定时预测下一窗的条件放电概率。模型不会看到预测窗内的膜电压。每窗由上一次实测电压重新计算裕度，此处考查的是条件预测。自主生成整段电压、辨识内生壁生理机制和毫秒级逐尖峰时间是另外的目标。[Allen 实验协议](https://brain-map.org/support/documentation/cell-types-database-physiology-and-morphology)

两种壁模型都拟合相同的初始裕度 \(x\)、基线漂移 \(u\) 及电流增量系数 \(c\)。固定壁把增量加入漂移；移动壁采用已观测随机端点的条件核，其条件特异波动同时缩小为 \(\sqrt{1-c^2}\)。EPFL 拟合的 \(c=-0.90344\)，条件波动为 0.42871。移动壁的裕度截距达到预定上界 5，固定壁的对应值为 4.9785。全部有参数模型都取得优化器收敛返回码。拟合后先发布完整参数，才计算人体外部得分。源族与目标族的刺激分布、供者以及事件定义都有差异，结果衡量这些差异并存时的实际迁移。[源参数封存提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/8455455918c6e50ca3a33ec429597d8ad5a18030) · [完整源拟合与参数](source_models.json)

## 第一次检验：保持 EPFL 权重，零目标标签拟合

第一批 Allen 15 人共 54 条扫线、97,368 个有效 5 ms 窗、2,008 个阳性窗。以下均按供者等权。实测平均放电概率为 2.037%。

| 方法 | 源留出 NLL | Allen NLL | Allen Brier | Allen 预测阳性率 |
|---|---:|---:|---:|---:|
| 移动壁条件首达 | .28178 | .20058 | .04262 | 5.241% |
| 同输入固定壁 | .26909 | .15531 | .03868 | 6.068% |
| Gamma 更新 | .32640 | .22506 | .04588 | 5.992% |
| 同输入逻辑回归 | .25727 | .15695 | .03923 | 8.386% |
| 源拟合阳性率 | .45826 | .38806 | .10414 | 31.051% |

移动壁减固定壁的配对 NLL 为 +0.04527，97.5% 供者自助区间 [−0.00149,+0.10909]；移动壁减 Gamma 为 −0.02448，[−0.13057,+0.02706]。对两种比较，分别均有 5/15 人的移动壁 NLL 较低。平均预测阳性率更接近观测并不保证逐窗概率更准确。本组移动壁平均率最接近 Allen 人群，但固定壁和逻辑模型的逐窗 NLL 更低。[每个供者、所有五臂及配对区间](external.json)

## 第二次检验：先用人类数据直接写概率，再换供者

第一次检验之后，用其 15 人的标签拟合每种已冻结编码器的概率映射。比较只根据源和人群阳性率调整赔率，以及直接分箱并保序合并的频率校准。后者每种模型最多 12 箱，按供者等权，各箱加 20 个全局发生率的伪观测；统计各箱阳性和总质量后直接求解，无需反向传播。四个非平凡编码器各形成 5 块保序概率。完整分箱边缘和概率先写入仓库，再评另外 16 人。新队列共 54 条扫线、97,362 窗、2,073 阳性窗，供者等权阳性率 2.284%。这些记录之前用于仓库的其他研究，本次没有用它们选参数或校准映射。[评估前冻结的校准权重](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/ae49595dd1c8979603dbd34556f8ea33fb358178) · [可直接装载的分箱概率](calibration_weights.json)

| 另外 16 人，供者等权 | 未校准 NLL | 先验校正 NLL | 直接校准 NLL | 直接校准 Brier | 直接校准平均预测率 |
|---|---:|---:|---:|---:|---:|
| 移动壁条件首达 | .22127 | .22617 | .11040 | .02234 | 2.027% |
| 同输入固定壁 | .16871 | .17329 | .11048 | .02237 | 2.022% |
| Gamma 更新 | .20515 | .20023 | .10926 | .02232 | 2.030% |
| 同输入逻辑回归 | .15569 | .13871 | .11117 | .02238 | 2.008% |
| 常数发放率 | .39003 | .10905 | .10905 | .02232 | 2.037% |

同样直接校准后，移动壁减固定壁的 NLL 为 −0.000076，97.5% 区间 [−0.002417,+0.002081]，7/16 人改善。移动壁减 Gamma 为 +0.001147，[−0.000593,+0.003195]，5/16 人改善。所有方法的平均预测率集中到接近 2%。第一批人体标签使校准对第二批风险尺度有明显价值；这两个队列没有支持移动壁独有的跨供者预测收益，也没有给出完整网络训练时间优势。[全部 16 人原始、先验与直接校准结果](calibrated.json)

## 独立重建与运行

EPFL 原始 ZIP 直接从官方地址再次下载，字节 SHA-256 与预注册值相同。Allen 使用原 NWB 文件编号、完整文件 SHA-256、扫线编号、采样率和预先绑定的分箱档案 SHA-256。恢复程序从原始电流取 5 ms 均值、电压取 5 ms 中位数，并按 NWB 审定尖峰时刻分箱。原始病例文件不必提交到仓库。需要 NumPy、SciPy 与 h5py。[NWB 重建脚本](recover_allen.py) · [第一阶段](transfer.py) · [第二阶段](calibration.py)

下列命令中的清单可从上游固定提交 9a7a6031b933a7baa1e8d62c59c8578c777d1d33 的 qualification/hcsn_prospective_walls_20261130/allen_voltage/ 目录取得。[15 人清单](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9a7a6031b933a7baa1e8d62c59c8578c777d1d33/qualification/hcsn_prospective_walls_20261130/allen_voltage/external-sources.json) · [16 人清单](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9a7a6031b933a7baa1e8d62c59c8578c777d1d33/qualification/hcsn_prospective_walls_20261130/allen_voltage/development-sources.json)

    python recover_allen.py external-sources.json data15
    python recover_allen.py development-sources.json data16
    python transfer.py fit dataA.zip source_models.json
    python transfer.py score source_models.json data15 external-sources.json external.json
    python calibration.py fit source_models.json data15 external-sources.json calibration_weights.json
    python calibration.py score source_models.json data16 development-sources.json calibration_weights.json --output calibrated.json

正式复跑从官网重新下载 31 份原 NWB，共 731,430,471 字节；31/31 份派生 NPZ 与原绑定散列完全相同。另从 EPFL 官方地址重取原 ZIP，再次拟合，源参数、15 人评分、直接校准表、另 16 人评分四份 JSON 分别逐字节一致。[原始文件与输出散列](raw_receipt.json)
