# 实际 HCSN b/ready 的 HIA 商见证核

本交付把现有 `input_conditioned_frozen_erlang_v1` 的标量仿射更新接到一份通过四项既有 HIA 要求的原生 ELF，并用真实源代码、精确有理轨迹和两次独立 Colab 运行核验。它是可复查的数值原语与宿主适配器；系数生成、Q24 编码、商提议和状态编排仍在宿主。

## 真实来源和不同路线

取自仓库提交 `50f227d0d4720e7cc95cd6181b8d2b6ea206ea8a` 的文件：

- `tools/hcsn/direct_stem_20261227/upstream/model.py`，SHA256 `3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3`；
- 同目录 `config.py`，SHA256 `82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e`。

原字节保存在 [pinned_upstream](pinned_upstream)。这里使用该源码的 `affine_coefficients`、`HCSNBlock` 和 `HCSNStem`。它与旧 foundation 的 x/v/b moving implicit phase 核是不同数学模型；本交付没有把两者等同。

## 原生合同

令 S=2^24。导出函数 `hcsn_affine_q24_witness(b, ready, db, g, rb, q)` 接收六个 u64。宿主提出 q，原生核：

1. 检查 b、ready、q 不超过 S，且 db+g+rb 不超过 S；
2. 重算 N=db*b+g*ready+rb*S；
3. 用有 trap 效果的 checked subtraction 检查 q*S <= N <= q*S+S-1；
4. 返回 q。

所以被接受的 q 唯一等于 floor(N/S)。N<=S²，最高上界项不超过 S²+S-1，均小于 2^49。已守卫输入上的 wrapping multiply/add 没有溢出。ready 更新使用相同函数，参数为 (ready,0,da,0,ra,q_ready)。两个更新均用旧 ready。

Python 的商提议不是 HIA 实现；原生核独立验证该提议。宿主包装器预先拒绝不合法整数行，而专门的子进程测试绕过这个宿主域检查，让错误商和越界值实际触发原生 SIGABRT。

| 绑定 | 身份 |
| --- | --- |
| 候选 canonical Core | `e4655b11c3ab095c6365e9720ebc6e37b28768944276fcfdfe78820350c1ad29` |
| 候选 ELF | `13d854ab3a678b81c9aea5ea0a611965c7ada1b1e6a65f1a061648cea879073f` |
| validation profile | `df7493b2abc2601a5dd591f975298b41dff80eb74a97b610109b5be30cd59a8b` |
| HIA context | `ctx-55ac4dd4d61a45dba2afe91f9dde4fe2` |
| 平台/ABI | Linux x86-64，SysV，6×u64 → u64 |

[contracts](contracts) 保留当时的 manifest、validation profile 和 machine validation guide。该 profile 的独立机器检查范围不是整个 ISA、整个编译器或浮点网络的普遍正确性证明。

## 四项要求、原始失败与评估

候选通过 Core admission、相对不同 baseline 的 behavior equivalence、encoding check、independent Safe Core machine lowering refinement；baseline 也通过自身 admission 与两项 native 检查。baseline 为19个操作，候选17个。两份 native refinement 各引用五个 SMT obligations，其中两个 query 原件共享；独立收集索引见 [proof_artifacts/PROOF_ARTIFACTS_IMPORT.json](witness/proof_artifacts/PROOF_ARTIFACTS_IMPORT.json)。

原 verification receipts、build receipts、canonical Core、lowering evidence 和真实工具请求/回执保存在 [witness](witness)。没有降低 required_claims，也没有改 compiler/validation profile。

最初的 packed b/ready 路线有真实 emit 产物，但 native refinement 对 `int.shr.checked` 返回 unsupported。其 Core、ELF、lowering evidence 和失败回执保存在 [attempts/packed](attempts/packed) 与 [workflow](workflow)。这些带 `.unqualified.so` 的产物没有被执行；当前适配器仅接受上表的合格 ELF 哈希。另一个尚未执行的 v2 资格脚本草稿保留在 [domain_v2/attempts](domain_v2/attempts)，实际执行脚本身份由各次 INPUT_MANIFEST 绑定。

