# Joint76 retention64：独立静态审阅与 V1R1 终核

**最终结论：V1R1 当前无剩余静态必修项。** 终核对象为未引用树 `fdfddffe27e3e3ef5edd2952b34371b7eec95172`，24文件共266848 B；freeze为3431 B / `8c3bf01919004ae859b3d190ecc7acc236f7d66163768ccd0586fc2e2b19e1fe`。以下保留V1原始审阅与问题历史，末节说明具体闭合。此结论不包含尚未运行的新64实验或单独运输入口。

## 固定对象和阅读范围

V1 对象为 TrillionniumFoundation/hepta-private-ci 未引用树 `2c8417a78f004c4768957e05cf55726a98d6a368` 下 `joint76_new_retention64_v1/source/`，23 文件共 262047 B。全部文件原字节已取得并核 SHA256，全部 11 份 Python 重新全文读取；文档、协议、冻结表、软件锁和64条文本完整读取。两个大 JSON 来源表全部解析，240 条输入投影及两套76字段模型身份逐项与固定原件比较。这里的 JSON 比较不等于重新验证权重或数组数值。

科学调用、固定输入、保持门和正常负结果接线没有发现必须修改的错误。V1 有一项必须修正的失败归档完整性声明，原发现保存在本包 V1_ISSUE_HISTORY.json，不以之后的修复覆盖历史。最终修订状态见报告末节。

本审阅没有 Python AST/import/compile、分词器调用、模型初始化、forward、NPZ 数值解码、solver、RNE、旧资格、云操作或 Git ref 更新。只进行了原件读取、静态源码推演、UTF8/SHA/JSON 元数据核对与固定预算算式复核。静态通过不代表新64分词或保持实验已经通过。

## 1. 固定新64与来源闭包

fixture 的64条 ASCII 文本、64个 id 唯一，8个预声明类别各8条，category_index/item_index 与固定顺序一致；最长文本85字符。未物化新 token_ids，没有根据本轮输出选择、排序、替换或跳过样本的分支。候选1536 B、SHA256 `3b02be7c8a3504e9b51f84e45128973757061883c976f5b83a06f52c9b62d4a7` 保持固定。作者知道旧候选结果，不能称 data-blind、iid、总体代表性或未见预训练材料。

PRIOR_EXPOSURE 全240记录逐字段等于旧 KL 的152条和 native88 的88条 forward_records 在 source/call_id/stage/label/input_ids 上的投影。原件分别为509760 B、SHA `6738b18e664cedeba03f5e790290252b7b7285f0a0d25593ec251042203f3f2e`，以及268425 B、SHA `9668fdf1a07032ece2fe8d4d52d5f1cd00b34eee46ea93cd9a2a059a5a11a0f0`。合计76种旧 token 向量，已保存输入长度5–12，token均在1..50303。未读取旧NPZ或用旧hidden/logits代替新父基线。

MODEL_CONTEXT 的 parent_parameter_state 同时等于两原件的父状态；installed_candidate_parameter_state 等于已完成 native88 的 installed_parameter_state；software 与该原件及 SOFTWARE_LOCK 一致。V1 freeze的22条与除freeze自身外的全部文件逐SHA/bytes吻合。8份复用依赖也与原blob/bytes/SHA吻合，并在本次重新全文读取，没有重跑旧资格。

## 2. 分词与冲突门

load_contract 在数值模块导入前核 source roster、协议、四资产和三数据文件。新文本重复在此前被拒绝；全文件SHA固定64条完整文本与顺序。

tokenize_and_screen 至多构造一次tokenizer，每条至多encode/decode各一次。必须逐字roundtrip、8–32 token、全部1..50303，禁自动BOS/EOS、prefix space与cleanup。全64通过并写入 RETENTION_INPUTS 和 LEAKAGE_REPORT 后才允许模型初始化。

冲突门检查旧240记录归并的76向量及所有已见新向量：完整向量相同；较短完整向量长度≥4且为另一方前缀；任意共同连续8-token窗。它不是“任意4-token共同起始”门，不证明语义新颖或训练语料独立。冲突、长度或roundtrip失败会拒绝整轮，保留部分计数，不换题、不跳过后补。

