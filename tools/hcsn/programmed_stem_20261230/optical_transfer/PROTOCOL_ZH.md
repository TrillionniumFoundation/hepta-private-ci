# 读取 USPS 之前冻结的光学迁移方案

先看公开说明与校验码，后取固定版本。主评价为 USPS zip.test 全部 2,007 条，按原序读取，绝不读训练集。Hastie 站原始 gzip 若不可用，用 CRAN 归档镜像的同名同一测试矩阵，不拼接、不择优。复核为已见 QMNIST 后五万的原序前 2,000 条（完整 test 的零基 [10000,12000)）。仅为光学单通道，不授权任何动作。

USPS 16×16 灰度由 [-1,1] 仿射到 [0,1]，行优先，不倒色，不二次拉伸，不先转 8 位。QMNIST 28×28 保留原有 8 位。两者按 mnist_replay/geometry.py 的 whole 整幅面积积分、height 按竖向二阶矩调等比缩放并平移两种策略各自输出 8×8，用 binary64、就近偶舍入到 [0,16]。height 目标仅来自手填原型，尺度裁剪范围 [0.75,1.75]，越界背景按零。QMNIST 和原实现逐格校验。

手填每类四键 Q24 对完整 1080 键 Q24，再对无变体的原始浮点键 identity。三级使用已生成 0.1B、0.5B、1B 真实分片中的全部光学行。sensor_tiers.onescan.carry 的单精度筛选、双精度复核与 statuses(E64) 全名次判定不变。无变体浮点使用同一判定并复核原始模板与零程序对应性。Q24 按已有定义仅首位同分拒答。拒答按未命中。不同域、不同前端各自单独给出比较，另单列每种模型 whole 到 height 的变化。

冻结文件 FROZEN.json 每个比较对的左项为旧，右项为新。逐类保护需十类命中数均不降且总命中增加。逐项保护另需旧对变错或拒答数为零，且新增正确数为正。分别报告新增、损失、每类差及两种保护结论。跨域同向保护需两域都通过。真实类别列仅用于最终核算，不参与特征、候选、排序、阈值或版本选择。即使保护失败也不调整方案，不用事后挑优宣称通过。

公开说明见 https://rdrr.io/cran/ElemStatLearn/man/zip.test.html ，书站原件摘要见 https://docs.racket-lang.org/datasets-fetch/datasets-fetch.html ，备份版本校验表见 https://github.com/cran/ElemStatLearn/blob/253e54016d004ac67879b594311651be3debbed4/MD5 。