官方 HIA evaluate 使用384个输入（256个返回输入与128个 abort 输入）。完整512输入 fixture 单独用于 Colab。官方评估记录 `outcome=unchanged`、`adopted=false`、workload/report complete 与 termination confirmed：baseline/candidate ELF 均为13,728字节，虽然机器 text 为759/698字节。本交付不把 text 缩短等同于目标 artifact_bytes 的收益。

[evaluation/evaluation_receipt.json](witness/evaluation/evaluation_receipt.json) 绑定的官方原件：

- measurements SHA256 `834bbb525669400a37377df97e8843d6849e87606d24fb88d6e034f220ca5d51`；
- full_cost_ledger SHA256 `b45a7b9a264d431795731ade4af8fcad79cb610fc26de25af17a1e0e0e79eaad`。

两份原件已由独立收集器按原 cursor 完整收回：measurements 为1,548,496字节，full_cost_ledger 为1,518,544字节，各分成四片且全件 SHA256 与官方 ref 一致。来源、分页和 Git 身份见 [ORIGINAL_ARTIFACTS_DELIVERY.json](witness/evaluation/ORIGINAL_ARTIFACTS_DELIVERY.json) 及两份 collection audit。没有再次 evaluate，没有改写官方 JSON。账本中的未知外部成本继续是未知，不能当成零。

## 两次实际 Colab，只有一份 HIA ELF

两次都通过既有 HeptaRuntime 的 plan/execute/collect 生命周期，使用 CPU 与 `public-ml-600s-work1g-art32m-v1`；两份回执均为 COLLECTED，release.phase 均为 released。原运行环境为 Linux x86-64、Python 3.13.18、PyTorch 2.14.1+cpu。

| 实验 | 原生调用（资格程序） | 资格程序 wall | 原件 |
| --- | ---: | ---: | --- |
| v1严格 real-row admission | 7,058（6,930返回，128 abort子进程） | 11.006001833 s | [v1 RESULT](cloud/results/qualification/RESULT.json)、[回执](cloud/COLAB_RECEIPT.json) |
| v2整数域 admission | 9,544（全部返回） | 1.262870650 s | [v2 RESULT](domain_v2/cloud/results/qualification/RESULT.json)、[回执](domain_v2/cloud/COLAB_RECEIPT.json) |

调用数是各资格程序的实测计数，不混入官方384-case service workload，也不混入另外的单元测试调用。execute 命令的总 wall 分别为69.249335069 s、59.378369232 s，包含提供方生命周期开销，不能当成纯原生计算时间。v1有6项单元测试，v2有4项单元测试，均实际通过。完整命令、退出码、stdout/stderr 和各自时长保存在两份原归档。

### v1：保留实际拒绝

512个 fixture 全过：384返回，128个原生 SIGABRT，其中30次是域内错误商的测试调用。四条128步轨迹全部满足精确 Fraction 单调性与误差界；四场景相对实际 float32 状态的最大差为约7.75e-7。

真实、同权重、未训练的两层 width=16 HCSNStem 在输入形状 [2,32,8] 上完成对照。最大 hidden 差为1.1920928955078125e-6，五维审计 logits 最大差为1.296401023864746e-6，argmax 改变0；三维回归头最大差为4.172325134277344e-7。这是实际数值对照，不是任务质量、训练收益或全网误差定理。

836个真实系数点覆盖默认、宽、极小、极大 dt，每组209点。v1以精确 Fraction 检查 real 行和<=1，接受713、拒绝123。默认组也拒绝5点。具体数值和原因保存在 [REJECTED_DOMAIN_ANALYSIS.json](cloud/REJECTED_DOMAIN_ANALYSIS.json)；原实验和原拒绝没有被覆盖。

### v2：用正确的整数域和有限时域界恢复123点

123个原拒绝点实际都满足向下量化后的整数行预算。v2保留逐系数有限、非负、至多1的宿主检查和严格整数行预算，去掉不必要的 real 行和<=1前提，不缩放、不钳系数。

