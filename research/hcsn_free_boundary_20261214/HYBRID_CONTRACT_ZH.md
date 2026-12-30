# Hybrid V2：独立梯度与派生 ridge 头的证据合同

本轮在 `codex-hepta-learning-artifacts` 新增可调用的 V2 证据校验 API；旧 V1 的完整 BP 发布门未改。**本轮交付不授予发布、选择、激活或生产运行权限。**

## 参数与目标

V2 区分独立优化坐标 `theta[D]` 和派生头 `W[F,O]`，同时记录独立、派生及总参数数。测试使用 11 + 6 = 17；没有将 6 个解析求解系数计为 BP 参数。

唯一目标语义为 `sum((H W - Y)^2) + lambda * sum(W^2)`，全部头系数（包括截距）正则化，无均值归一化。Host 在派发前保留预绑定身份、形状、lambda 与 abs/rel 容差。源代码、solver、graph、layout、dataset、目标矩阵、runtime、base checkpoint、请求与 generation 进入规范字节摘要。

校验器从候选读取 theta/W，从见证读取逐步独立梯度、H/Y，实际重算 `S = H^T(HW-Y) + lambda W`。每个元素使用预绑定 `atol + rtol * scale`；scale 的精确定义见 Rust API 文档，不乘条件数放宽。Lambda 在 [1e-12,1e6]，atol ≤ 1e-6，rtol ≤ 1e-8。

## 字节与范围

候选、见证、handoff 使用独立 V2 magic、固定字段和严格长度。数组为有限 BE f64，零仅接受 +0；steps/cells header 为 BE u64。V2 绑定实际原始 source bytes，并关联 candidate、witness 与完整 opaque receipt 的摘要。尾字节、重复完整记录、错误形状、负零、NaN/Inf、溢出、缺失梯度及错误计数均会拒绝。

单 blob 最多 1 MiB，九份输入合计最多 8 MiB；另有矩阵尺寸和计算量上限。H/Y 为调用者提供的私有输入，结果只包含摘要、计数及残差汇总。返回姿态始终是 `DENY_ALL`，没有通往 V1 publication 的转换。

## 实际验证

`just test -p codex-hepta-learning-artifacts` 返回 0：**174 passed，2 skipped**。新增 6 项 hybrid 测试全部通过，旧 V1 候选/发布保护测试通过。两项 skipped 是原有父测试专用 worker。

新增负例包括：改变 lambda 后重新封装但保留旧解、改变 W 后重新计算全部摘要、缺失或改变源码、错误目标、形状漂移、尾字节/重复记录、少报 cell、梯度缺失、非法数值和容量超限。前两项会因重算驻点不合格而拒绝，不只是 JSON 或摘要自洽检查。V2 handoff 也被旧 V1 解码器拒绝。

`just fix -p codex-hepta-learning-artifacts` 及最终 `just fmt` 均返回 0；Clippy 未更改源码。独立静态审查未发现阻断性问题。

原始输出保存于 `hybrid_validation.raw.log`，包含依赖下载/编译输出、174 项结果和最终摘要；最初的依赖发现前缀未保留，不能称完整 shell 全记录。Nextest run ID 为 `1bae6a8e-d323-4d98-b91e-1617ad75233f`。48.60 秒编译与 8.668 秒测试仅是本次工程运行时长，不构成性能优势证据。

## 执行源码与最终源码

完整身份见 `hybrid_validation_receipt.json`。测试时模块 SHA256 为 `39fec77818160bd6ad02fae2b4df6747b5960eaf9fe424205bb98137412a1fda`；最终为 `027bc7f438e3aa97e9ccaef90dc8f08023dc73567e9006c0d5211a4e82763c8d`。唯一变化是把“全部 numeric values 使用 f64”的注释澄清为“数组使用 f64，两个 header count 使用 u64”。机械逆替换精确重建测试时 SHA；代码逻辑未变。遵循 AGENTS.md 的 fix/fmt 后不重复测试规则，没有重复运行测试。

## 尚未成立的能力

这份合同不证明 H 来自指定图、梯度是正确导数、worker 真实执行、此前每一步均求解 ridge、任务质量或速度优势。驻点检查使用浮点乘加，未给出严格舍入误差界；尤其小 lambda 下不能把小浮点 residual 当作精确解或近最优性证书。

当前要求 2–16 cells，原单 cell variable-projection 演示没有因此取得 runtime 身份。下一阶段是独立脚本真实运行两单元循环模型，将完整梯度和 fresh final ridge 产物交给 Rust V2 校验；跨语言实例仍属于科研 fixture，不自动成为生产 worker 或发布闭环。
