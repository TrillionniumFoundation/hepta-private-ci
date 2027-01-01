# HCSNQ001 原始数据与严格固定 body 对照准备

检查日期 2026-12-20。原始源提交 c3a090dc05ece8a6c821cd9fc39fd489ec33d38b。历史 exporter、NumPy oracle 的路径：
research/hcsn_continuous_boundary/audit/native_continuation/hcsn_qvi_native/{export_trained.py,model_format.py,fixtures/numpy_oracle.py}。
原始训练小归档位于同提交 research/hcsn_continuous_boundary/experiments/primary_training/archives/training_seed271_initial.tar.gz 与 training_seed271_anchor_resume.tar.gz。

已从 GitHub 精确恢复16小文件至 rog:/tmp/hepta-wsp-ef9a-hcsn，总864630字节；没有读取 official test。原始 raw NPZ c896435c...、anchored resume NPZ 664fb573... 对应当前两个 HCSNQ001 导出。initial 包中的 anchored 是未完成 resume 的另一个模型，不能误用。

## 原始划分与输入

原 train.npz 只有官方 train，7494行，sha256 f2fa113df27bcb7b79f8131e0477b7560b5d44c6788aeccd9bbe92bcb9e47160。
split.npz sha256 ebfc06efe1a440a93699e851fe9a31801e87290337905a02ad7781ef06732e20；seed 20261208851，逐类排列后 floor(n/5) 作开发，其余拟合；合计5999 fit +1495 dev。dev用于原checkpoint epoch选择（最小交叉熵），且已有多轮历史诊断，不独立。

输入归一化完整复制原脚本的FP32舍入：16坐标reshape为8×2；xy/50−1；首差分为0、其余diff；位置linspace(−1,1,8)；5维合并后每个空间位置重复10次成为80个数值tick，然后转FP64。该时钟不是传感器物理时间。重构dev二进制与主线fixture Git blob 27baaaf87cda2505631d42faf71584f9e1807346完全匹配。

