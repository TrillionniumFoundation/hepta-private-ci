# 先前 validation 的拒答再分析

本组复用[旧基线](pacoustic_score_zh.md)，其评分已知，只能作开发诊断。新方程、Q12 权重、输出摘要和 VM 调用在新评分之前固定。折 2 至 4 共 5654 个可用点决定保留代价，折 1 有 2549 个可用点用于挑选反例与阈值。原为分类正确的候选和最近反例均从未量化的原权重按原顺序重建。实际修补从已部署 Q12 开始。除带拒答的原提案外不输出新类别。

令 H 为原支持集特征除以行数平方根，A=HᵀH+I/512。初始两行读出 w 和 −w。对反例 x 令拒答至少领先 1/8，最小化二分之一的 tr(ΔAΔᵀ)。由 A 正定和拉格朗日条件，第一行改动是 −max(0,1/16+w·x)A⁻¹x/(xᵀA⁻¹x)，第二行取反。在 [10899ee0](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/10899ee0fc80165b89f150c646f132eaf5ab989b/tools/parameter_field) 的特征摘要与 QR 上计算，独立用线性方程复验。此最小性只对连续的单个反例成立。每次按建议值、F64 物化值与 Q12 实存值的 Frobenius 三者最大收费，累计最多 1。拒绝任何令四个原锚点丢失或已成功反例量化后优势小于 1/16 的写入。

原分为 s，修补分为 u。主门在 s≥1 且 u≥tₚ 时才保留候选 p。按每个旧预测类，折 1 已被原门接收且正确者取至少四分之三，用保留个数的降序分位数给出最大正整数 tₚ，再下调至能保锚点。若某类不可能满足，回退至仅对原分定阈。原评分不低于 1 是任何放行的必要条件，故在固定声学特征和旧提案下，对任意未知输入也不会出现原拒绝、新放行。该集合包含关系不保证正确保留率和净效用迁移。

主门 guard 与原 initial、同支持集 joint、仅改阈值 calibration 三者比，每条误放代价 10。开发通过要求本次 validation 严格超过全部三者效用且每一数字保留 initial 正确的至少 75%，均按整数计。仅有相等不算权重编辑有增益。另列 metric、初始门与 metric 的交集、旧方法、原 120 条复验和两类合成音频。任何成绩都不构成新授权。两次 HIA 判定每条验证一次接受交集，宿主负责特征变换、拟合与合取。

使用[旧特征和修补步骤](pacoustic_trial_zh.md)的缓存和 TRIAL，PF 为旧三件，PF2 为 10899ee0 的 tools/parameter_field。全程 CPU，无 BP。OUT 指向全新私有目录。

```sh
sha256sum -c pmetric.sha256
python3 -IB pmetric.py "$VM_ROOT" "$PF" "$PF2" "$VALID" "$CACHE" "$CACHE.seal.json" "$TRIAL" "$TRIAL.seal.json" "$OUT" | cmp - pmetric_seal.json
```
