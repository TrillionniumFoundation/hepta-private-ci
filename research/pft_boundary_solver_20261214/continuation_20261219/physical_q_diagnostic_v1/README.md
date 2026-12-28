# Q proposal residual：固定只读诊断 v1

本诊断由真实 transport v3 的 preparation 失败触发。原失败和原科学六源不改动；这是独立诊断，尚未执行真实缓存。它只读取冻结 TRAIN 缓存与源文件，写入全新的诊断目录；不读取 calibration、旧 final 或模型，不求 alpha，不调用云/owner，不写方向候选，不选择赢家。

## 固定问题与判据

保持原 colab_bounded：前 64 个训练行、前 32 个 protected training 行、前 16 个有序可写类别、全部 128 hidden 维、50,304 类归一化。裁去的 830 个原可写 logit 合入不可写 tail。复用原 prepare_problem.validate_training 的完整 schema、SHA 和逐例 NLL 校验；梯度表达式、rho=1e-6、beta=16、lambda=rho*trace(H.T H/N)/128 与原准备阶段相同。

原判据逐个保留：

    ||Q64 @ D64 + g64||_F <= 1e-8 * max(1, ||g64||_F)

不更换其计算表达式或阈值。另列结构化 lambda D + beta P.T(P D)/M 的 F64 与 longdouble 残差，以及原 materialized Q 的 longdouble 残差，避免混淆 Gram 形成误差和残差累加误差。

P 是 32×128，理想 P.T P 至少有 96 个零特征方向；ridge 在这些方向决定条件数。是否足以解释本次实际失败，必须由真实谱、方向和残差观测确认，当前不作数据结论。

## 注册的计算

同时报告原 NumPy direct solve、dense Cholesky、对角均衡 Cholesky、dense eigh、结构化完整 SVD 基、增广 QR、Woodbury 对照。固定三条五步迭代改进轨迹，残差分别在 dense longdouble / structured longdouble 计算，共用原 materialized-Q LU 作为 correction preconditioner。所有迭代都保留；不看结果改步数、门限或挑赢家。

附加 Q-inverse residual norm 使用 longdouble 残差和 F64 eig/SVD 基，仅为数值诊断，不是严格误差界。longdouble 是否比 F64 精确由实际 finfo 记录；不支持时明确跳过该迭代路径。共享谱/LU/SVD等成本与各方法成本分列，总 wall/CPU/RSS 包含整个研究过程。

## 部署与精确命令

部署 diagnose_q.py、PROTOCOL.json、SOURCE_FREEZE.json 三文件到全新的私有目录。SOURCE_FREEZE SHA：

    d56032dca1f5b1b8566ca884508995fcbed5f62adb627dc24df06a5af0a91ae8

root 先核源码后，用独立有界子进程启动（120 wall seconds、120 CPU seconds、1 GiB；非云）。设置 OMP_NUM_THREADS=MKL_NUM_THREADS=OPENBLAS_NUM_THREADS=1：

    /usr/bin/python3.14 -I -B -X pycache_prefix=/dev/null \
      ROOT/physical_q_diagnostic_v1/diagnose_q.py \
      --training /home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-scientific-fit-v1/fit/TRAINING_OBSERVATIONS.npz \
      --science-root ROOT/physical_owner_bundle_v1 \
      --source-freeze-sha256 d56032dca1f5b1b8566ca884508995fcbed5f62adb627dc24df06a5af0a91ae8 \
      --out ROOT/physical_q_diagnostic_run_v1

ROOT 是 /home/qian-qi/HeptaRuntimeTasks/pft-ce-ray-53fa14228509-20261219。输出必须不存在；诊断不自行设置全进程组的硬限额，由 root 外层监督器负责。源码与 TRAIN 在 NumPy 导入前固定，完成后复核。失败写入 RESULT.json 并保留外层非零退出；每方法失败也单独保留。

## 本地核验范围

LOCAL_VALIDATION.json 只记录合成数据。解析对角 128 维问题上七种方案与闭式方向范数相符、原门均通过；一个旋转秩亏、条件数约 5×10^11 的合成问题触发原 dense F64 门失败，但所有方案/迭代仍完整记录且门限不变。没有把这些结果冒充真实缓存。

