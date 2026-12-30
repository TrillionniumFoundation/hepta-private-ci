# 固定三样本完整 CPU 前向：checkpoint 接线独立窄审

## 审查结论与范围

在下列冻结版本中，没有发现阻止按既定协议执行的输入、权重注入或 PRICE→ACT 接线问题。本审查只读源码及既有回执，没有运行 encoder、重跑旧消融、修改被审源码或预判实际执行成功。科学执行是否通过必须另读实际结果及持久进程终态。

| 文件 | SHA256 |
|---|---|
| PROTOCOL.declared.public.json | 2f13472b9dfe2212b3e8519e8ee3b09fbf93c84f3a3de27a29a24b9c2e96c9a1 |
| run_full_forward_cpu_v2.py | a8bead3cd913f0d5b3ae2fe02babcd8270f5a15f28b06aab3d74d19c36792cd2 |
| forward_support.py | 648585cf7be1810dfe669dd8953030f9c26188ff5b27a48dc1ca8a7e4d1ae5b5 |
| forward_reporting.py | 15978bafc0aa819ac9f0ac8ecd44ad4b1b398b8f558cf5f1cca1bb7140a8f012 |
| forward_engine.py | af91c8929b9982fff2a71c88b8f91f48f6f7fb138873dd8dc5ce7e64e95adee9 |

逐段核对了上述四份源码和协议，并定向回读实际原 common.py 的 collate_items、DecisionModel.forward、build_model，以及原 model.py 的 RowLoRALinear、resident_model.py 的 MaskedActionLinear。原 common 源 SHA 为 09367ede4c900fba2116e3dfdfe857dce63aa717e773b63f91051a1bc1191e7f；原 scorer 与 ACT adapter 源 SHA 已由协议固定。

## 输入与候选顺序

固定 measurement index 为 0、15、31，顺序只有原序及预先声明的一次循环左移。私有包 SHA 34c39d8f2938fb30c18a611e7a9746362f523323c666c70c1de04871425d494b、601613 字节，与已执行的小型导出一致。原训练行、RAW 状态、question、target、row ID、price input ID 和原 capture receipt 逐项绑定。

原 serialize_state 的文本与 UTF-8 摘要单独核对，避免仅有规范 JSON 摘要却丢失影响 tokenizer 的字典插入顺序。源码调用实际原 tokenizer helper、build_sequence、build_head 和 collate_items，核对原序 token SHA 与已有 tokenizer 重放；左移重新构建文本、token 和 marker，核验七个完整选项 token span、未截断 instruction/state，且要求实际 token ID 摘要改变。没有用旧 marker 替代反事实输入。

左移 order 的含义是“新位置对应哪个原语义类别”。报告赋值 aligned[:, order] = logits，故语义类别 order[p] 得到新槽位 p 的 logit；argmax 也通过 order[slot] 还原。输入 item 的 label 使用 order.index(original_target)。这些映射一致。逆置换仅用于报告和语义分类计数，实际 ACT 接收原生槽位顺序的 logits，不把重排后的报告张量送回 ACT。

## 六组权重及共享上游

完整公开 base 的五个文件按原 manifest 逐字节校验；原 build_model(pretrained=False) 后 strict=True 加载完整 checkpoint。模型使用独立官方 Torch 2.13.0+cpu、FP32、eval 和 inference_mode。该路径没有调用生产训练器或 GPU 训练准入函数。

scorer.1 和 scorer.3 使用从原源码抽取的完整 RowLoRALinear 类，分别保留 rows 0..3/rank 2 与 row 0/rank 1。forward 仍是 base(x) 加两次 F.linear 的 LoRA 支路并按原 row_index 写入；没有把分解式浮点运算偷偷改成合并矩阵。

ACT 使用原 MaskedActionLinear：仅 final ACT linear 的前 64 个输入列，A 为 1×64、B 为 2×1。parent 没有 ACT adapter，直接接原 base_action；child 与四个固定候选使用相同 ACT 因子。四个候选完整 SHA 与先前实际缓存 CPU 验证逐一匹配，且与 child 的原始文件比较只允许 A3 字节区段变化。没有选择新 seed、重新拟合或重写候选。

脚本在新 CPU 环境重新物化 parent 与六组有效权重，检查每层 0.005、全局 0.0025，计入 ACT；同时保留先前历史 parent 资格的回执绑定。encoder、type embedding、两层 head、LayerNorm、各 base linear 和 temperature 的状态张量在前后计算指纹。冻结上游身份与同次张量相等检查一起构成复用依据。

## pooled、ACT 标量与实际计数

原 DecisionModel.forward 先运行 encoder，再加 type_emb，经过可选 head，之后才 gather marker 表示 m。原 pooled 是这个 h 的第 0 个位置。脚本从实际原 ACT 输入的前 768 维捕获 pooled，因而不是 raw encoder CLS，也不是从历史 cache 猜测的 pooled。

每个固定输入先执行一次未改写的 child DecisionModel.forward。其余五组参数通过原 forward AST 从 scorer 起的完整尾部计算，复用同次前向的 m 和 pooled；LayerNorm、各自 W1→GELU→head 仍实际执行。parent 重新计算自己的 h3；A3-only 候选要求 h3 与本次 child 逐位相等。

原 ACT 四标量顺序为 top1、top1−top2、归一化熵、k/255。它们由每组参数自己的 detached raw PRICE logits 在原 FP32 路径计算；没有应用外部 temperature，没有沿用 child 的旧四标量。AST 提取的 act-input-only 函数还逐位重建六次原生 child 的全部 ACT 输入，用来核对 pooled 与原标量接线；该检查没有调用 PRICE 或 ACT 模块。

因此完成计数应为 6 次原完整 child 前向和 30 次同次缓存下游，共 6 次 encoder、36 次 PRICE、36 次 ACT。模块 pre-hook 分别计数，最终与协议完全相等比较。对四候选的 stale-ACT 对照复用已算出的 child ACT 输出，不额外调用 ACT。这不是 36 次 encoder，也不是把原生 child 前向藏在计数之外。

## 执行与解释边界

预声明限制为 8 GiB、一个 CPU、单线程、nice 15、600 秒；self cgroup 解析取自 /proc/self/cgroup。固定源核对 CPU wheel、依赖锁和真实 import probe。Python socket/DNS guard 与离线环境变量按其实际覆盖范围描述，不宣称内核级网络隔离。失败记录保留，不自动换样本、调阈值、加资源或重试。

若执行完成，这个矩阵只能检验三个历史已见输入及一个预定顺序反事实的当前 CPU 前向。历史 GPU token 字节没有保存；当前重建 token 一致也不能补出历史字节证明。新 CPU h1/h3 与旧 capture 的差异只作诊断，不能继承固定旧 h1 的全域到达性结论。原保护域只部分覆盖这三个索引，且表示已重新计算；新保护漂移也只是指定子集诊断，不能把四个原保护锚点宣布全部重新合格。

ACT 的语义仍是 ACT/ESCALATE，与交易许可、Call/Put 或 NDU 收益不同。三样本的分类、顺序和 ACT 变化不是独立 holdout，不支持直接编辑优于训练、唯一定位 encoder 缺陷、真实金融收益或生产晋级结论。
