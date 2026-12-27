# T V2 独立源码审阅

## 结论

在所审固定源码和执行合同范围内，未发现阻止本次实验的确定错误。该结论不代表科学已通过，也不保证实际时间、内存、LP 或磁盘预算完成。候选从未导入；本审阅没有模型、LP、native、FD、VJP 调用，没有读 private descriptor/target 正文，没有修改候选。

绑定 SOURCE_PACKET.json：848397 B，SHA256 93cb07cfd5542ce8886b59e552450d301752c90e9ccc1ec639a3e04f9a911947。科学 MF d91aa2491f27987668e898cab9d7c4e6820d7925529e31c6bbd2abdd1d7fe4cd；执行 MF 44f2865d0238a25b0ddde0e6f98dcc37018af21bbae540b814150ef3ff30e309。

60 科学 payload、6 执行 payload、两清单共68文件逐字/哈希核对；53 Python 仅AST/compile；41继承原件逐字一致。冻结前164检查保留，最终身份248检查和合同12检查全过；之前审读的Python均未变。

## 关键接线

- original_t/text_block.py：6392个共享W/b、固定β，使用实际 composed readout 的16features；paid路径先实际16tick，再terminal readout。只改首min(4,missing)个byte的94 ASCII logits；mask仅来自observed memory，完整hard输出独立核。
- research/text_block_generation.py：Direct与paid使用同一模块、原owner/kernel/输入/codec和资源上限，Direct可少花。原V1 begin/before snapshot已整体移入try，异常前缀不遗漏。局部PB的βgf、βg、βW转置g正确；与原head featurebar相加后只进一次readoutPB。不称global initial/action/C0反传。
- tb2_owner/generation：原23块829287词完整恢复并核identity；候选只重算T/codec，复用同次固定state/readout/head，不复用旧G/M；新owner及缓存绑定精确，末尾原参数再核字节。
- tb2_recording/targets：初始12bundle全部返回、group flush/连续原字/typed读回后才放文本监督；最终12bundle同类seal后才放其余6完整目标payload。返回、recorded和durable分开；最终finish/close/全部typed/source-after/PROCESS/normal/两ZIP联合成功。
- tb2_training/objective：两个固定LP只提案，完整矩阵/返回留存；exact F64参数margin不充当hard或最优证明。24行实际四模态hard score、96payload、8fresh native LINEARIZE、0VJP，完整菜单含base、same-T static、dynamic和独立strong Direct，候选全部拒绝也可完成实验。
- 费用原PRICE/路径规则保留，root/setup/copy/额外root费用只收一次，新增T终端1单位。它是规范tariff，未标定成硬件成本；离线枚举/训练/记录不等于单路径部署工作。

## 必须准确描述的目标暴露

另只读原producer源码和c36ab08a清单，核range_cohort_window、range_window_once、epic_media_windows全文SHA；没有打开实际private文件。

完整descriptor的row含target_utf8_hex和annotation narration，因此文本监督最早在初始seal之后的target_descriptor_read出现，不能推迟算到后续text payload read。trace不含原image/video pixels或audio samples；含时间/坐标、SHA和audio saturated_samples等目标派生统计。故“最终seal前未读其余6个完整payload”成立，但不能扩写成“没有任何其他模态目标派生信息进入进程”。当前冻结训练函数只收到两个文本解码值与public/features，没有消费trace；生成模块也不接收descriptor。此为冻结调用图审阅，不是恶意代码/OS能力隔离证明。

作者Range修复已核：真实返回先保存，再解析{row,source,targets,trace,partial_source}；row/source与公开metadata及4个target name/bytes/SHA完全比较。旧顶层ordinal假设已移除，原件和diff保留。

## 固定数量、预算与边界

独立重建1208 named calls、647 snapshots、3063 captures、2 events、3065 frames；128 q_step、10新input/initial/四头forward、22 T forward、24 compose、208 decode、96 quality、24 joint quality、2 LP、8 LINEARIZE、39 native callbacks。Direct两次各9项、paid八次各31项，局部before/after共532 snapshots；2×1208+647=3063，另2事件。失败只能报告实际前缀。

science180s包含record/readback，child240s、normal300s、1CPU/2GiB、raw768MiB、scienceZIP1GiB、outerZIP2GiB、free4GiB。child CPU190/200与native20/25是各进程限制，不是共同200CPU秒总限；合同已明确。

两行均已暴露开发数据，不是holdout。T不改变actor/kernel路由；本矩阵是fresh hard NDU forward/menu验收，非full NDU gradient训练。操作员先前staging I/O单列，不称project-wide零目标读取。后续真实预算、状态/全部原件/归档门须独立通过；不需要为本静审增加科学矩阵或更改已冻数值。
