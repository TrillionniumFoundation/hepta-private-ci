# Shared-prefix v2 原件独立验收：冻结 reader

状态：只完成源码和 ast.parse 语法检查，尚未 import/执行 reader。实际数据验收须等 ROOT 审阅后的单次有界运行。
代码不导入 Torch、NumPy、原 runner/cursor 或模型，不采样、不训练、不调用 forward，不抽取或执行 ZIP 中的源码。

## 固定输入与规则

原结果 ZIP 为 1,243,496 B，SHA256 `59cbbde5704301c34c62e7b6b447912e20e20cf9cdb57c8d8e941e68f4f591d8`；49 个成员全部读 CRC。
ZIP 内三科学源、SOURCE_BINDING、RESULT、artifact-manifest 的 SHA 已写死。42 结果逐件对 manifest 的 size/SHA，拒绝缺失和重复。
历史 11 件来自 `25849acf5fbcedc22b686a3360755608ec12e16d`，共 5,469,231 B；本轮已正常只读取回并核 size/SHA256/Git SHA1。
ORIGINAL_MATERIALIZATION.json 冻结其完整身份，与原 protocol 的 11 件集合再交叉核对。此阶段没有重算旧 Natural36 指标。
历史 NPZ 只提前查看 central-directory 元数据，四份成员数为 14、12、615、138；没有借此冒称新数组验收完成。

reader 的正式验收逐项包括：

1. 四个历史 NPZ 和 38 个新 NPZ 全成员 CRC、NPY header/dtype/C-order/shape/payload 长度。拒绝 object/pickle，不执行 header 代码。
2. 全 12 终点对历史 25-step standardized output 的有限 float32、shape、原始 bytes；相等时才记录 maxabs=0。
3. 全 600 条 trace 对历史对应 slice 的六个冻结字段；另核 call 序号、conditional/unconditional 配对、原 context/noise bytes 与 class labels。
4. 全 36 checkpoint 的原件身份、state bytes、完整 metadata、step/u/预算/terminal；1/7 step 状态对应下一条实际 trace，25 step 状态对应终点。
5. 从保存 trace 的 25 个时刻加固定终点 1.0 重建 float32 grid；核其 hash。原 label 0 的 int64 bytes 独立重建。
6. 原 75 decoder tensor hash 记录对新 before/after、定义/source/package/precision binding；不再加载权重。
7. layer/context 聚合对原计数的精确 25/33 比例，逐层 8×calls×in×out，并核 329,357,721,600 MAC、600 batch/4,800 sample calls。
8. 原 18 拒绝回执、新 calls=0、负 checkpoint 只改首个 float32 且原 state hash 失配；不重新调用拒绝操作。
9. report/progress/ledger/manifest 对齐；末尾重新核全部本地输入 SHA，producer 资源与 reader 自身资源分别命名。

## 范围与资源

grid_pos/null_labels digest 只核 metadata 一致，没有重建未保存 tensor；记录的 weight hashes 相同不等于重新读取模型 tensor。
仅同一进程、同一 model instance 下新 cursor 对象恢复；没有跨进程/崩溃恢复、early-stop policy、prefix 质量、自然控制收益或总体泛化判断。
RUN_CANDIDATE.json 给出完整 argv；输出 create-only。源码 CPU soft/hard 10/11 秒、wall alarm 30 秒、FSIZE 2 MiB、CORE=0；观测 RSS>256 MiB 则失败。
RSS 是观测门，不称 cgroup 或物理内存硬限额。建议外层 40 秒；不创建子进程。
普通捕获异常保留 traceback 并非零退出；OS 强杀、磁盘或 publication 阶段异常不保证完整 JSON。ROOT 需保存 stdout/stderr/exit/verification 原件。
