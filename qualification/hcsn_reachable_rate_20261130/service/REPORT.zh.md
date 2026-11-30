# 同一语音任务上的候选采用、保留旧模型与冷读

在固定的主分支 `ba8f68bf75d2cefd8238a6af7fac6f626796b0e7`，两个真实任务梯度候选都通过了 Rust 的 HCSN 候选发布。独立进程对开发集评分后，一个候选达到事前规定的采用条件，另一个保留了原模型。新进程通过带签名的 CURRENT 和每次使用前的重验读出模型，两个分支都在官方测试集上重现了被选模型的全部预测。权限是本地试验信任根的 `DENY_ALL`。

| 顺序和动作 | 开发集正确数 / 400 | 官方测试正确数 / 2,200 | 官方测试交叉熵 | 最后给消费者的模型 |
|---|---:|---:|---:|---|
| A 的训练前模型 | 25 | 162 | 2.30651 | — |
| A 以 Adam 0.003 更新 16 步 | 308 | 1,638 | 0.85104 | A，74.45% |
| B 从 A 继续，以 Adam 10 更新一步 | 40 | 221 | 1,807.18306 | 保留 A，74.45% |

本次使用 UCI Spoken Arabic Digits 的官方测试集，22 名测试说话人共 2,200 条语音。每个训练批次 24 条，400 个开发样本与用于训练的行隔离。B 故意采用过大步长检验拒绝路径。绑定中的 12 个实际单元来自两层、每层六个单元的共壁永续美式 put 网络。训练进程在全部 2,164 个可训练标量所在的参数张量上获得了有限梯度，逐个张量核实有非零梯度和数值变化，并核对 12 个输入投影行各有非零梯度。开发门槛要求交叉熵严格改善且准确率至少持平。其他研究已使用过这个官方测试集。[UCI 数据](https://doi.org/10.24432/C52C9Q)

`prepare_hcsn_publication_v1` 和 `LearningArtifactOwnerService::publish` 来自上述固定主分支。两个候选均得到候选收据。错误任务绑定和被改动的工作收据在发布前失败，同一候选二次提交返回相同收据。A 的选择使用不同身份的 Ed25519 测试签名，并绑定独立评价文件摘要。冷进程使用 `ArtifactOwnerCurrentReaderV1::open_existing`、`ArtifactSelectionVerifierV1::verify`、`load_selected_candidate` 和 `RevalidatingCandidate::with_current` 加载并核实磁盘上的实际权重。B 的负向控制没有签出新的选择，其消费者重新验证 A 的签名和 CURRENT 并读取 A 的实际模型，预测摘要和 2,200 个测试结果与 A 逐位相符。重新生成新的 Cargo 构建目录及全部语音中间文件后，两个基础模型、候选、冷读权重及官方测试预测都与首次运行逐字节相同。[发布入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ba8f68bf75d2cefd8238a6af7fac6f626796b0e7/codex-rs/hepta-learning-artifacts/src/hcsn_candidate.rs) · [选择与消费](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ba8f68bf75d2cefd8238a6af7fac6f626796b0e7/codex-rs/hepta-learning-artifacts/src/selection.rs)

项目原有候选单测使用合成收据，新测试将真实张量和任务梯度接入同一发布代码。发布器核对训练规则标签、声明的覆盖量、摘要、谱系和持久化发布条件。梯度的实际数值、权重变化和泛化收益由工作进程及独立评估核验。使用固定 Rust 1.96.0、该提交的 Hepta 源码和仓内 curve25519/getrandom 补丁，原生 artifact suite 有 122 项通过。一个实现进程终止测试的子工作项按设计标记 ignored，其调用方终止与重开矩阵通过。[原有 HCSN 单测](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ba8f68bf75d2cefd8238a6af7fac6f626796b0e7/codex-rs/hepta-learning-artifacts/src/hcsn_candidate_tests.rs)

普通线上服务仍有具体缺口。本实验对每个候选使用独立的一代发布库，B 的真正基础模型正是 A；保留 A 后从其已验证的库读回。本地测试只存在研究签名和独立进程。真实人的签批、shadow、canary、正式共享库中的连续代际、主分支常驻 Agentd 的 HCSN dispatch、真正的服务重启、在线下游调用仍无原运行记录。我们实际调用 `record_verified_selection` 尝试在缺少生命周期前序事件的情况下登记正式选择，原入口拒绝，日志头没有前移。主分支 Agentd 的 `propose_agentd_plasticity_v1` 已有独立的 `NoAdmissibleUpdate` 参数可塑性入口，另行编译了含 20 余个仓内依赖的固定原生可塑性代码，该产品模块的 9 项单测全部通过，包括一个由独立评估者见证并持久化 NoAdmissibleUpdate 的真实函数调用。主分支 HCSN 候选的发布 API 与该产品模块之间没有找到命名调用。研究分支的 Agentd 签名 worker owner 实验和 ordinary 私有 Candidate/NextUse 接线是另外两条证据链，后者的可行性记录指出其 fixture 缺少完成原有常驻服务正向采纳所需的输入。[Agentd 参数可塑性](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ba8f68bf75d2cefd8238a6af7fac6f626796b0e7/codex-rs/hepta-agentd/src/plasticity_host.rs) · [研究分支 Agentd](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4ffb2a4e368c5a373e839839417eea0b25043648/qualification/hcsn_training/PRODUCTION_COMPOSITION.md) · [原 ordinary 调用链的审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7dd5b5efe75de6a950f0c9ba9acf6856f6df997e/qualification/learn-ordinary-ce434/private-original-adoption-dispatch-453-20261112/mechanism-feasibility.json)

在同一候选目录运行 `python replay.py --git-dir /path/to/.git --work /new/run --speech-packet /path/to/speech-packet --archive /path/to/spoken_arabic_digit.zip --python /path/to/torch-python`。输入的 speech packet 包含本研究已归档的 `native_compare.py` 和 `native-direct-runner.zip`。纯数值工作使用 PyTorch 2.6.0+cpu、NumPy 和单线程。生成的每个 job 下保留独立批准、训练、发布、选择或保留、冷权重和重算测试记录。汇总在 `RESULTS.json`。
