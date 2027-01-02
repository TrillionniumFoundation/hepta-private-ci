# e470 OOF 原件可复用范围与下一有限任务

## 已确定的结论

四件真实 OOF 预测数组均仍存在，逐件身份与已完成 e470 的 RESULT.private_artifacts 相同。本次仅核验原字节、NPY 头、来源和字段；没有运行模型、拟合、SVD、tanh、反函数或 NDU 根，也没有计算新的 OOF 点积、方向或组合。

刚完成的 local-v2 精确 fullfit 训练方向在主 image 支持 [-4,0] 下为正，两个数学步长都返回 α=1。它与原 validation 已拒绝的 fullfit 相同，不能创建新权重、重放旧头或宣称验证质量改善。下一问题应针对跨 speaker OOF，而非继续重复这个 fullfit。

## 完整原字节与字段

私有完整实际包 NDU_Speech_Rank8_e4701ca5_20270101_288d085a_Actual.private.zip 为 10,705,132 B，SHA256 25713c1f8a6b1e090b8186bca5061e1d1eb0f4bafe5a1f4f385b655039d772e1，共 38 成员。四件均为 NumPy v1.0、<f8、C order、(64,4096)，每件 2,097,280 B。

| 原成员 | λ | SHA256 |
|---|---:|---|
| results/private/OOF.0.npy | 0.000001 | fbd9c9524ad781dee5d6323d172cc424519d58777c0513b40db8282b58e686c8 |
| results/private/OOF.1.npy | 0.001 | 425719aa91a5d23f8b36d8769391a2a99e3fc721ce17542e720fc5ce9fef8ac7 |
| results/private/OOF.2.npy | 1 | cb519ec5592e968b84221ac1fa923dcc43954d430a4ac8e1164a5ae5f6a09761 |
| results/private/OOF.3.npy | 1000 | a9a79d89cfd2044a26640f96f6cc9970995b77ece222c2e63bbf1e919b1ced05 |

CV_SELECTION.json 为 165,534 B，SHA256 9bb306e16a0a4a3e745fb36e2ee99203fbb2165574742fb304a6158d712d3ff3。它保存四候选各 64 个 MSE、共同 NDU 数值报告、四折行索引、预处理及各头的 digest/残差/parity；历史选择 λ=1000。四折 held 行分别为 [0,16)、[16,32)、[32,48)、[48,64)，训练为其余 48 行。原实际 speaker 身份来自 manifest 核验，不能以块号替代。冻结 encoder 曾在原训练 speakers 上训练，因此范围只到“冻结 encoder 条件下的读出头跨 speaker”。

## 输出缩放与 head 缩放不能互换

冻结 run_rank8.py 第 171–213 行按四个 RIDGES 建立 (64,4096) 缓冲，写入每折 held 预测，检查每行覆盖一次后封存 OOF.i.npy。rank8_math.py 第 243–255 行返回 folded=np.tanh(hidden@weight.T+bias)。保存的是已经经过 tanh 的实际 binary64 输出 P。

原包没有 16 个折内头的 W2/b2、PCA mean/projection/scale、coefficients 或逐点 logits。CV_SELECTION 仅保留这些数组的 hash 和数值检查。不能从 hash 恢复参数，也不能用 atanh(P) 冒充原始 logits。六件 CANDIDATE 数组仅属于选定 λ 后全部 64 行的 fullfit。

因此可研究的新路径是输出层 p(α)=αP；它不等于 tanh(αz)。不能把它称为同一两 Tensor 的缩放或已接入的可部署读出。384 cached-head rows 实为 256 OOF 行加 fullfit train/validation 各 64 行，不是 384 独立 OOF 样本。

## 原目标接口

| 文件 | 字节 | SHA256 |
|---|---:|---|
| INPUT_MANIFEST.json | 90792 | c17e123ebb9951eeb019404fb664f20fda1a2b249a90a6d388ffe68f5b29013b |
| speech.train.s16le | 524288 | 0d7e3eaf61bc3eb2a975490cf622e984f992039349212aad6027a6c2495aa184 |
| speech.train.valid.u32le | 256 | 71fe59d6fb26dd64d574361a26e0270c45ac985d03a1fedcdf36784ba385fd8e |

PCM 是 64×4096 little-endian signed16，目标为 PCM/32768；64 个长度为 little-endian uint32。每条完整 8192 B padded 块匹配原 pcm_prefix_sha256，valid_samples 仅作 MSE mask，padding 已另核为零。当前7件 compact Library 检查点仍保存原 target、hidden、fullfit head；OOF 原件则在上述完整 e470 Library 包中。此报告不发布私有数组。

## 下一有限任务草案（尚未执行）

预声明全部四个 λ，使用 4 OOF + manifest/PCM/lengths + CV_SELECTION 共 8 件、9,169,990 B。从 binary64 原字精确构造逐行 MSE(α)=C−2Aα+Qα²，再将 α=0 的 64 个 y、dy 输入既有真实 NDU 方向包围；主 image 支持固定 [-4,0]。不作 λ/α 采用选择，不调用逆根、tanh、模型、拟合或 SVD。

解析上限为 1,048,576 个 OOF words；每一候选有效坐标上限 262,144，总上限 1,048,576。实际原 mask 每候选 219,723，总计 878,892 个 target-dot 和同数平方项。整数和有理操作、读取、内存、时间均需实计；不能把审计费用默默从原共同 NDU 扣除。原 tanh-head 的 finite-step 证书不直接应用于此输出路径。

这只是下一可冻结协议，不是已运行结果。已经曝光的 validation/test 不参与再选择；OOF 本身也曾用于一次 λ 选择，后续属于继续开发而非 pristine confirmation。部署映射与新确认集资格仍待独立解决。
