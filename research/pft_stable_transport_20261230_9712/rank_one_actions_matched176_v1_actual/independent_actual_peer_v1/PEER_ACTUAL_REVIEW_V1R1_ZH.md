# Native176 已保存实际记录的独立审阅

## 结论与范围

本轮封存记录支持 **同一进程、同一设备父模型配对的科学验收通过**。历史跨环境字节一致性验收仍未通过，组合验收仍为 false。这三个状态在科学 JSON、native stdout、科学 outer 与 Actions owner 中一致，不能将 Actions job success 或 matched pass 改写为全部合同通过。

独立审阅完成 **11,631 / 11,631** 项记录、身份、连接和成本检查。执行的是新写的只读保存记录审阅器；没有导入任何科学或产品 Python 模块，没有模型、路由查询、RNE、构造器、资格、PMF 或云调用。三个归档被作为不透明字节读取，8 个 NPZ 没有在本审阅中打开内部数组。原 NPZ 数值与舍入证书的独立复算由 Root 另行负责，本报告不把其检查数量算入自己的覆盖。

原始科学输入与输出均未修改。未打开 `PRIVATE_DOWNLOAD_CONFIG.json`。所有本轮审阅产物位于本证据目录的 `independent_actual_peer_v1/`；现有 Git 研究项目由 Root 统一发布，本代理未更新 ref。

## 固定实际身份

实际 run 为 **53138931715**，job 为 **164552028040**，attempt 为 1。保存的 GitHub metadata 给出 workflow `.github/workflows/pft-rankone-matched176-v1.yml`，执行 head 为 `69484581c57cac09b493b52e65925f0df83f0212`。run/job 均为 completed/success；科学负面历史门另外保留。

| 原件 | 字节 | SHA256 |
|---|---:|---|
| 外层 raw ZIP | 39,049,127 | `0d449da25d0f58cca993f3d64129b232c114e5fecdb19ee83bb8bb9592eecf85` |
| delivery ZIP | 47,988 | `54830da38a29aefe4e9e5507a6e5ac0178ff6a02861242adc9c84b231a8c8502` |
| 内层 NATIVE_RESULTS_ARCHIVE.zip | 38,726,755 | `d38008a037073c8cddf6702c488161b516ca867515d64b29f7b5467c3dbf8fab` |
| Actions RUN_RECEIPT.json | 45,144 | `dec459f162db9a5ffdfb1684f615efd285a1d1a63e1b37c6e0daeb1693bf82e5` |
| 科学 OUTER_RECEIPT.json | 34,473 | `8ca18a3eb0396ed98bd884243d3d2e19bacf2b5d28ee26cac6997b745f0eaf00` |
| MATCHED_NATIVE_RESULTS.json | 1,111,164 | `39ab3451f49791e4ab073f31374b56c13f29ef2210bc6c735643c182cc690fc2` |
| ROBUST_CONSTRUCTION.json | 1,075,036 | `f612d9b7f06b0119d9e389dd512d698a7452f7fe58e87b47285fd3feb0d2d1b9` |

身份来源是原 `DOWNLOAD_READBACK.json`、保存的 GitHub artifact digest、两个结果 manifest 以及本次完整文件 SHA/CRC 复核。三个归档成员分别为 **18、2、43**；逐成员路径、大小、SHA、CRC 和已经解出的文件字节一致。delivery 中的 RUN_RECEIPT 与 raw 中的原件相同；native outer 原件与 raw/provider 两处 science.stdout 相同。

内层 43 件包含 42 个已列成员和 manifest 本身。Actions artifact inventory 在最终 receipt 前列出 17 件、39,001,679 B；加上 45,144 B receipt 后，18 件合计 **39,046,823 B**，与 delivery seal 相同。它不是外层 ZIP 文件大小。科学文件合计 **38,442,256 B**，落在原 48 MiB 门内；内层 ZIP 落在 52 MiB 门内，完整 raw 产物落在 64 MiB 门内。

`zip_write_bytes_returned` 比最终 ZIP 大小多出的字节来自 ZIP header 回写，不能把累计 write 返回值解释为文件最终大小或额外科学产物。

## 调用、父子配对与路由

保存记录的全部 176 个 `call_id` 连续、唯一。每次 attempted/invoked/returned/validated 均对应；输入长度求和为 **2,272**，不是硬件算术操作数。

