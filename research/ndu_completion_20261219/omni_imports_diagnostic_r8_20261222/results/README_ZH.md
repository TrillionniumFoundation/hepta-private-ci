# Omni R8 imports-only：实际拒绝已定位
本轮provider仍为 **failed / exit 1**。新诊断记录捕获了拒绝模块和路径；来源检查没有被放宽，imports_closure没有通过。
## 实际观察
- 模块：`sitecustomize`；原文件名：`/usr/lib/python3.13/sitecustomize.py`；解析后路径：`/etc/python3.13/sitecustomize.py`。
- 阶段：`imports / module_loop`；规则：`unowned_loaded_file_outside_declared_system_roots`；原467B拒绝记录逐字保存在 ORIGINAL_IMPORTS_REJECTION.json。
- 完整模块快照包含10,064项，1,239,554B，SHA256为729df501c9fd9495883817862a520f59df1743393847c0ff9f60b9fef8dba159；快照明确admission_checked=false。
- 拒绝记录与快照中的模块名/原文件名逐项一致。目标文件内容和逐层readlink链没有被本轮记录；不得据此声称其官方来源或允许加载。
- 原R7没有保存具体拒绝模块。本轮不能补填其未知字段，也没有重跑R7。
## 真正退出与释放
- 唯一provider job为ac74028e-4078-4145-b240-e35249c0bb6f，实际exit1，云进程组已停止。
- 原运行控制H为1a2a2265543-d253-11af3，actual0，2511B stdout / 0B stderr双EOF；控制成功不等于provider成功。
- 受管worker实际wait1，最终ECHILD、observed=[]、无timeout；installer实际wait0且同样完成收尾。
- 官方正常release H为1a2a22d63ed-d253-11bba，actual0、phase=released、一次release提交、1519B/0B双EOF；原ownership字段不改写。
## 已做与未做
保存事件记录了36次required_import_passed、36次official_wheel_verification_complete，以及3次RapidFuzz小CPU探测的调用与返回。它们不证明完整loaded closure或四项ABI资格通过。
运行进入provenance_imported阶段后，在首次imports_closure的模块循环中拒绝，尚未完成该检查；没有继续maps全覆盖、ABI、meta、checkpoint加载、模型构造或生成。
worker保存的pre_ready两计数为0、text_records为0。原external summary的actual_requests/actual_backbone_forwards为null，本投影原样保留，不以推测数值替换。
完整source/30inputs首末身份相同，诊断I/O错误、worker cleanup错误、journal错误均为空；没有因观察到路径而新增允许规则。
## 原件与核验范围
五份provider artifact全部由官方fetch取得，再用file_info核对size/SHA。原evidence.tar.xz为3,370,196B，SHA256为553c5ee2361ec684cde295103cc91785f1fe6a638e3c5f519177c892b0a229d2。
原件只读并严格解包到新目录，保留185普通成员，展开24,580,840B；原outer manifest184成员、science manifest121成员全部逐字匹配，均排除自身。ARCHIVE_MEMBERS.json与两份原manifest可交叉追溯。
受管worker164.726354739s、provider进程184.617913s属于依赖下载/验证/import/记录/清理区间，不是模型延迟、吞吐或加速测量。
本投影省去private nonce、账号、会话和能力值；完整工具原回包、原快照及185成员保持私有原件。
## 固定来源
源码publication：f16e86955fd1c8f355ce3796a2f23cfd3638a774；SOURCE_FREEZE：76afa139232ab48ac9a30d850d2c73ece5aeed3ed7f672c8e2ff6babfe8a8b34。
payload：171142B / 872b9331840adce11ec0fab5c31caebb0095a4df97add3594a6cbd276590664e；53角色、45capsule成员、8固定资产URL已在执行前逐字核验。
R8有限资格此前12case/14observe/177checks通过，限定为合成模块/空maps与worker AST；本轮增加了一个真实来源拒绝观察，仍没有真实Omni输出或四模态成功。
