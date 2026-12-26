# 同一概率读出边界：SVD 与强 L-BFGS 的登记比较

本目录交付新的源码、数学范围、固定协议与合成检查。**目前未读取 case_01/02/03 的真实保存矩阵，未打开 checkpoint，未执行实际模型。** root 须先复核、冻结并发布源码，再决定顺序运行登记的数组比较。目录不修改此前 probability、margin 或 stored-head 实验的源码和结果。

## 比较什么

三个既定 Alice offset1024 case 含 EOS 的长度为 9、17、33；复用概率实验的同一父模型、16 保护行、可写唯一目标 token、恒等参数度量和路径概率 rho=0.95。每臂的输入 H/P/R 完全相同，从零增量开始，求解同一目标：

\[
  \min_{PU=0}\frac12\|HU-R\|_F^2.
\]

| 臂 | 计算方式 | 比较口径 |
|---|---|---|
| svd | 保护子空间消元后直接 SVD 最小范数解 | 分解与重建成本完整记录 |
| lbfgs_shared_svd | 共享并支付同一 SVD 预条件，真实 Torch autograd + strong Wolfe L-BFGS | 主强基线；不把预条件成本当零 |
| lbfgs_native | 原保护子空间坐标的真实 L-BFGS | 条件数对照，不单独作为速度主张的基线 |

之所以保留共享预条件臂，是因为对方也应享有相同的缓存信息。其精确算术 Hessian 为恒等阵；代码仍在每次闭包中计算原 A @ (B @ Z)，并执行未修改的 Torch 优化器。详见 [THEORY_ZH.md](THEORY_ZH.md)。这不是首次匹配比较：NDU 已有相关研究，来源见 [SOURCE_REFERENCES.json](SOURCE_REFERENCES.json)。

本实验只比较冻结特征的条件读出优化。它不测全模型 BP，不证明从单对 input/output 唯一求整个模型，不证明去中心化训练加速。任何完整流程成本和速度比，在特征生成及真实安装验证未计入前保持 null。

条件计时从固定 backend 准备完成后开始。每臂先做一个固定2×2单位阵 NumPy SVD；L-BFGS 另做与实际 H/P/R 无关的标量目标 0.5(x-1)^2，从0执行一次迭代，严格计入两次 warmup closure/backward。这样首次 Torch optimizer 的惰性库导入不会混成目标优化的优势。所有准备时间与调用均单列，完整 worker 墙钟/CPU仍包含它们；实际 case 始终重新从零创建优化器和参数，初始化、分解和求解成本仍在条件计时内。

## 固定质量、预算与失败

[PROTOCOL.json](PROTOCOL.json) 固定所有参数。L-BFGS 使用 CPU float64、单线程、历史100、最多1000迭代/5000实际闭包、梯度容差1e-12、strong_wolfe。内部线搜索与曲率阈值以原库源码哈希固定，未因合成结果或真实结果调参。

统一 NumPy float64 核对原 H/P 方程，要求目标最大绝对残差1e-6、相对 Frobenius 残差1e-8、保护最大漂移1e-8；另外核对与 SVD 的更新、能量和目标差异。主比较要求固定截断规则下 P 和 A 满行秩；截断或不可达不能被隐藏为成功。梯度容差是否达成和外部质量是否达成各自报告。硬闭包预算/非有限异常丢弃整个候选，不能选择已看到的最佳试探点。

计数分开记录 closure_invocations（含预算门口被拒绝的回调）、closure_calls（已开始的目标计算）、closure_budget_refusals 与实际 backward 次数。预算拒绝不会计成目标或梯度计算；含固定 warmup 的回调、目标和 backward 总数另列。异常结果即使写有成功标志，也必须保留完整质量门、有限成本和来源身份才能进入时间比；汇总失败仍保存 complete=false 的终态并撤销时间比。

每臂每 case 固定3次新进程，共27次；每次墙钟上限120秒，顺序执行，轮换固定顺序，不调参、不重启、不替换失败。任何配对只要有一次未达共同质量，就不给该 case 的匹配时间比。全部观测保留。

## 文件与当前验证

