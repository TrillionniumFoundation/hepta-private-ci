# B49 Adam v2 独立执行前审阅

源提交：521b5886a30f86fbc4421a8a25f7c7c1c526a285。

## 判定

通过：可以在本轮已授权的独立受限本地 CPU 上执行冻结协议一次，前提是本地 venue amendment、环境预检和一次性执行账本均先落盘。科学 worker、输入、超参数、参数支持、保护集合、舍入和终态选择不改变。不得据此声称充分收敛、普遍优于训练、新 OOS、NDU 收益或生产准入。

## 输入与来源

Library 原包1090600B，SHA256 d975d0f78fbcaa3a2b9cf689b9cdda40d488a2bc8064f75fe5d179fc19bbe613。39个manifest文件全部原字校验通过。Git与Library中的worker、protocol逐字一致。

- Worker：25914B，923d0484b2de14205d50b8d443edd3f609c42c0a18239e2df8433e931afea669。
- Protocol：7648B，52b11cd3c961a3da2c2acf40e666dc81b236dd4098a063a78163883f49265ac4。
- 16输入合计1517575B；具体原件SHA见INPUT_VERIFICATION.json和原PROTOCOL_FROZEN.json。

## 数学与实现审阅

已逐段审阅train、objective、projection、精确checkpoint解码/RN32、输入来源验证、实际row-GEMV配对、runtime guard、numerical profile与异常写回。

masked CE对logit的导数与两个terminal分数1−2p / 2p−1吻合；非法动作exp质量为0。训练仅用冻结2271状态，固定1000更新，最后一次loss测量不作候选筛选。球∩盒投影的公式、中心在盒外以及切点退化分支处理一致。64次F64二分并不保证每步精确域资格，因此终态存储F32完整有理数门是必要条件。

终态先创建唯一RN32候选，核非B字节与R4/eta；几何门失败则不调用head。若通过，原BP4与候选在同一新profile逐2288行W2@h+b2，Q0..3字节一致、392个F32提升字与纯整数参考一致。保护比较保存全部7515，argmax保持原始first-argmax顺序。profile前、中、后完全一致；旧profile和旧baseline只作为比较来源。

合成小测试独立于任何实际模型输入：49维导数有限差分最大绝对误差2.2507674890537288e−10；3个已知投影解（球内部、中心在盒外、退化切点）通过；裁剪外梯度为0。实际模型读取/head/训练为0。完整测试代码与计数在independent_numeric_review.py和INDEPENDENT_NUMERIC_REVIEW.json。

## 公平性与可作结论

直接编辑与本训练对照共享数据、49个可改参数、盒/球边界和保护验收，但目标不同：原约束求解寻求动作约束可行点，Adam优化平均masked CE。即使CE降低，仍可损害原正确动作。此实验能回答“预先固定1000步Adam在此目标和域下的结果”，不能回答“梯度法充分收敛后的最优能力”。没有步数/学习率调优、early stopping或重启；若失败，保留失败并结束本key。

原2288状态全部曝光；训练2271与剩余17均不可称新OOS。Historical fresh128也不新鲜。没有Actor、body、DP、递归belief或NDU评估，因此输出头修复不等于状态表示/滤波器/全局收益修复。

成本比较必须包含此前直接编辑的求解、诊断、候选验证成本和此次训练/投影/精确验证/4576配对head成本。跨平台wall时间不可冒充同机速度比较。每阶段只计成功块，失败片段由总进程CPU/wall覆盖。本地包装器成本另列，不与worker混淆。

## 本轮执行范围

主代理已实测云路由6候选0ready（Kaggle HTTP_ERROR；Colab AUTH_KEYRING_LOCKED），并依据用户既有实验授权准许本地venue amendment。无需GPU，不改live checkpoint，不读取或修改Fresh6，不改冻结科学worker。
