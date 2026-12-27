# AQ fresh8：独立只读工件回算

这份脚本只审计已经完成的一次 Stage AQ 评估。它不加载模型、不读原 validation parquet、不重新抽任务、不修改权重，也不重复原评估的 48 次 F64 权重矩阵向量乘法。

当前交付状态：只完成源码静态审读、AST parse/compile 和固定身份核对；尚未执行审计脚本。冻结前已经收到原评估的摘要，因此本审计不能称为盲审或预注册的新实验。科学阈值全部来自原协议；没有把本次实测指标写成脚本期望值。

## 输入边界与身份

脚本仅打开同一 evaluation 目录中以下 9 个工件：

- `RESULTS.json`
- `COMPLETION.json`
- `LAUNCH_RECEIPT.json`
- `FINAL_MANIFEST.json`
- `FRESH_INPUTS.npz`
- `NATIVE_SCORES.npz`
- `BINDING.json`
- `SOURCE_MANIFEST.json`
- `CALLS.jsonl`

`FINAL_MANIFEST.json` 的 SHA256 必须由调用者从原监督器 stdout 或另一份已核验外部收据传入。不能只从待审计目录即时计算一个 SHA，再把它当作独立身份锚。其余 8 个文件的字节数和 SHA 与该 manifest 核对；BINDING 还必须匹配独立固定的 `60086b2…` 原始字节和完整内容。

源码身份固定为 `381592a13f9d834dbf6aadf393692fa9af7f5a7d`，原科学协议固定为 `ce019afef9e29cdff468394a04ad4eac379c2e829e23fdee49c0857f98857b50`。脚本内嵌了 10 个原 Python 文件的 SHA/bytes、原 construction 的 18 项结果门、候选身份及 binding 九文件表。运行时只核对这些来源声明，不跟随 `SOURCE_MANIFEST` 的路径重新打开源码。

原 manifest 中的 validation parquet、MAIN.stdout 和 MAIN.stderr 不会被打开或重新哈希。脚本只比较 COMPLETION 与 FINAL 中已有的相应元数据，不能把这种比较称为对上述文件的独立字节核验。目录各级和工件均拒绝符号链接；输出仅为 stdout JSON。

## 标量回算与六门

NPZ 由标准库 `zipfile`、NPY 头解析和原生二进制解码读取，无 NumPy、SciPy 或原 evaluator 导入。FRESH_INPUTS 仅解码 labels/tasks 两个 int64 成员，不解码 hidden 或 selected_tokens。三组实际 native scores 必须均为 `(16, 50304)` 的 F32，任务必须为 1000–1007，各两行。

以 Python binary64 标量 `math.exp/log` 与 `math.fsum` 做最大值平移后的 logsumexp，计算 parent、原存储 AE、AQ 的逐行/逐任务 NLL、每任务 delta、八任务等权均值、最差两任务均值及 parent→candidate KL。不输出文章、token ID 或 labels。

六门保持原定义：

| 门 | 核对方式 |
|---|---|
| 构造与 native 条件 | 与已提交 construction 的 18 门逐项匹配；不重建权重 |
| fresh8 平均 delta NLL ≤ 0 | 从实际 F32 scores 独立重算 |
| 最差两任务平均 delta NLL ≤ 0 | 从实际 F32 scores 独立重算 |
| parent→AQ 平均 KL ≤ 0.01 | 从实际 F32 scores 独立重算 |
| F64 全词表分数误差 ≤ 2e-4 | 核对原固定来源保存的三组误差和计数；不重复 matvec |
| F64/native 指标差 ≤ 1e-4 | 原 F64 指标与本次标量 native 指标比较，同时核验原记录差值 |

标量结果与原 native 指标的**审计一致性**绝对容差固定为 `1e-10`。该容差不加到任何科学门阈值上。如果极近阈值时两条数值路径的布尔决策不同，脚本保留两组实值和门结果，并判定审计不一致。

## 调用与退出语义

审阅冻结后，可在受监督的单次只读进程运行，外部限时 120 秒。该脚本只需 Python 标准库；使用 `-B`。stdout/stderr 与退出码由监督器保存在 **evaluation 目录之外**，不覆盖已有收据。

```bash
python3 -B audit_artifacts.py \
  --evaluation-dir /absolute/path/to/completed/evaluation \
  --final-manifest-sha256 ORIGINAL_SUPERVISOR_RECORDED_SHA256
```

- **退出 0 / `audit_consistent=true`**：身份、计数、事件顺序与标量复算一致；不要求科学质量门通过。
- **退出 2 / `audit_consistent=false`**：缺失/损坏工件、契约不符或指标/门结果不一致；保留失败说明。
- **`execution_complete` / `delivery_complete`**：原子进程退出和交付状态，与科学成败分别报告。
- **`scalar_primary_success`**：固定六门全部成立才为 true；所有未通过的科学门完整保留。

脚本核对六组 phase 的 start/completed 顺序、binding-before-validation 事件、2 次 backbone、4 次 head、48 行 head 输出、1024 个输入 token、1 次 AQ head 安装、零 gradient/optimizer，以及收据内一次 launch/attempt、无 retry/restart。它不据此证明外部不存在其他任务；全局作业唯一性仍需控制器账目。

报告保留原监督器完整 child wall/CPU 与资源观察，不把内部 phase 相加再冒充完整流程。审计自身 wall/CPU 单列，外部监督器需另记包含解释器启动、stdout 序列化和回收的生命周期。