| 阶段 | 父前向 | 候选前向 | 每一侧输入位置 |
|---|---:|---:|---:|
| teacher | 12 | 12 | 120 |
| protection A | 32 | 32 | 438 |
| protection B | 32 | 32 | 458 |
| recursive free | 12 | 12 | 120 |
| 合计 | 88 | 88 | 1,136 |

FORWARD_EVENTS 有 **352 行**：每次一条 started 和一条 returned。returned 事件逐条等于 `forward_records`，started 先于相同 call 的返回且没有预写 invoked/validated 成功。不能把352事件误认为352前向。

最初12次父 teacher 锚点在 gate 安装前采集，因此没有 hook。后续共有 **164 个 hook**：88次候选和76次显式 parent-reference。候选实际查询88次；父 reference 强制安装父行、不查询 gate。Route events、gate trace、routing links 的 call/hidden/shape/cell/选中行 SHA 完全对应。记录的工作量是11,264次量化及域检查、135,168坐标距离累计、164次三行复制、251,904 B逻辑复制。这里核的是保存记录一致性，没有重新执行量化或距离。

88个配对覆盖全部176次前向。各对 input_ids、长度与 raw hidden SHA 相同；未修改竞争行的保存差异记录均为0。除早先采集的teacher父锚点外，父前向紧接在相应候选之前。完整 head 仍记录为 `torch.nn.Linear [50304,128]`，没有改写为单独三行 matmul；每个 model call 只有一次完整 body。

## 实际科学结果

八项 matched 科学门全部 true。12个 teacher 均选中预期 Cell，严格 argmax 为目标且原门 **margin ≥ 1** 通过。保存的最小精确 margin 为

\[
\frac{1065111}{1048576}=1.01576900482177734375.
\]

四条递归序列分别是 `[2502,4797,0]`、`[4797,2502,0]`、`[2502,2502,0]`、`[4797,4797,0]`。每条由实际上一轮 argmax 追加形成下一前缀，均三步包含EOS，12个free步的margin也均≥1；保存的最小值与teacher相同。逐步输入还与相应teacher目标前缀对应。四条不同序列不能合并成第一条。

64个保护输入均选父头，保存的完整50,304坐标logits身份相同，最大精确变化为0，argmax 64/64保持，原 **1/5000** 门 64/64通过。浮点KL测量为0；由保存的原分数逐位相同，数学上相应固定softmax分布也相同。但这里不是总体风险证明：这64个输入已经暴露，用作本次开发/保护集合，不能再称fresh holdout、iid、知识保持或泛化验收。

历史比较共88项，raw hidden逐位通过0/88、未编辑logits逐位通过0/88，历史总门0/88。历史teacher/free参考的是旧shared-W1输出，其edited坐标漂移不是当前parent效果，不作为历史门；64个保护参考是历史完整parent，edited坐标也属于该历史门。当前报告完整保留这种差别。

最终状态是 `completed_matched_pass_historical_drift`：

- `matched_scientific_gates_passed = true`；
- `historical_gates_passed = false`；
- `combined_gates_passed = false`，Actions的`scientific_gates_passed`明确是该组合门的别名。

## 构造、源与状态恢复

构造只使用同进程12个父锚点，预声明reserve为 **1/64**。记录为一次构造、12个完成Cell、1,536次RNE返回，候选18,432 B，SHA `b7b9ad7b51183facad448d451d29adc5bbbc4b47ac9f0f72e030af43eded924a`。本次只校验内嵌base64作为不透明字节的总身份和12个片段身份，核其锚点call/hash与首次候选调用前冻结的接线，没有重做RNE、点积或条件误差证书。

构造trace保留17,144次Fraction操作、605,568个输入词、3,072父词复制、最大规范分数224bit。它不是机器总算术量。`native_arithmetic_contract_verified=false`仍保留；实测通过不能倒推出Torch真实kernel已证明满足通用FP32树假设。

科学freeze有19个文件身份，加freeze自身共20文件；Actionsfreeze有28个文件身份。原归档科学源逐件匹配，当前已冻结Actions源逐件匹配；run、outer、science三层pre/post均一致。12资产pre/post与固定protocol一致；本次没有重新读取模型/checkpoint等原始大资产，其身份结论限于封存供应与运行回执连接。

