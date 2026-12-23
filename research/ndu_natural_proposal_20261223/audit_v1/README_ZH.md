# 新 proposal 的独立完整原件核验器

本目录只核验新 `qualify-only` 与 `capability-train` 合同；它没有运行神经模型、自动微分或原训练程序，也不把旧 b86 完整审计的成功回执改称新实验成功。入口是 `audit_proposal.py`，完成门是 `audit_proposal_gate.py`。协议和所有代码在首次新的实际数字资格结果读取前冻结。

## 原件与来源

调用者必须给出完整原 ZIP 的 SHA、完整 source-build 回执的 SHA、配置原文、新 auditor manifest 的 SHA 和完整私有 bank 目录。程序先核 ZIP 全字节、CRC、逐文件清单，再做语义访问。47 份 producer/transport 源码、独立保存的 ENTRY 原文及其压缩字面量 envelope、全部配置和原 21 份科学源码均逐字绑定；不会执行 ENTRY 或导入这些 producer 模块。

旧 b86 的 11 文件闭包和协议全部保存并核验。实际复用的是 Bundle、bank、state、codec、tree、batch、interval 七个标准库模块；新的执行、来源、调度和完成判断由本目录实现。295 个 bank 文件在读取任何目标或 embedding 前全部哈希，语义读取仅允许固定八个 train context；结束时重新核全目录。私有源、bank、模块入口与环境的前后身份原件一并核对。原生账户归属、资源实际限制、收件和释放仍由独立 transport 门负责。

## 保存数组可以支持的结论

| 对象 | 新核验内容 | 明确的边界 |
| --- | --- | --- |
| 初始与候选 checkpoint | 全 827,147 个 F32 坐标、布局、有限性、参数盒、原始 initial/base seal；两个 head 端点的全部 nonhead 字节相同 | 不重放随机初始化或神经 forward |
| 32 步 head 训练 | 每步完整 metadata、全部 Adam 常数、顺序和参数 hash 链；第 8、32 步完整 head checkpoint、raw gradient、m/v 数组及 clipping、统计 | 其余步没有保留全数组，不能数值重放整个 32 步轨迹；投影次数和未保存数组统计仅作记录一致性核验 |
| 两步 joint 训练 | 全 old/gradient/new 数组独立逐坐标重算 `F32(old - F32(F32(scale) * gradient))` 后 clamp；第二步必须来自尚未提交的第一步 | 证明保存更新方程与字节一致，不证明原梯度是正确导数 |
| 实际输出 law | 复用固定独立媒体解析、质量及区间核验；每批 8 树、608 payload、584 终端原子；重新计算 completion、各模态质量和选择门 | 不把原 soft proxy 当作实际序列化 NDU，也不把额外 phase work 塞进旧 fee |
| 新数字资格 | 八个完整数组、38 行输入与 scalar provenance、argmax/EOS、完整 dtype 比较、32 原 objective 的固定 FD stencil、六步 F32 Adam fixture | 未保存的 F64 logits、完整 analytic gradient、softplus branch tensor 属原观察记录；不声称重演 |

全部实际候选先完成再按固定顺序选择。head 两个端点必须维持公开 state、policy/count 和每个 nontext 原字节；破坏此项会中止。warm 候选要求 completion failure mass 为零、文本平均质量严格提高、`L_new - U_anchor > 2^-32`。joint 候选相对 warm 还要求四个模态平均质量全部不下降。无 warm 通过则只允许三批实际 law；有 warm 才允许五批，第二个 joint 从未提交的第一个继续。所有拒绝候选保留。

## 前置数值记录界

原科学资格的 scalar/batched、F32/F64、analytic 与 FD 容差没有改变。为核对不同标准库与张量库的记录，另行预定以下一致性界：F64 L2 允许 `16 ε n ||x||₂`，零向量必须精确为零；tanh 重建允许 F32 绝对 `4·2^-24`、F64 绝对 `8ε`；方向点积允许 `8 ε n Σ|gᵢdᵢ|`，其中 `ε=2^-52`。这些界只用于保存值与独立重建值的一致性，不是科学阈值的替代，也不是同一 reduction/libm 指令流的重放。