官方 UCI [dataset81](https://archive.ics.uci.edu/dataset/81/pen+based+recognition+of+handwritten+digits) 由30名训练作者和14名独立测试作者组成。test原始文本 pendigits.tes 3498行，234366字节，sha256 8bd03229c5c5291fefe43e45465dd948d2645bf23328b9d993e0b777666b2015。来源provenance位于 a5522589982f1095925d4029b3dc20fbdf97f6a5:qualification/hcsn_implicit_control_20261208/DATA_PROVENANCE.json。

**历史曝光状态 UNKNOWN。** 当前QVI原训练和export脚本明确不读official test；但更早implicit-control train_classifier.py / continue_classifier.py存在PRETEST_SEAL后评估同一test的代码。所查归档未发现其已完成test产物，不能凭代码路径宣称实际曝光，也不能据当前训练未加载就宣称整个项目fresh blind。另一个Nov27 historical-test审计是48条actor数据，与Pendigits不同，不能混作曝光证据。本轮结果仅能叫冻结后的官方split评估。

## 真正可写的参数域

每模型166参数，首76为body，后80为8×10 readout，最后10为offset。编辑必须保留文件前806字节（198头+76×8 body）逐字节不变。Raw和anchored不仅头不同，body也不同，所以分别报告。头编辑不会改变状态、first-passage/reset或双通道内部轨迹。

## 本轮预注册

PROTOCOL.json sha256 794e4d283096fbde735cd9883389e820a5a49979d7b509f3eff144542849d041。
study.py sha256 00398958374dca631066d596e82b8d4ec112580b90ee9ccc3bb69a687898b085。

每个body七臂：zero_edit；full90参数ridge/Adam；no_bias80参数ridge/Adam（保持原bias）；bias_only10参数ridge/Adam。共同目标
J(delta)=sum((X(theta0+delta)−onehot(y))²)/(2n)+lambda*sum(delta²)/2，
包括可编辑bias的相同正则，所有Δ均相对原checkpoint头。lambda∈{1e−8,1e−6,1e−4,1e−2,1}。每body/写集以direct-ridge开发MSE选lambda，配对Adam共用同lambda。无LR/step/mask/checkpoint在测试上选择。

Adam明确使用手写全批解析梯度，512步、lr=.02、betas=.9/.999、eps=1e−8，原始部署坐标，无方法私有归一化。此梯度法仍属于训练；ridge也是标签拟合。两方法共享数据、特征缓存及搜索数量，数值工作量不同，不是等墙钟比较。必须报告目标差和梯度残差，不能将有限步未收敛造成的差距归结为WSP普遍优越。

阶段：prepare只核对身份/划分/归一化；qualify冻结协议后对全部1495条做原始Torch parity；全过后fit-dev；保存14候选完整哈希后才evaluate一次。测试attempt文件以新建方式写入，失败保留，不无声重试。NDU、交易收益、GPT因果电路理解均不在本次小实验的证据范围。

## Functional gate

复制原Rust测试门：raw maxlogit≤3e−5、RMS≤4e−6、argmax差异0、正确1135；anchored max≤2e−4、RMS≤3e−5、argmax差异0、正确1357。原166参数float64 NumPy oracle SHA57dbe6a7...与Rust同数学契约；使用真实全law前向，并保留质量守恒/非负约束。对照阶段复用已核验dev特征，计入共同提取成本。

## 远端资源

原Colab/Kaggle均blocked已由主代理核验。rog读取32CPU、load约3.3、可用RAM约36GiB、tmp约22GiB，NumPy/SciPy均存在。本轮用1核、nice10、1GiB限额，仅写唯一/tmp/hepta-wsp-ef9a-hcsn；不改活跃训练、部署模型或Git仓库。每阶段有独立durable job与原始日志。测试作者ID未在17列文件中提供，因此先报配对正确/错误计数，不假装每行是独立作者来给泛化显著性。

## Public-source attribution correction

Root independently verified this repository is public. Neither its name nor a branch is a privacy boundary. These HCSN research fixtures differ from private Laya trading weights, market data and orders. Fixed commit: c3a090dc05ece8a6c821cd9fc39fd489ec33d38b

- [trained_raw.hcsnq](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c3a090dc05ece8a6c821cd9fc39fd489ec33d38b/research/hcsn_continuous_boundary/audit/native_continuation/hcsn_qvi_native/fixtures/trained_raw.hcsnq): SHA256 143327a76405958b17ccf3ea6f7c3db50b5f4f9efca4c7f339104562a7b39299
- [trained_anchored_folded.hcsnq](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c3a090dc05ece8a6c821cd9fc39fd489ec33d38b/research/hcsn_continuous_boundary/audit/native_continuation/hcsn_qvi_native/fixtures/trained_anchored_folded.hcsnq): SHA256 0ceae27ca0dab28d059612fc88d395475e543f349c71c4122eafb3f1204e3f26
- [numpy_oracle.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c3a090dc05ece8a6c821cd9fc39fd489ec33d38b/research/hcsn_continuous_boundary/audit/native_continuation/hcsn_qvi_native/fixtures/numpy_oracle.py): SHA256 57dbe6a76220da09e29e55ca53a071c67cd9d25bff9e0ea447449e6475ede199
- [model_format.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c3a090dc05ece8a6c821cd9fc39fd489ec33d38b/research/hcsn_continuous_boundary/audit/native_continuation/hcsn_qvi_native/model_format.py): SHA256 85ffa65a857a44df54cbc4b7705d47ece6b3d441fe8cd06e01ca53e4ad806d48
- [export_trained.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c3a090dc05ece8a6c821cd9fc39fd489ec33d38b/research/hcsn_continuous_boundary/audit/native_continuation/hcsn_qvi_native/export_trained.py): SHA256 f231fba9c8280ca4c9b47d17922d5faaabfb85395d5bd92039ce032765eced25
- [training_seed271_initial.tar.gz](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c3a090dc05ece8a6c821cd9fc39fd489ec33d38b/research/hcsn_continuous_boundary/experiments/primary_training/archives/training_seed271_initial.tar.gz): SHA256 1ab993099dd0be33c78316837a4edd29f5377957fa7f7ae4f188a9eae40f4fd6
- [training_seed271_anchor_resume.tar.gz](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c3a090dc05ece8a6c821cd9fc39fd489ec33d38b/research/hcsn_continuous_boundary/experiments/primary_training/archives/training_seed271_anchor_resume.tar.gz): SHA256 6c7d1f8c118305212db55db0c2a7e2e8665d8a2d0747cf47db4ca44a35d55499

Dataset: E. Alpaydin and F. Alimoglu, Pen-Based Recognition of Handwritten Digits, UCI Machine Learning Repository, DOI https://doi.org/10.24432/C5MG6K. Official page https://archive.ics.uci.edu/dataset/81/pen+based+recognition+of+handwritten+digits declares CC BY 4.0. Normalization changes are specified above.

Publish only self-authored code, protocols, aggregate results, hashes, mathematical analysis and decision receipts. No need to upload candidate binaries, original archives or raw data. Do not include private trading materials. The one-shot test did not persist per-row predictions and was not rerun to fill that gap.
