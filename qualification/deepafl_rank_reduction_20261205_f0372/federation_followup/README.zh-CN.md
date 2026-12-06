# 分布式充分统计 follow-up：全部层更新与陈旧特征边界

## 结果

**12 个预先固定的配置全部通过：客户端上传 \(A_i=F_i^\top F_i\)、\(G_i=F_i^\top R_i\)，聚合端即可复现原有完整 analytic model；所有配置在同一组 360 个测试样本上均为零分类差异。** 最大全测试分数绝对差为 `6.84452494681409e-14`，低于既有冻结容差。这里的“通过”读取自 `report.json` 的实际数值 gates、baseline checks 与 negative checks；进程退出码 0 本身不是通过依据。[完整结果](results_v1/report.json)

这是一次单进程中的分布式统计正确性验证，没有测量网络、延迟或加速。客户端是同一 digits 数据集的合成标签偏斜划分。本结果没有把它们当作真实独立用户，也没有证明跨用户泛化、真实 agent 轨迹、PoUW 有用性或生产训练权限。

运行前固定了 [PROTOCOL.json](PROTOCOL.json) 与 [run.py](run.py)，并在 [FROZEN.json](FROZEN.json) 保存其内容指纹；运行和封存期间没有修改二者。该记录是本地先后顺序与内容承诺，不是外部可信预注册时间戳。

| 冻结内容 | SHA-256 |
|---|---|
| PROTOCOL.json | `36ad57ce0f7caee26d8db755ffa4ceda1cc5a15dfe58fa9ba0b72f40cb74e290` |
| run.py | `1620e82b16d390776898cda0911e5b1b7f1c529e5923238c7fd3b25f8faa7ebc` |

## 固定输入与比较范围

复用上级 sealed study 的 split、原始数据指纹、全局标准化、PCG64 map recipe、实际 map hashes、参数、checkpoint 和测试预测。训练集为 1,077 行；validation 360 行不参与此次计算；test 360 行仅用于实现等价检查。没有重新选择正则化系数，也没有根据这组 test 结果选择模型。

| seed | d / r | λ | γ | 客户端数 | 三种划分中最大全测试分数绝对差 |
|---|---|---:|---:|---|---:|
| 17 | 32 / 24 | 10 | 100 | 1、4、16 | `2.55351295663786e-15` |
| 43 | 32 / 24 | 10 | 1 | 1、4、16 | `2.55351295663786e-15` |
| 17 | 1024 / 256 | 10 | 100 | 1、4、16 | `6.59472476627343e-14` |
| 43 | 1024 / 256 | 10 | 1 | 1、4、16 | `6.84452494681409e-14` |

客户端划分先按 `(label, original row ID)` 排序，再使用 `array_split` 切成 1／4／16 份。每一阶段检查客户端 ID、准确行分配、样本数、全局行集合的完整性和互不重叠。每种划分都使用相同训练目标；没有客户端局部均值、局部读出或客户端独立标准化。

每个配置执行三次 ridge 与两次 residual，合计验证了 **60 个训练阶段、420 个客户端统计包**。参数比较使用每层实际 \(\Omega=LU^\top\)，同时检查完整 hidden state、三个 ridge head 和最终分数；没有要求 SVD 基底的任意符号必须相同。四份已封存 reduced checkpoint 的解码、map／scaler 及其原始预测也全部通过核对。[运行锁与输入指纹](results_v1/run_lock.json)

原有容差保持为最大绝对差 `1e-7`、相对 Frobenius 差 `1e-8`，二者必须同时满足；分类差异必须为 0。

| 检查 | 本次所有相关阶段的最大绝对差 |
|---|---:|
| 聚合 \(S_i=H_i^\top H_i\) 对当前完整中央矩阵 | `2.8421709430404007e-13` |
| 聚合 \(T_i=H_i^\top Y_i\) 对当前完整中央矩阵 | `8.526512829121202e-14` |
| 聚合 \(A_i\) 对当前完整中央矩阵 | `7.105427357601002e-14` |
| 聚合 \(G_i\) 对当前完整中央矩阵 | `2.1538326677728037e-14` |
| 独立计算的 \(\sum_iF_i^\top(R_iW^\top)\) 对 \((\sum_iG_i)W^\top\) | `8.18789480661053e-15` |
| 每层 \(\Omega\) 对 sealed model | `1.4613310561628623e-14` |
| 完整 hidden state 对 sealed model 轨迹 | `7.105427357601002e-15` |
| 三个 ridge head 对 sealed model 重放轨迹 | `2.2516710718178956e-14` |
| 最终读出对已封存 head | `1.9494822423027358e-14` |

这些是有限精度一致性结果，没有把不同求和顺序称为逐 bit 相同。

## 为什么压缩统计在这些条件下等价