模型只有一次初始化/载入/严格拷贝。76项checkpoint/expected state经唯一`embed_out.weight → lm_head.weight`重命名；loader没有增加其它键映射。7次参数观察各76项，四个stage state中75个非head参数全部匹配parent，head匹配声明的当前选中状态。最终76项完整parent SHA恢复，restore尝试与完成均1，gate/capture均安装一次、移除一次，无cleanup错误。

## 供应与真实成本

供应保持固定52对象：1个Python归档、39wheel、12输入资产；52个body GET、335,617,260 B返回，53个HTTP open含1次redirect，未超原门。B阶段保留12 requirement、12 tag及8 metadata-roster控制的已完成记录、39wheel校验；installed记录39分发包。这里只读这些实际记录，不重新安装或执行供应控制。

软件是CPython3.13.18、Torch2.14.1+cpu、Transformers5.24.1、NumPy2.4.6、Safetensors0.8.0、Tokenizers0.23.3；三个官方class源码身份匹配冻结锁。setup-python执行器是保存的GitHub hosted binary，报告明确没有独立证明其二进制等同历史Colab或官方release构建；安装后的全部RECORD目标文件也没有穷举hash。不能用这些版本相同推断跨CPU逐位一致。

| 所属进程阶段 | wait4完整CPU秒 | 到cleanup的wall秒 | 记录的peak RSS KiB |
|---|---:|---:|---:|
| A下载 | 1.127128 | 8.316429510 | 32,004 |
| B验证 | 5.480894 | 8.308795274 | 46,656 |
| venv | 0.048962 | 0.139258691 | 15,452 |
| install | 7.178978 | 8.412287811 | 75,772 |
| pip_check | 0.808988 | 0.951727505 | 37,252 |
| installed metadata | 1.655575 | 1.961569062 | 32,748 |
| science outer及其子进程 | 26.609218 | 31.609731839 | 735,764 |

这7个阶段的wait4 CPU合 **42.909743 s**；它不含setup-python Action与顶层owner自己的CPU。全部7阶段返回exit0、拥有的子树为空、完整cost可用、无UNKNOWN、无重试或cleanup错误。

内层科学child的完整CPU为 **26.285940 s**，wall为 **31.377400565 s**，RSS为 **735,764 KiB**。它包含在上表science阶段中，不能再加一次。Actions owner自己的CPU前缀为5.684176 s、wall前缀60.391642528 s；wall已经包含等待子进程，不能与上表wall相加。各RSS是记录高水位的最大值，不是同时占用的总RSS。setup-python CPU/RSS和货币费用仍为null，不能填0。

native stderr完整85 B仅为transformers cache参数弃用提示；所有供应阶段stderr为空。当前终态为normal poll，没有用UNKNOWN或超时结果推断成功。源中失败分支的完整性仍由静态审阅承担，单次正常运行未覆盖所有故障路径。

## 审阅自身的修正与保留

第一次只读审阅完整执行了11,417项，其中67项因**审阅器自身两个预期错误**失败：将四条目标链全部写成第一条（3项），以及将64个完整parent历史参考也误写为“edited值不参与门”（64项）。原V1脚本与967,689 B原结果完整保留，SHA `e732a6cda300dcb596629e62e220eb18e21a7b805c235c9d3b8b61e1ee63fc70`。这不是科学失败。

R1只读取该V1报告、原科学JSON与三个固定源的相关定义，纠正以上范围并补齐历史门的第三个full-parent条件及teacher/free连接。R1未重读归档/NPZ，也未执行科学；继承的完整custody检查与定点修正共11,631项全部通过。最终R1结果942,870 B，SHA `726e56e2258c7922d20331ec8bd64137f084cece0dc63f354e05328e21aba5a0`。

初审自身CPU/wall前缀为0.767232121/0.823890069 s；R1元数据修正为0.052477842/0.053796418 s。两者均不含最后JSON序列化、文件写出和进程退出，不算科学成本。另有Root两次审阅假设错误及最终R2原件，均保持在上级目录，本审阅没有覆盖它们或将其结果作为独立预言。

总体结论是：本次已保存实际的同进程父子配对、完整词表保留、目标与递归EOS、拥有进程终态、源和参数恢复具有相互一致的证据链。历史环境的反例、已暴露保护集、条件算术合同与真实部署/总体泛化边界全部继续保留。