前缀两两比较静态上界为76×64+64×63/2=6880，低于代码16000门；每条新8-gram最多25个。S为实际64条长度总和，512≤S≤2048；完整forward位置恰2S≤4096。尚未分词，不能预写所有题必通过这些门。fixture中check_scope旧文字仅提152，而实际表、协议和代码检查240；这属于说明滞后，不是漏检88条，修订不得借此调整64文本。

## 3. 单模型与完整128次调用

driver 只做一次config构造、模型初始化、CPU/F32转换、safetensors load与strict copy。先核固定软件及三官方类源码身份。输出head是实际注册lm_head模块及唯一lm_head.weight，且与输入embedding不共享storage。旧loader只准同名或唯一embed_out.weight→lm_head.weight无碰撞映射、保持tensor对象并strict=True；它不独立证明全张量finite或原header没有重复键。

四个evaluator顺序构造、执行、close，各32调用及1024位置cap，caller另限全轮128/4096。两个父capture复用parent_new32，两个候选capture复用kl_new32，文件在不同目录；legacy标签不表示调用旧32题。parent.extend得到完整64顺序，候选paired[index]按同一全局prefix索引，两组没有局部/全局错位。

前64次产生本轮真实父hidden/logits；只安装一次既有三行绝对F32；后64次使用完全相同input_ids。各包局部call_id为1..32，汇总另带capture/role/global_call_id 1..128。attempted、invoked、returned、validated及对应位置分别记账，不能把预留token长度说成实际已完成硬件运算。

五次完整76字段快照为父before、父64after、安装后、候选64after、finally恢复后。安装检查完整冻结候选state、只替换三行所得完整head及其他75字段不变。finally拷回完整父head，再核全部76字段；若其他state被破坏，报告恢复失败，不能把仅拷回head冒称完整恢复。硬终止或资源耗尽仍可能阻止恢复完成。

## 4. 完整性、严格保持和全词表 KL

每次官方调用保留最后位置的完整50304个F32 logits与真实lm_head输入128维hidden；无generate、processor、采样或cache。形状、单hook、finite及cache字段都有检查。候选hidden与同prefix父hidden用uint32位模式直接比较。已返回数组在finite/hidden检查前进入pending，异常时close仍按原一次写出规则尝试保存partial capture。

旧measured_retention先比较50301个未编辑logit的完整原始字节；差异抛NEW_PREFIX_NONEDITED_LOGITS_CHANGED。这是范围完整性失败，不能继续当作只三行编辑的普通负保持结果。通过该门后，三编辑坐标由F32精确提升到Python float，再用Fraction精确相减、比较1/5000。全词表first-maximum argmax另比较，passed为两门AND。包括outside零差的oscillation²/8是这对有限原生logit的点态实数KL上界，不是全输入知识保持证明。

新KL对两行各转F64、减各自最大值、做exp/归一化与log-normalizer，用centered-logtotal形成logprob，再求sum p(logp-logq)。不会对下溢为0的概率直接取log；underflow数量和负舍入KL原样保留，不clamp、不添加事后KL阈值。没有严格exp/log误差包围，不能拿近零、平均改善或有限样本通过推断总体知识保持。

完整测量64pair对应192个精确编辑差、64个完整outside字节门、64个argmax门。近似KL计128批exp/6438912参数、128归一化和、128 scalar log、64完整词表KL和。普通保持门false仍继续全部既定64pair；只要完整性、128调用及恢复均成立，就是completed_negative、exit0。outer接受完整负结果并保留四个完整NPZ，不重试或改门。

## 5. 输出界、成本和终态

| 静态上界 | bytes |
|---|---:|
| 单调用原始logits+hidden+int64 call_id | 201736 |
| 128调用原始payload | 25822208 |
| 四NPZ，含原NPY/ZIP header上界 | 25825000 |
| 所有raw文件预留和 | 29740776 |
| source bundle/freeze/manifest及外ZIP结构后 | 30144638 |
| 再加outer receipt | 30406782 |
| 再给运输层1MiB | 31455358 |
| 正常profile所有artifacts上限 | 33554432 |

原save_npz每包32行，保留logits/hidden/int64 call_ids；没有用三行摘要代替完整词表。四包完整负结果和正结果使用同一容量。运输层仍须实际实施自己的1MiB门与最终可执行source≤262144门，不能自动继承科学包的容量结论。