| dt范围 | v1接受/209 | v1拒绝 | v2接受/209 | v2恢复 |
| --- | ---: | ---: | ---: | ---: |
| [0.05,1] | 204 | 5 | 209 | 5 |
| [0.01,4] | 202 | 7 | 209 | 7 |
| [1e-9,1e-6] | 100 | 109 | 209 | 109 |
| [1,1000] | 207 | 2 | 209 | 2 |

v2重新计算的网格系数与v1保存的 hex 值逐项一致。123个恢复点各运行32步，共3,936步；每一步用实际 flow 的同一系数同时驱动原生定点递推和 Fraction 参考。全部单调、分量误差界通过。恢复轨迹 max native-vs-f32 为1.9073486328125e-6，max native-vs-exact-real 为2.5888893805406513e-6。

令 e_b、e_r 为 exact-real 减去定点状态的误差。由于真正执行的定点状态由整数预算保持在单位方块内，同系数序列下有：

- e_b,next <= db*e_b + g*e_r + 4/S；
- e_r,next <= da*e_r + 3/S；
- 两个误差始终非负。

这不要求 real 轨迹<=1，也不要求统一长期收缩。完整推导和额外长期条件见 [QUANTIZATION_DOMAIN_LEMMA_ZH.md](QUANTIZATION_DOMAIN_LEMMA_ZH.md)。这个界不包括 PyTorch 每次乘加的舍入；不同层因 hidden 改变而重新生成不同系数时，也不能自动套用。因此 v1 的多层实测与这些同系数轨迹定理单独报告。

## 原始证据、字节分片与复验

原 v1 ZIP 为1,155,480字节，SHA256 `e7de3b1c946f1929c9c64e84cf0a6390a8d6e7b7fbd181930ab3f1008fa1f9c1`，包含14个文件、展开3,268,028字节。原 v2 ZIP 为1,282,646字节，SHA256 `d268cffbd63c072e74578ccdb2ab21acccac0d3a522fb46cd5f6018c644654e3`，包含135个文件、展开4,520,618字节。

由于仓库单 blob 限制，两份原 ZIP 分别精确切成3片和4片，每片至多393,216字节；没有重打包。各 parts.json 记录原长度、原 SHA、逐片 SHA 和顺序，RESULTS_MANIFEST 记录归档内部每个原文件的身份。完整 Fraction 轨迹、fixture observations、downstream tensors 和原测试日志都在原归档中。首轮还实际检查了逐字节重组、重复读取一致和坏片拒绝，见 [RESTORE_CHECK.json](cloud/RESTORE_CHECK.json)。

在仓库根目录，Linux x86-64 环境可执行：

```bash
python3 -B -m unittest tools.hcsn.native_bready_20261229.test_driver tools.hcsn.native_bready_20261229.test_domain_v2 -v

bready_evidence=research/cell_system_review_20261229/native_bready_integration
python3 -B -m tools.hcsn.native_bready_20261229.restore_parts "$bready_evidence/cloud/RESULTS_ORIGINAL.zip.parts.json" --output /tmp/hepta-bready-v1.zip
python3 -B -m tools.hcsn.native_bready_20261229.restore_parts "$bready_evidence/domain_v2/cloud/RESULTS_ORIGINAL.zip.parts.json" --output /tmp/hepta-bready-v2.zip
python3 -m zipfile -e /tmp/hepta-bready-v1.zip /tmp/hepta-bready-v1

python3 -B -m tools.hcsn.native_bready_20261229.qualify --image "$bready_evidence/witness/candidate.so" --fixture "$bready_evidence/witness/inputs/workload.json" --output /tmp/hepta-bready-new-v1
python3 -B -m tools.hcsn.native_bready_20261229.qualify_domain_v2 --image "$bready_evidence/witness/candidate.so" --original-grid /tmp/hepta-bready-v1/qualification/COEFFICIENT_GRID.json --output /tmp/hepta-bready-new-v2
```

后两条要求 PyTorch，输出目录须是新目录；它们是明确的新复验，不会替换已冻结证据。云 bundle 的 source 与 INPUT_MANIFEST 也逐次保存，以便核对实际执行输入。

## 独立的托管生命周期 API