## 命令与完成条件

实际调用需使用已封存的外部身份。以下路径是占位参数，不是可直接使用的科学请求：

```bash
python -B audit_proposal.py \
  --archive ORIGINAL.zip --archive-sha256 ORIGINAL_SHA \
  --config CONFIG.json --build BUILD.json --build-sha256 BUILD_SHA \
  --bank-root PRIVATE_BANK \
  --source-manifest-sha256 NEW_READER_SHA --output NEW_PRIVATE_OUTPUT

python -B audit_proposal_gate.py \
  --output NEW_PRIVATE_OUTPUT --source-manifest-sha256 NEW_READER_SHA \
  --archive-sha256 ORIGINAL_SHA --original-process-exit-code 0
```

输出目录必须全新，且在公共 research 树之外。`AUDIT_CONTENT.private.json` 先保留 pending/false 状态；完整 `OUTPUT_MANIFEST.json` 成功之后才写 `TERMINAL.private.json`。成功还要求原进程实际 exit 为零、所有文件逐字在清单中、没有 `FINALIZATION_FAILURE.private.json`。即使成功终端原文已落盘，后续持久化失败也由 false override 优先否定。异常全文和失败前缀保持原字节，不能仅凭 stdout 的 `passed` 字段判断完成。

训练所需 `natural-proposal-loss-admission-v1` 是 root 在完整收件和新的独立审计通过后生成的派生准入回执，明确不是原生执行记录。训练程序和新审计都绑定其全文 SHA、此前完整原 ZIP、新 audit 身份、来源、环境、初始值、零更新/零 eval 以及全部固定资格计数。

## 本目录的合成资格

`qualify_auditor.py` 预先固定 40 项检查。完整 F32、F64 和整数 fixture、所有故障变体、原进程 stdout/stderr/exit 和源码快照均保留。`qualification_fixture.py` 的 constant objective 与 zero gradient 是人为的 reader 输入，**并不代表真实 loss 的导数资格**。source fixture 只读固定源码和公开环境 metadata，不读 bank。完整 orchestration 与 1/3/5 批调度测试明确 mock 数学、环境与 bank 内核；它们只检验新调度、文件覆盖和失败保全。实际媒体、质量与 CE 的原 helper 闭包保持不变。

```bash
python -B qualify_auditor.py \
  --output NEW_PRIVATE_FIXTURE_DIRECTORY \
  --core-source-root FIXED_SOURCE_ONLY_SNAPSHOT \
  --source-manifest-sha256 NEW_READER_SHA
```

这里的执行资格只覆盖已观察的 POSIX 文件系统语义。未经后续完整实际原件核验，不构成新数字资格、训练成功、能力恢复或泛化收益的结论。原始异常可能包含主机路径，保持私有；如需公开摘要，只能另行生成明确标注的路径脱敏呈现，并绑定未改写的原始字节身份。

## 输出路径准入修订

在 f810 闭包的第二序号 40 项资格之后，最终交叉源审发现输出可误置于 bank 子目录而先污染原件命名空间。旧 f810 全源、根审和 40 项原件完整保留。新版本在任何 mkdir 前拒绝非 canonical、已存在、symlink 或位于已解析 bank 根内的输出，并将 bank 根纳入原输入的祖先排除。独立 `qualify_output_admission.py` 仅执行七项 POSIX 路径资格；不会重跑旧 40 项，也不把旧结果改称新闭包的一次完整执行。正常 outside 路径只运行到真实 create-only 构造器，随后在任何 REQUEST、source、bank 或科学语义读取前停止；被拒路径连构造器都不能进入。测试所造两个 symlink 的原始 link words 和全部文件保留在私有资格归档中。