- [matched_readout.py](matched_readout.py)：纯数组数学核心；仅执行 L-BFGS 时导入 Torch。
- [run_registered_arrays.py](run_registered_arrays.py)：一次 case/arm/repetition 的独立进程。验证登记 commit、全部源文件、协议、包版本及输入 manifest；不加载大模型。
- [run_registered_study.py](run_registered_study.py)：固定27次顺序计划、逐次日志/回执、失败保留与严格汇总。每个子进程的完整墙钟/CPU由外层实测。
- [check_synthetic.py](check_synthetic.py)、[SYNTHETIC_CHECK_RESULTS.json](SYNTHETIC_CHECK_RESULTS.json)：合成系统的联合约束 QR 独立参考、真实 autograd/有限差分、强预条件、预算拒绝、秩退化、不可达、输入检查。

合成计时只用于功能检查，不能当真实 case 的性能结果。合成报告绑定检查时的源码 SHA，所有真实数组/模型读取计数为0。

## root 发布后的执行接口

当前故意不生成真实输入 manifest。先创建 SOURCE_FREEZE.json，其 files 字段把登记源文件相对路径映射到 SHA256，并将源、协议、检查、独立审阅和 freeze 一起提交发布。source freeze 本身不放入自己的 files 映射，避免自引用。

只有发布后才从既有概率流水线构造三个数组归档，各自包含 float64 的 H、P、R 和 int64 的 targets、writable。P 是父模型相同16保护行的精确 float64 拷贝；不得使用保留64行拟合或选择超参数。R 必须由原数值模块构成，不允许重新设计容易的目标。

输入 manifest 使用如下合同；SHA 字符串必须由实际字节生成，示例不包含真实数据：

```json
{
  "schema": "pft.matched-readout-inputs.v1",
  "registration_commit": "<published full Git commit>",
  "source_freeze_sha256": "<SHA256 of published SOURCE_FREEZE.json>",
  "rho": 0.95,
  "probability_boundary_module_sha256": "f1f7bc7693b62e97785620c01f8846bb74e10a64cc5420e673b4d03290b6c37a",
  "parent_state_digest": "<same parent digest for all cases and arms>",
  "upstream_probability_input_sha256": "<original input archive SHA256>",
  "cases": {
    "case_01": {
      "target_count_including_eos": 9,
      "archive": "case_01_arrays.npz",
      "archive_sha256": "<archive SHA256>",
      "arrays_sha256": {
        "H": "<dtype-shape-byte hash>",
        "P": "<dtype-shape-byte hash>",
        "R": "<dtype-shape-byte hash>",
        "targets": "<dtype-shape-byte hash>",
        "writable": "<dtype-shape-byte hash>"
      }
    },
    "case_02": "<same schema, 17 targets>",
    "case_03": "<same schema, 33 targets>"
  }
}
```

逐数组哈希采用 matched_readout.array_sha256（dtype字符串、shape元组字符串、C连续字节）；归档和 manifest 使用普通文件 SHA256。根输入身份还需在上游报告中说明 R 的实际来源，本 worker 不从模型重建 R，因此不会自行证明伪造或来源不明的 R 正确。

发布后可先运行不读实际数组且不导入 Torch 的 source-only 检查：

```bash
python run_registered_arrays.py --source-commit <published_commit> --check-only
```

固定研究入口如下，输出目录必须尚不存在；参数不是修改优化设置的入口：

```bash
python run_registered_study.py \
  --source-commit <published_commit> \
  --input-manifest /absolute/path/REGISTERED_INPUTS.json \
  --input-manifest-sha256 <manifest_sha256> \
  --output /absolute/path/new_actual_array_run
```

每个 worker 仍可单独复核一次登记条目，但根实验计划不得用手动重跑替换失败。study 入口保留全部27条计划、stdout/stderr、RESULTS、候选与回执。complete 表示程序观测与完整性齐备；scientific_success 才表示共同质量达成；两者不混用。超时或 worker 死亡保留失败回执，缺少结果不会补成成功。

## 后续真实模型验证仍需做什么

数组解通过后，须用既有概率运行时对两种候选作同样的真实头安装，验证完整 teacher 前缀的路径概率（含 EOS）、实际 greedy、full-V KL、16保护、64保留及全参数/缓冲恢复。float64 提议和安装后 float32 行为分别计量。特征/缓存构建、分解、优化、安装验证和同步的成本必须按同一范围合并；本目录的条件时间比不替代这些证据。
