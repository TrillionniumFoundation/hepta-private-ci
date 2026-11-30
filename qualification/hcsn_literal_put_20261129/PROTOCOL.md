# Common-wall put on the finite-volume HCSN

Register three paired arms on the unchanged two-layer FV graph. The credit-loss arm is the original reference. The American-put arm uses the perpetual put struck at K=B(1+1/γ) for each issued contract. The off arm sets the entire second table to zero. This removes its inward drift contribution and its final-head price feature. Equity, the physical transport, hit/reset dynamics, model parameter counts and the interlayer log-boundary wire are common. Copy every trainable tensor with `copy_trainable_from`; each arm keeps its law-derived buffers. The stream and checkpoint encode the financial-channel choice.

With x=log(V/B), the put is B(1/γ−expm1(x)) for x≤0 and B exp(−γx)/γ for x>0. Here −γ is the negative root of the risk-neutral characteristic equation. Finite positive coupon is retained. At fixed x the put is proportional to B. In the original fixed-coupon family B is affine in issued principal. Thus the two endpoint tables using 0.72P and 1.28P interpolate the true put for every intermediate input, including its input derivative. This concerns each separately issued stationary-law contract. For one outstanding claim whose strike changes in future states, its contract must specify the indexing rule and its future-aware price requires its own stopping law.

**中文协议。** 三臂共用相同可训练参数与有限体积网络。分别反馈真实债务金额损失、共壁永续美式看跌期权或零。零通道同时移除风险对漂移与最后读出的影响；股权与层间真实边界仍传递。先核表 I 正息合同、两侧接触值和资产导数、不同本金的实际重定价、积分首达定价及本金插值；再在两层图核查逐帧真实报价、仅传边界、质量守恒、早期输入和内向增益反传、分段续接及一次实际 Adam 更新。留出准确率与时间需另用配对任务衡量。这里将已封存的共壁 put 构造接入新 FV 图，不把原构造作为本轮新定理。

```sh
python check_put_math.py --pricing /path/to/original/hepta_spiking/pricing.py --output math-replay.json
PYTHONPATH=/path/to/fv:/path/to/original/qualification/hcsn-reference:. \
  OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 HCSN_LITERAL_RESULT=/tmp/literal-fv-result.json \
  python -m unittest -v test_literal_fv
```
