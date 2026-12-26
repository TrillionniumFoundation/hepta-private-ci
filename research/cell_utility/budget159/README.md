# 固定权重也能减少 E6 的逻辑调用

**[预注册主检验](PLAN.md)通过。** 新 64 个世界里，22 个有效减少调用，42 个不变。两条评价律下均无单世界收益、风险或调用退化。E6 的压缩只改执行顺序，保留每个可能分支的最终决定。这个结论不能归给权重升级。

[上游固定提交](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/11384a64bf228797babdd9f87c954e6e14ba0f5c/research/wsp_continuation_20261225_e044/ls159)上 13 份源文件和 E6 检查点经校验，32 个训练、16 个选型与原 64 个测试世界重新生成，候选参数逐字相同。[复核记录](reproduced.json)涵盖 96 个指标与 4,000 次重采样，排除计时与包含计时的拟合细节摘要。两种拟合都按原规则回退到 E6。

## 首次抽样

[封存算法](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/416f7b2e842ae5db68a8b6654d2d72029a8c9890)后[抽种](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/512bbf26f6041d9787670961f271dfaa22cf6841)，删去编号再比较，64 个世界互异且与前 112 个无重叠。表中 CVaR 取等权混合损失的最坏 5% 平均，J 等于均值减四分之一 CVaR 再减百分之一调用数。含终止调用。

| 评价律 | 方案 | 均值 | CVaR | 调用 | J |
|---|---|---:|---:|---:|---:|
| 拟合 | E6 | .13372 | 1.21096 | 3.75513 | −.20657 |
| 拟合 | E6 压缩 | .14245 | 1.19727 | 3.19648 | −.18883 |
| 独立 | E6 | .07633 | 1.21274 | 3.75265 | −.26439 |
| 独立 | E6 压缩 | .08509 | 1.19871 | 3.19239 | −.24651 |
| 独立 | 未选直接解压缩 | .09844 | 1.18087 | 4.77915 | −.24457 |
| 独立 | 未选 Adam 压缩 | .10893 | 1.17505 | 4.75859 | −.23242 |

两条律共享上游混淆参数，在同一批外生设置上重算。4,000 次整世界配对重采样，压缩 E6 对原版的 J 差逐项 95% 百分位区间分别为 [.00947, .02810] 和 [.00956, .02839]。这是条件实验，不代表现实人群或全方法同时成立。另两个模型仍超调用预算。[下一步实验](pricing/PLAN.md)单独检验调用价格、访问加权及压缩的边际作用。

## 部署代价

[完整结果](results.json)和[单次 CPU](timing.json)分开。全图准备共做 29,068 行 E6 编码，扩展为 30,331 个状态。E6 检查 8,863 条继续边，改写 3,278 处，结构可达的截断仅 52 处，7 个世界从根即可终止。该步 CPU 约 85 毫秒，公共准备约 13.30 秒。相同公有条件可复用编译结果才可能摊销，单个全新请求的在线延迟还未经证明。按独立律每轮约省 .5603 次逻辑调用，若为一次未缓存请求专门做整图前向，则很可能得不偿失。改写依赖外生固定标签，不能对能改变目标的用户操作套用。真实用户、采用和核销均为零。

在本目录的父目录用上游协议指定的 NumPy 版本与单线程 BLAS 复现，两个输入分别为上述固定版本的 ls159 根和该版本仓库内的 E6 原归档。指定新的空输出路径，临时模型在退出时移除。

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -B -m budget159.reproduce "$E6_SRC" "$E6_CHECKPOINT" "$NEW_RECEIPT"
cmp budget159/reproduced.json "$NEW_RECEIPT"
python -B -m budget159.measure "$E6_SRC" "$E6_CHECKPOINT" "$NEW_OUTPUT"
cmp budget159/results.json "$NEW_OUTPUT/results.json"
python -B -m unittest budget159.test_shrink budget159.test_measure
```
