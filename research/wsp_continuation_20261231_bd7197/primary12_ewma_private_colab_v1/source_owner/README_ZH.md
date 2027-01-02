# EWMA 剩余两个 12 维提案：独立新任务源码

本包只准备新 normal private60 任务 `wsp-bd719729-primary12-ewma-private-colab-v1`。原首轮已按正常路径收集并释放，但科学任务因日志容量失败；它仍是失败，不能由本包改写。Root 报告的原 223 条日志包含两次 HCSN 独立 KKT 返回及 20 个固定检查器返回，随后 EWMA 输入、域构造、独立构造均已返回；在 EWMA 完整域记录写入时触发容量门，两个 EWMA proposal generator 均未进入。原完整失败包、日志和 summary 的真实身份单列于 FAILURE_HISTORY.json。

本次只运行 EWMA 的原 L1、L2 两个目标，各最多 64 轮。为构造这两个尚未执行的提案，重新读取原输入并重新形成一个 EWMA 域；不重跑 HCSN 提案或 20 个固定检查器。不复用原 request key、namespace 或输出。原九模块、原九数据、原预算 4、原 354 保护行、379 域行、固定 old24、原父锚和两个目标均不改。

## 数学和调用边界

原八件数学/helper/init 以及 input_adapter.py 九件逐字复用。固定检查器模块仍会像原包一样 compile/exec 定义，`run_events` 完全不调用。新 owner 的两次 proposal 不保证在既有期限、位宽、迭代和日志上限内完成；非成功结果仍不能当作不可行性。只有原独立 KKT checker 返回通过，才声称相应连续域上的最优性。

QP `objective_value` 是后 24 列真实加权物理 L2 平方的一半；后 24 列的物理平方值为 `2*objective_value`。未计算 old24 的 L2 平方常数，不声称完整字段 L2 已算。不会量化/写入 F32 候选，不执行 C.score、模型、filter、RNG、SDK、native、训练或生产采用。

## 输入与计数

原 Stage A ZIP 仍原字作为一个私有 input；30 原成员和九数据 SHA 均核验，五个 NPZ 容器仍做 CRC，混合 TRAIN JSON 仍完整解析 384 行（其中原标签/latent 被词法解析但不用于目标）。全部 9,216 个 stored-q F64 值仍读取。仅 EWMA 被适配：354 保护行、8,496 个 old24 F64 feature、48 个 RMS、354 个 margin、6 个 NPY header；builder 与独立构造各在成功返回时可推定 192 次 F32 解码。两目标的 independent KKT 返回范围为 0..2。

两个新任务局部 ordinal 为 1、2，对应原四目标的 ordinal 3、4。原成功/失败计数不并入本任务。失败 COUNTS 仍只是已完成边界的下界；未返回函数的内部工作不能写成零。

## 资源和保全

完全沿用原 private-cpu-process-60-v1：normal 60 秒、1 CPU、nice ≥15、CPU45/46、AS1GiB；owner 更紧的 CPU38/40、AS256MiB、40 秒工作截止、45 秒 CPython 触发均保持。15 个私有 inputs，每件 ≤4MiB、合计 ≤8MiB，source ≤262144B。journal 为 2,621,440 B（保留 65,536 B final 空间）；原 JSONL、完整 ZIP、summary 合计仍须 ≤4MiB。没有调高资源、删减失败前缀或自动重试。

metadata 只做原字核验、10 个 source 的 AST/compile-only、复制既有原 ZIP、create-only/fsync/readback；不导入任务模块或计算任何目标。Root 在新 review 和 admission 绑定后唯一执行。normal plan 必须实际验证选定账号/请求/source/manifest，失败不轮换、不回放。收集保留原 JSONL、stdout/stderr、before/after attestation 与 release receipt，不能假定不存在的 outcome.resource_released 字段。

本包作者只进行了源文本、JSON 和字节/hash 操作，未进行 Python AST/compile、导入或数值执行；远端 metadata 会重新做真实 AST/compile-only。冻结后的 independent review 和 Root admission 是外部原件；false 模板不能通过执行门。