父outer CPU500/510、AS8GiB、单CPU/nice≥15、NOFILE128、FSIZE32MiB、CORE0；child CPU450/460、wall480。outer main阶段550s alarm覆盖准入、child、cleanup、归档与最终写出；Python启动/import/argparse及transport准备由正常provider总600s另管。归档10s是操作前后deadline检查，普通阻塞I/O仍受outer/provider总界。AS是虚拟地址门，不是RSS上限。

wait4使用真实owned child；正常poll和观察到终态后均核deadline，迟到退出不能标预算成功。Popen attempted无返回handle时覆盖为UNKNOWN，完整CPU/RSS为null，不推断零工作。cleanup沿原5s有界owned-group规则，0额外worker，0旧UNKNOWN操作。

driver RESULTS的io在其自身write前序列化，不包含最终结果write/fsync/stdout完成；outer receipt也有自己的序列化截面。io是显式helper逻辑计数，不是全部第三方mmap、内部系统调用或物理网络。wait4完整child CPU/RSS包含真实导入、分词、模型、hash、KL与最终写出，outer/transport另列，不能重复相加。Python audit hook不是OS或原生库的完全网络/文件隔离证明。

## 6. V1 必修历史：部分归档不能宣称全部保留

V1 scan(hash_files=True)开始时把result.artifacts指向尚未完成枚举的records。遇到超限stderr、未知文件/目录、总量或枚举错误时，scan抛出，finally得到的是已收集子集；archive_all仍可能成功归档该子集。

V1 manifest却固定all_observed_outputs_retained_including_gate_failures=True。明确反例路径是retention.stderr超过1MiB，在插入records前触发OUTPUT_FILE_CAP；已有子集可以归档，stderr未保留而manifest仍称全部保留。outer整体failed不使该字段变真。

要求的最小修订是inventory_complete初值false，仅完整枚举且所有文件成功hash后true；manifest依据该标志区分完整/部分并给有界原因。超限raw仍留原地，不靠扩大32MiB、重跑科学或无限读取伪造完整归档。正常completed_negative全四NPZ路径不变。本问题已被作者接受；V1原件、原SHA和发现记录保留。

## 7. 接受边界

本报告不声称尚未发生的新64分词通过、保持通过、实际资源合格、完整collection或总体知识保留。完整数据源码审阅可以支持一次具体运行的准入判断，但不能替代实际终态及收取证据。

独立运输sourceZIP、URL、runtime、输出caps和collection协议必须绑定自己的最终身份；本报告不把未审运输代码算作已审。旧UNKNOWN身份不因本文关闭或重放。最终修订的具体字节与问题闭合见后附段及机器身份清单。

## 8. V1R1 差分终核与问题闭合

终核tree：`fdfddffe27e3e3ef5edd2952b34371b7eec95172`，prefix为`joint76_new_retention64_v1r1/source/`。完整24条身份已核；17件与V1同blob，新增1份amendment，6份已有文件更新。freeze的23个条目全部逐SHA/bytes吻合。

唯一Python修改为retention64_outer.py：25571 B，blob `68ee9f574ea4f3cf262255632b6b3702208050d6`，SHA256 `6fd9d40849a736978393697d9ea91825011630aae5c97e90e53e8930a814d491`。五处差分分别为入口flag=false、hash scan开始false、完整遍历后依据每件有效SHA置true、manifest写真实flag与部分原因、completed额外要求flag。没有改科学、模型、清理、数值或资源逻辑。

若遍历中抛出，置true的语句不可达；若个别hash失败被内部catch，identity_unavailable也阻止true；归档仍有原全部已收集身份门。因此前述oversize/未知成员导致部分归档误称完整的路径已闭合。普通完整负保持结果仍正常归档并exit0。

协议新增的完整性说明与代码一致；io最终写入截止和fixture历史152文字/实际240循环已明确。四份科学模块inputs/tokens/metrics/driver、三份data、全部64文本和8份复用依赖均原字节不变。没有为了这项修订重跑旧资格或增加新套件。

**R1_RAW_INVENTORY_COMPLETENESS：closed by static source review。** 该结论基于完整V1源码与R1精确差分，并非故障注入或运行验收。原V1对象、问题记录、差分及最终身份同时留存，最终科学执行与发布仍由Root决定。
