# Owner v2.1：完整写入计数及最终回执失败

状态 SOURCE_ONLY_UNEXECUTED；没有 AST、编译、native、NDU、root、训练、provider 或失败注入执行。原v1与v2完整源码包均保留，v2为be7d6520bd9a4f21facfee8d0f0655e8daa12afc。本补充只修正owner的失败表示。

## 完整写入与部分文件

head_gradient_ascent_updates_written 仅由 OUTPUT_SEALS 是否已有 AFTER.hcsnq 决定。seal 只在 write_bytes 的写入、close及逐字完整读回成功后记录；仅存在文件不再计作完成。

同时保存 head_update_write_seal、head_update_file_observation、head_update_unsealed_file_present 和 head_update_partial_presence_unknown。已经成功写入但后来身份改变，仍保留曾完整写入的事实并由 finally 的 integrity_failure拒绝整体资格；未封部分文件不能报完成一次更新。

## 最终 RESULT 失败

最终 write_json、第二次完整读回及内容一致性检查在独立 try 中。任何 BaseException 都生成新增 final_receipt_failure，并在应急 stdout中与原 failure、integrity_failure 分字段保留，退出非零。RESULT 可能不存在或只写了一部分，实际 observe 状态一并保存，不覆盖原错误。

每个错误对象的紧凑ASCII JSON不超过12288字节时完整保留，包括其完整traceback。更大的对象明确标注截断，给原序列化对象的bytes/SHA256和前4096 ASCII字节；不能将截断前缀描述为完整原件。四个有界对象及固定元数据保证应急stdout整行不超过64KiB。stdout完全不可写或进程硬杀仍需外层owner记录，不作超出物理条件的保证。

## 预算和不变菜单

普通文件仍最多4MiB，普通数据预算11MiB，总预算12MiB不变。原有1MiB最终回执预留现显式分成960KiB RESULT文件和64KiB应急stdout；因此最终文件部分落盘加应急输出也不会靠额外配额通过。正常成功stdout同样远小于64KiB。

HEAD_MENU.json保持v2逐字不变，仍12 native forwards/704ticks、一个固定head提议、16项保存合同拒绝；全部数学源、捕获源、固定输入、目标、步长和算序逐字不变。最终普通回执schema为hepta.native_head.fixed_menu.result.v2_1，应急回执schema为hepta.native_head.final_receipt_failure.v2_1。

## 待正常审查的失败判据

未封AFTER部分文件应计0、保留文件观察；完整读回seal成功后应计1；最终RESULT写、close、读任一步失败均须非零退出并在有界stdout同时保留原失败和最终失败；RESULT过大拒绝时也适用相同应急路径。这些是本版待执行的验收条件，不是已通过的测试记录。
