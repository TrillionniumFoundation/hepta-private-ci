# 全局 PMF 混合审计：reader、资格与 runner 独立静审

审阅者 `/root/hepta_neuron_audit`，仅全文源码及已保存元数据静审，没有导入或执行本方案、解码实际 PMF、运行模型、DP、LP 或合成资格。

| 输入 | 字节 | SHA256 |
|---|---:|---|
| saved_inputs.py | 6154 | f368b291ce04d8cf23a10e3667d8f5c008f44a372d864156bc0608c93d2b54da |
| qualify_mixture.py | 4102 | 8d43e7ec784d52de26a78a450091d4c6526df9f70b7df3ef4943ed7118c5f205 |
| run_once.py | 8946 | a2ff4837b6a4ad0ae9c9161acd829cc8abfc023c73da279f4dcc53b25f146d31 |
| PROTOCOL_DRAFT.json | 3226 | a1b2c854650c175761f34855efc1ce1b9a8d2e8fe83bbdd2fef3c665cd40ad91 |
| directed_mixture.py | 7467 | a5244e46060a2ea02b8c82493928461a890e805bf268b12415ce6032ade38f3c |

## 执行前阻断：原世界 split 轴

此版 reader 要求所有 `obj['split']` 属于 `('iid','ood')`，与已冻结原 305 轴不符。原轴含 `old:1, train:16, validation:16, iid:136, ood:136`。这点来自已有候选/审计的身份元数据，另在已完成 Q64 保存输出的 split 字段汇总中核实，未执行 pooled 数值计算。原第一例 `old33_00_old_00` 的 split 为 `old`。

必须在正式冻结前修正为完整原 split 集合并核对应数量；`all` 仍是 305 世界，`iid` 和 `ood` 各自是 136 世界。不能删除 33 个旧世界来使 reader 通过。建议同时把 group 数量 `development177:177, previous_validation64:64, new_confirmation64:64` 及固定有序世界身份纳入接纳条件。修订后应另保存原版与最小 diff；本审阅不授权修改已冻结的原 305 结果。

## 其余已核项目

reader 每批读取固定索引中的 BATCH、PAYLOAD、audit ZIP，合计 60 个唯一绝对路径。每个文件核长度、SHA256、单链接普通文件和读前后 descriptor 元数据；每个 audit member 核压缩字节与声明展开长度，BATCH 与 expanded audit 的 index/case_id/group/split/source_stage 一致，批顺序与每批数量一致，最终 305 个 case_id 唯一。完整输入索引本身与原 aggregate 成功状态另有固定 SHA。

代码只从 audit case 中取候选已保存的 `laws[law].chosen.payoff`；基线只取 `evaluation_files` 中六个明确 PMF 角色，通过 content-addressed objects 成员读取，不解码 world/graph 成员。E6/R3/C 均采用原完整二元兑现支付分布。它不会重新推导策略、转移、终点 posterior、占用率或 DP。

全量原 audit ZIP 已由固定 SHA 绑定；读者还核 report 的完整 case 轴和已保存元数据。若未来扩大为非固定输入读取器，需要另行明确 outcome/optional-field 合同，不能把本次固定真实工件的已验前提当作对任意输入的资格。

合成资格先运行 16 个固定分布 × 4 个固定 scale，共 64 个包络检查，再运行 6 个坏输入拒绝。参照函数独立枚举真实损失支持上的 exact hinge 最小值，不复用 integer tail-fill。包含负损失、非二进制分母、部分尾原子、全部质量被 floor 掉、大分母以及逐世界风险改善但全局混合恶化的反例。反例的均值、风险及固定 utility 交点与解析式一致。资格源码没有选样、随机或实际模型访问。

`run_once` 先完整核源码、协议参数、固定索引与原 aggregate durable succeeded/exit0 状态，再运行并保存合成资格，之后才读取实际 PMF。共固定 24 个混合分布与 18 项比较：三种 selection、两 law、四模型/三基线。候选与基线绑定同一有序 world-axis SHA；固定 kappa 网格不选择候选。

资源合同为单核、nice≥15、CPU 90/91 秒、AS 512 MiB、NPROC 1、NOFILE 64、单文件与总输出 4 MiB，终末预留 128 KiB。内置 alarm 120 秒，外部冻结 launcher 还需真实施加 150 秒 GNU timeout；仅代码注释或协议字段不能代替实际外层命令。`sys.set_int_max_str_digits(20000)` 已覆盖核心声明的 4933 位词法门。cp437 在安装 audit hook 前显式预载。

所有写入为 exclusive create；输入 hook 只允许明确固定路径，禁止网络、子进程及 fork 类操作。输出在写前检查累计大小，末尾重新核源码字节。END 与打印 complete 在最终 postflush 资源门之前，因此完整结果必须同时要求原 H durable exit0、完整日志且没有后续失败；不能单看 END 或第一条 stdout 判定完成。协议对此已有明确要求。

除了 split 轴阻断，当前全文未发现新的数学或控制流阻断。待该最小修订及最终冻结 launcher/协议身份核对后，才能接受本次执行。