在一个固定阶段，所有客户端共享当前全局读出 \(W\)、特征版本、标签顺序和 residual 定义，训练 row IDs 构成互不重叠的完整分区。令 \(R_i=Y_i-H_iW\)。实数算术下，

\[
\sum_i D_i
=\sum_i F_i^\top R_i W^\top
=\left(\sum_iG_i\right)W^\top.
\]

所以 residual 子问题的正规方程可以直接写成

\[
\left(\sum_iA_i\right)\Omega WW^\top+\gamma\Omega
=\left(\sum_iG_i\right)W^\top.
\]

本次使用上级已验证的完整 economy-SVD 降维公式，从聚合 \(A,G,W\) 求解；没有数值 rank 截断，也没有在客户端重复加 \(\gamma\)。独立 \(D\) oracle 使用不同乘法结合顺序 \(F_i^\top(R_iW^\top)\)，没有把已经算出的 \(G_i\) 再当成独立参考。

三次 ridge 都聚合

\[
S=\sum_iH_i^\top H_i,\quad T=\sum_iH_i^\top Y_i,
\qquad W=(S+\lambda I)^{-1}T,
\]

只在全局添加一次 \(\lambda I\)。每个 residual 之后，所有客户端用同一组实际广播的 \(L,U\) 更新自己的 hidden rows，重新生成下一层特征，随后使用新拟合的全局 \(W\)。从相同初始特征出发，逐层可得相同的中央统计、唯一正则化解和下一阶段特征。这是全部层等价的归纳条件；只验证第一层加法不够。

## 陈旧特征负例：拒绝有效，绕过后不等价

负例固定为 `seed17 / d32 / r24 / 4 clients / residual layer 1 / client 0`。只把该客户端的 \(F\) 替换为其上一层实际特征，保留当前 hidden、residual、\(W\)、正则化系数和 row IDs，重算这一个包的 \(A,G\)，并保留陈旧 feature commitment。负例没有重新选 seed、阈值或超参数。[完整负例结果](results_v1/negative.json)

以下三种可见版本不一致均在累加矩阵前被拒绝，当前包的 metadata 和实际数组指纹均保持不变：

- 仅 feature version 陈旧的实际统计包。
- 完整重放上一轮的实际包，保留其全部旧 commitment。
- 当前 payload 携带旧 incoming-head commitment 的 metadata guard；这是元数据检查，不声称该项重新执行了旧 head 计算。

另有明确标识的 bypass 诊断：故意跳过版本 admission，仅混入上述一个客户端的旧特征统计，然后按同一 \(\gamma,\lambda\) 求解和 refit。

| 绕过后的比较 | 最大绝对差 | 相对 Frobenius 差 |
|---|---:|---:|
| 第二层 \(\Omega\) | `0.03860129776308741` | `0.2785874243541276` |
| 最终 head | `0.021111869179604652` | `0.04910625274153605` |
| 测试分数 | `0.011884028135888403` | `0.005825473014858153` |

**该负例的 argmax 分类仍为零差异。** 数值模型和分数已经明显不等价，因此准确率相同不足以证明聚合正确。没有为制造分类下降而调整负例。对应的旧／新 \(F\)、当前 \(R,W\)、混合统计和模型／分数均保存在 [负例原始数组](results_v1/stale_feature_negative.npz)。

版本门只能拒绝可见的不匹配。客户端如果故意把旧统计谎报成当前版本，普通 hash 和自报 context 不能证明它实际进行了正确计算；本次仍假设客户端与聚合端诚实。

为把这个边界落实到实际函数，原 12 组结束后另做了明确标识的 [posthoc relabel 诊断](posthoc_relabel/RESULT.json)：只载入已保存的同一份旧 \(A,G\)，保留旧 context 时被拒绝；通过原 `make_packet` 重新标成当前 context 并生成自描述 hash 后，**被原 `validate_packets` 接受**。两次数组 hash 完全相同，只改变 `feature_version` 声明。该检查单独固定了自己的代码／协议，执行一次，没有重新生成特征、聚合或拟合模型；不属于原 12 组预先冻结的 qualification。它直接说明：该版本门依赖诚实计算声明，不能作为 Byzantine 防护或来源鉴权。

## 逻辑通信量：没有漏掉三次 ridge

下表只比较 float64 数值 payload，每个客户端均参与三次 ridge 与两次 residual：

\[
B_{\rm new/client}=8[3(d^2+dc)+2(r^2+rc)],
\quad B_{\rm prior/client}=8[3(d^2+dc)+2(r^2+rd)].
\]

上传统计用实际 `array.nbytes` 复核了公式。\(D\) 只用于正确性诊断，没有进入新训练，也没有计入新协议上传。

| 配置 | 原 D 方案／客户端 | 新 G 方案／客户端 | 完整数值上传减少 | 16 客户端新总上传 |
|---|---:|---:|---:|---:|
| d32 / r24 | 53,760 B | 45,312 B | 15.7143% | 724,992 B |
| d1024 / r256 | 30,654,464 B | 26,501,120 B | 13.5489% | 424,017,920 B |