复核发现原冻结 `driver.py` 的 `close()` 只清理临时目录，保留 CDLL/函数指针，不能阻止关闭后的调用，也不主动卸载长期进程中的库映射。原两次 Colab 资格在独立进程中完成并已退出；这个生命周期缺口不改写其数值输出，但原 API 不作为长期会话入口。

新增 `tools/hcsn/native_bready_20261229/managed_session.py` 的 `ManagedNativeWitness`，当前 API 版本为 `hepta.hcsn.affine-witness.managed-lifetime.v2`。它绑定原 driver SHA256，继承其数值执行，使用同一个 RLock 串行化 step、整个 pair 和 close；失败后永久关闭，清理构造中已加载的句柄，且每个已拥有句柄只调用一次 dlclose。同线程重入 close 会延期到最外层 step/pair 离开。输入域拒绝发生在 FFI 前，健康会话可继续使用。

ROG Linux x86-64/glibc2.43 上完成两次分别保存的实际回归：

| 版本 | 测试 | 已完成的真实原生调用 | wall | 原结果 |
| --- | ---: | ---: | ---: | --- |
| 初版 v1 | 11/11，0跳过 | 14 | 110,876,758 ns | [qualification/RESULT.json](managed_session/qualification/RESULT.json) |
| 最终 v2 | 12/12，0跳过 | 16 | 111,346,728 ns | [qualification_v2/RESULT.json](managed_session/qualification_v2/RESULT.json) |

回归实际读取 /proc/self/maps，覆盖卸载、四次反复会话、关闭后三个入口拒绝、加载/符号构造失败、FFI 前和真实调用后的异常、真实调用后的错误返回、与活跃 step/整个 pair 的 close 竞争，以及重入 close 的整对完成。初版源码与测试原字节保存在 [managed_session/attempts](managed_session/attempts)。

初版额外暴露一个可重现的兼容性问题：pair 预检消耗了合法的系数生成器，随后基类再次解包得到空序列；原失败记录见 [GENERATOR_REGRESSION.json](managed_session/attempts/GENERATOR_REGRESSION.json)。v2 只在进入检查前将系数 iterable 快照为 tuple，并增加一个真实双调用的生成器回归。两版源码、两份原结果及两份原日志均保留，没有用最终结果覆盖初版资格。

两份原日志以可逐字节恢复的 `unittest.log.gz` 保存。初版解压后1551字节，SHA256 `2fef13baf0b513cfd587ba534981b8daabaed446b6ef8ff279e2d64c9169ca4d`；最终版解压后1687字节，SHA256 `ad771b0b91e55f817d442aa37372c0a92074010710fdd58cac0dc988af76e771`。最终 managed source SHA256 为 `f0407f1f5376d2f8232edf3b45ae984efa81455b8de76bc9e071955b001b135a`。

这两次托管回归的14/16次调用均不计入两次原 Colab 的7058/9544，也没有重新执行 HIA 证明。原 `driver.py`、两版资格脚本、提交 source 和归档原件保持不变；冻结资格命令仍用于复现原实验。新宿主接入使用：

```python
from tools.hcsn.native_bready_20261229.managed_session import ManagedNativeWitness
from tools.hcsn.native_bready_20261229.domain_v2 import quantize_coefficients

with ManagedNativeWitness(qualified_image_path) as session:
    next_b, next_ready = session.pair(b_q24, ready_q24, quantize_coefficients(coefficients))
```

最终生命周期回归可在 Linux x86-64 上以新输出目录复验：

```bash
python3 -B -m tools.hcsn.native_bready_20261229.test_managed_session --output /tmp/hepta-bready-managed-new
```

## 已闭合与仍需完成的接口

已闭合的是实际 b/ready 仿射数值更新到既有 HIA 后端的局部通路、错误商的原生拒绝、真实 f32 系数域的过度限制，以及原件可追溯的跨环境资格。原生核仍是标量一步；一次 b/ready 更新需要两个调用。

完整系数生成、张量/并行 scan、autograd、学习优化器、持久状态生产编排和真实授权 owner 的采纳没有因此全部迁入 HIA。未训练的小模型对照不能证明七族分化已经有效，也不能证明 RSI、任务泛化、长期统一稳定或大模型性能收益。本分支没有执行生产采纳，也没有改权限/审批策略。
