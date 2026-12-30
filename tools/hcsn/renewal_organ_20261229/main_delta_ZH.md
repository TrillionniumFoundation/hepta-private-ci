# HCSN 固定起点后的主线与研究分支增量

本次核对未发现能替代当前时序基座、并在独立任务上证明更优的新主干。上一次主线回读后，直接命名为 HCSN 的研究目录没有再变。新证据能支持两项更窄的结论。给定预算的局部编辑有可证明的不可达区域。质量拒绝可以触发已知工件的字节恢复。后者仍依赖先前保存的评价。

## 路径覆盖

仓库为 TrillionniumFoundation/hepta-private-ci。[冻结起点](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/b5b4cf1fe2305c1c620dc2a8c77754936e439fae) 为 b5b4cf1。研究分支 [DELTA_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8a7af385456035fcdda0145123645624883124cb/tools/hcsn/renewal_organ_20261229/DELTA_ZH.md) 的第七轮主线检查止于 62b3f01。下表第三行是第一行的后续阶段，不能相加。

| 固定比较 | 提交 | 新增 | 修改 | 删除 | 路径包含 HCSN | 直接目录 |
|---|---:|---:|---:|---:|---:|---:|
| [起点至 main 的 fb36589](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/b5b4cf1fe2305c1c620dc2a8c77754936e439fae...fb36589a2dd7718d23bc1ec648ef469daf5517db) | 291 | 1,460 | 1 | 0 | 236 | 187 |
| [起点至 research/hcsn-renewal-organ-20261229-b5b4cf 的 8a7af38](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/b5b4cf1fe2305c1c620dc2a8c77754936e439fae...8a7af385456035fcdda0145123645624883124cb) | 67 | 616 | 0 | 0 | 616 | 616 |
| [第七轮之后至 fb36589](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/62b3f0118ef7fbd921f901fb93d4c6ac2f5b3aeb...fb36589a2dd7718d23bc1ec648ef469daf5517db) | 155 | 633 | 2 | 0 | 4 | 0 |

GitHub 比较接口每组只返回 300 条文件，故按 Git 树逐层比较变化子树，保留非目录对象。统计针对端点净差，中间一度存在又删除的内容不在其中。路径匹配忽略大小写，直接目录限定 tools/hcsn/ 和 research/hcsn_ 开头。主线直接目录有 186 项新增，1 项修改为 hcsn_rollover_theta_20261229/COMPUTE_STATUS_ZH.md。其余 49 项分布在 WSP 39 路径与 NDU 10 路径。研究分支的 616 项均在 renewal_organ_20261229 下。两分支相对起点的净改路径与改后 blob 交集均为空，未由此推断运行兼容。

第七轮后只有 NDU 的 339 路径和 WSP 的 296 路径有变化。4 条命中 HCSN 的路径来自两套 NDU 研究的来源副本，config.py 和 model.py 的 Git 对象分别与起点已有 2d8cece3 和 36f6c71d 相同。已有[概率修订](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fb36589a2dd7718d23bc1ec648ef469daf5517db/tools/hcsn/integrated_operator_20261229_r2/probability_revision/REPORT_ZH.md)仍在主线，前一轮已对比 bigram 与 CE，本次未重复计为新实验。

## 新评价的独立复算

[四臂图像与语音试验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fb36589a2dd7718d23bc1ec648ef469daf5517db/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/README_ZH.md)使用反传，每臂六次更新，只作为外部对照。此次从 8 份终态记录各取 64 个图像误差和 64 个语音误差。设图像值为 −0.25−MSE，语音为 −0.25−0.5 MSE，按 128 项等权计算均值 μ 和总体方差 v。独立用 42 位十进制运算求根 1.02 U + 0.005 log cosh(U) = μ − 0.1(√(1+v)−1)。8 个 U 与上游的绝对差均低于 10⁻¹²。下表给出同结构的 NDU 减均值臂，U 越高越好，两个 MSE 越低越好。

