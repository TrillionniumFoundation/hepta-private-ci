# MomentBox 固定资格输入与执行协议 v1

本协议在首次 candidate / reference 执行前冻结。候选核心固定为 hepta-private-ci `9665106b544c28e3c32345b34993aaf3250e19b0` 下 `research/ndu_portfolio_continuation_20261229/continuation_moment_residual_v1/science_repo` 的十个 Python 文件；SOURCE_MANIFEST.json 逐文件记录原 Git blob、SHA256 与大小。256 位表示指有向固定网格区间算术。

## 输入与调用表

INPUTS.json 与 fixtures.py 固定全部 16 正例。前八条输入逐一对应原 QUALIFICATION_DESIGN_SOURCE_ONLY_V1_ZH.md；后八条覆盖单叶、单动作、双动作、非拓扑编号且非等深的树、第一最大 tie、给定较差完整策略、两张完整 critic 元数据、单叶全域 regret cap。P12 根的矩来自真实 child critic (0,-1/2) 的等权律，真实最深叶为 -1。

九个 metadata binding 调用、七个 residual 调用、八个 standalone backup 调用共 24 次正调用；P15 占两次 binding，不执行 backup。正例预期 17 次 inverse / completed_actions、17 个 completed_nodes。十六负记录包含九次 standalone rejection、六次 residual rejection、两次 deadline 调用，共 17 次。总表为 32 条记录、41 次公开 API 调用。

N01–N09 顺序为未知矩对象、未知端点、float、257-bit 分母、逆序 mean、基本支持空、精确二次可行门空、未知 fee、全部负 fee。N10–N15 为 critic 越界、共享 child、断连 cycle、partial policy、旧 whole-critic identity、错误 context identity。N07 固定 mean=[-1,-1/2]、second=[0,1/16]，必须触发 feasible-moment-set 门，不能由 basic support 门代替。

N16 的 late 控制在同一个 nominal Deadline 实例的 check 上安装一个测试包装：真实 Attempt 的 completed_nodes 首次达到 1 后设置该 Deadline.expired，并调用原 check。其位置是第一叶已计算、completed_nodes tick 已计入、尚未开始根 backup；必须返回 TIMED_OUT，保留 completed_nodes=1，不返回 root/policy/gap。恢复原 check 后再次调用同一 Deadline，必须在输入入口 TIMED_OUT、attempted_units=0。此控制验证失败后不输出半张结果及持久到期语义，不冒称实际墙钟调度或算术中断时延已测。

## 候选证据先于独立参考

每次公开调用先 create-only 保存 entered JSON，调用后保存实际 result/exception 与同一个 Attempt 的 work/phase/error/elapsed。所有候选输出及总计先形成 CANDIDATE_SEAL.json；supervisor 仅在 candidate 退出 0 且 seal 存在时启动独立 reference 进程。reference 不导入候选模块，先核对 seal，随后执行 Decimal 100 位精度的二分参考，每个非零逆解固定 280 步。

参考常数从固定 IEEE-754 words 还原精确比值，不换成十进制 0.02、0.005、0.1。前八条的 Phi 极值直接列为 (0,0)、(-4,-4)、(-1,-1)、(-4,0)、(-sqrt(2),0)、(-2,-1-beta)、(-4,0)、(-1/3,-1/3)，fee 端点独立列出；不调用候选的矩归一化/极值生成器。树参考从独立显式概率、完整 critic、终端区间中点和预定完整策略递归计算实际有限律值、两侧 residual 及 regret。

数值包含关系比较容差固定 1e-70；有向区间相对于独立理想端点的最大多余宽度固定 1e-45，用于排除过宽的平凡包络。Decimal 是交叉核对，不替代候选的有向算术证明。只有 32 条记录的所有检查与全局调用计数都通过，整体才记 passed。

## 实际资源与输出门

所有候选公开调用共享一个 120 秒 cooperative Deadline，且仍受核心每调用 work/arith 硬帽。supervisor 给 candidate 140 秒外部墙钟上限、reference 120 秒；两个进程依次执行，不创建重试。各进程 RLIMIT_AS=1 GiB、CPU 软/硬=120/121秒、单文件=1 MiB，core dump=0，计算库线程环境设为 1。候选每个 JSON≤128 KiB、累计≤4 MiB，参考 JSON≤1 MiB，整个实录目录≤10 MiB。若超时或失败，保留已经生成的 entered/output/log/PROCESS，不删除、不沿用原名字覆盖、不修改阈值后伪称原轮成功。

该工作为小型固定数值/接口资格执行：0 模型训练、0 模型 forward、0 原生 HIA 执行、0 owner 写入。natural population coverage 与 actual host fee 继续为 null。通过这组控制不关闭自然矩校准、端到端收益、连续策略/结构搜索、真实成本计量、完整 foundation model 或 BP 全面替代等目标。

## 重现

将十个 core 文件按 SOURCE_MANIFEST.json 的原仓库路径取出，放到本目录 science_repo 下；确保全部 source SHA256 一致。Linux Python 3.12+ 执行 `python -B run_qualification.py --out /absolute/create-only-output-directory`。输出目录必须不存在。SOURCE_MANIFEST 自身的 SHA256 存入每次 EXECUTION；预运行 Git commit 为外部不可变锚点。