大配置中，仅 \(r\times d\) cross-statistic 换成 \(r\times c\) 的缩减因子为 102.4；完整上传减少为 13.5489%，因为三次 \(d\times d\) ridge Gram 和 residual Gram 仍要上传。没有把单个矩阵的压缩比写成整个协议的压缩比。

三次全局 \(W\) 与两组 \(L,U\) 的下行数值量为

\[
B_{\rm new/broadcast}=8[3dc+2c(r+d)].
\]

| 配置 | 一份新逻辑 broadcast | 一份原完整 Ω broadcast | 16 客户端逐个发送的新总量 |
|---|---:|---:|---:|
| d32 / r24 | 16,640 B | 19,968 B | 266,240 B |
| d1024 / r256 | 450,560 B | 4,440,064 B | 7,208,960 B |

没有假定客户端可以免费重建配对的 SVD 基底；实际 \(U\) 已计入。多播网络的物理流量不由“一份逻辑 broadcast”推断。

metadata 与共享 setup 另行计数，没有混入上表的纯数值比率。例如 seed17、16 客户端：

| 配置 | 上行 canonical JSON metadata | 训练 broadcast metadata 总下行 | map／scaler setup manifest 总下行 |
|---|---:|---:|---:|
| d32 / r24 | 118,015 B | 21,040 B | 48,432 B |
| d1024 / r256 | 118,927 B | 21,584 B | 48,528 B |

setup manifest 包含可复现 map recipe、实际 map hashes、全局 scaler 和版本信息；maps 在客户端按相同 recipe 重建。**全局 scaler 是已封存并共享的既有输入。** 本次在验证 harness 中重算它以核对原 checkpoint；最初建立该 scaler 所需的分布式上行统计或原始数据获取不在此次上传口径内。

以上是逻辑 payload 与已实现 JSON 编码的字节数，没有真实 WAN、TLS／签名包装、重传、压缩或拓扑测量，因而不作延迟与吞吐主张。

## 原始证据与复现

- [results_v1/report.json](results_v1/report.json)：所有配置、阶段误差、baseline checks、logical bytes 和真实 gates。
- [results_v1/client_statistics.jsonl](results_v1/client_statistics.jsonl)：420 个实际客户端包的 context、row IDs、shape、dtype、nbytes 和每个数组的 canonical SHA-256。
- `results_v1/*_model_and_scores.npz`：每个配置的完整因式模型、三个 ridge head、分数和客户端 original IDs。
- d32 的六个 `*_all_client_statistics.npz`：保存全部上传原数组，并单列独立 \(D\) 诊断数组。
- d1024 的六个配置：保存全部统计摘要、完整模型／分数、固定输入和再生代码；**没有保存全部上传大矩阵原件**。仅这六个配置的上传裸数组总量就有 1,113,047,040 B。文件摘要和可再生性没有被称作原始矩阵已经留存。
- [results_v1/source_and_split.npz](results_v1/source_and_split.npz)：数据、标签、原始三组 split 与 scaler；[results_v1/MANIFEST.json](results_v1/MANIFEST.json) 固定实际结果文件指纹及存储字节。
- [execution.stdout.jsonl](execution.stdout.jsonl)、[execution.stderr](execution.stderr)：保留唯一一次执行的原始输出；没有隐藏失败重跑或阈值修订。
- [posthoc_relabel/check.py](posthoc_relabel/check.py)、[posthoc_relabel/FROZEN.json](posthoc_relabel/FROZEN.json)、[posthoc_relabel/stdout.log](posthoc_relabel/stdout.log)：单独保留上文的事后 scope-boundary 诊断，原结果文件未改变。

在仓库根目录，使用同一封存上级输入复现到一个新目录：

```bash
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python qualification/deepafl_rank_reduction_20261205_f0372/federation_followup/run.py --output qualification/deepafl_rank_reduction_20261205_f0372/federation_followup/results_replay
```

脚本拒绝覆盖已有输出；会检查冻结协议、源码和全部上级输入指纹。复现仍须读最终 `report.json` 的 `all_pass` 与负例结果，不能只看 shell exit code。

## 本次闭合的范围

这项 follow-up 闭合了一个明确的实现问题：在固定来源、完整分区、同一当前特征／读出和相同全局正则化下，较小 \(G_i\) 统计可用于全部层训练并保持既有模型，且所有 ridge 通信都被计入。

它同时保留了真实限制：特征或 incoming \(W\) 变更后，旧统计必须重算或留在自己的版本中；不能直接跨版本相加。异步用户轨迹、恶意节点证明、差分隐私／安全聚合、撤回后的参数 unlearning、实际 native 训练授权及 Neural Circuit 的形成，均没有因此得到验证。