| 结构与拆分 | ΔU | Δ图像 MSE | Δ语音 MSE |
|---|---:|---:|---:|
| 原结构验证 | −1.637e−6 | +3.337e−6 | +4.087e−9 |
| 原结构测试 | −4.426e−7 | +9.185e−7 | +3.917e−9 |
| 持久上下文验证 | −9.434e−6 | +1.919e−5 | +5.007e−9 |
| 持久上下文测试 | −2.896e−6 | +5.895e−6 | +3.138e−8 |

四组符号一致，差距很小。没有统计显著性结论。四个终态的语音测试 MSE 在 0.000752 至 0.001120，均高于静音 0.000163 和训练均值 0.000249。[共享采集实验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fb36589a2dd7718d23bc1ec648ef469daf5517db/research/ndu_portfolio_continuation_20261229/natural_inputs/shared_capture_joint_v1/README_ZH.md)另报告共享输入与恢复成功，图像 MSE 0.0330，复制输入为 0。未来视频未评分。该项仅转述原报告。

## 小范围自编辑的边界

1. [全层区间结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fb36589a2dd7718d23bc1ec648ef469daf5517db/research/wsp_checkpoint_bridge_20261229_c072/weighted_full_layer_interval/RESULT.public.json)有 31 个不同错误行。逐行以 2¹²⁸ 为公分母，用参考间隔下界减去第一层、头层、交叉项上界之和。31 个结果均与保存的剩余间隔下界整数相同，最小约 0.07523326。固定表示和原 parent 预算内，该族合并实数权重无法翻转这些错误。未重建私有点积、原始数值区间或任意 FP32 运算路径。扩大支持或改变编码输入时应重做界。
2. [实际 CPU 前向](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fb36589a2dd7718d23bc1ec648ef469daf5517db/research/wsp_checkpoint_bridge_20261229_c072/full_forward_cpu_v2/RESULT.public.json)重聚合 6 配置、2 顺序，每组相同 3 个既有样本，12 组各 0/3。只有 6 次完整前向，30 项复用缓存下游。不能当作 36 条独立新样本。
3. [HIA 数值资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fb36589a2dd7718d23bc1ec648ef469daf5517db/research/wsp_checkpoint_bridge_20261229_c072/price_argmax_native/qualification/qualification.json)记录 2,210 个行案例、9,489 次 ABI 调用。重算 48 条组间严格改善条件，状态全部一致。[条件恢复 v2](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fb36589a2dd7718d23bc1ec648ef469daf5517db/research/wsp_checkpoint_bridge_20261229_c072/conditional_native_restore_replay_v2/RESULT.public.json)重用上述已知历史数据，候选和父均 0/3，严格改善状态为 0。记录显示恢复后的 9,988 字节工件摘要与原件相同，新增模型调用 0、生产激活 0。它支持拒绝后的工件恢复，未证明新鲜评价绑定、实际生产切换或运行中崩溃恢复。

## 可复测材料

main_delta.json 给出三组固定提交、命中文件和 13 份数值记录的完整路径、blob、长度与结果。main_delta.jsonl 是三个区间的净变动清单，每行为区间名、路径、旧对象、新对象。对象含 Git SHA、模式和字节长度。含私有标记、日志或回执等路径用 UTF-8 路径的 SHA-256 替代，保留可查对象 ID。原始清单摘要为 58651f90435ac2da21af77f9e292ef0acdce717b584d0039d6ada4c3562d4d74。

本次通过只读 GitHub 连接取得固定提交树及对应公开记录，核对返回的 Git 标识，在临时目录对公开数值字段做上述复算。未执行上游源码、模型、反传、HIA 或设备动作。脚本另提供本地完整镜像复测与按 blob 缓存复测两种入口，镜像入口需四个提交对象及历史。缓存入口仅复算指标。该两条读盘入口未在本轮的离线原工作区跑过。

```bash
python3 -I -B main_delta.py --repo /path/to/local-mirror --out replay.json
python3 -I -B main_delta.py --cache /path/to/git-blobs --out replay-metrics.json
```
