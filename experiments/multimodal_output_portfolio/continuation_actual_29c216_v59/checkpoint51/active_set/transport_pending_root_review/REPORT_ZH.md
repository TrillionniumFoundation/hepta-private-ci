# 303d 传输后继交接

新源已冻结，结论仅为作者静态自审完成，等待根完整审阅与唯一实际派发。源没有执行。完整路径和成功/失败责任在 source_package/README_ZH.md 与 PATHS.json。

原 producer 1a2c84b7033-49c7-264e2 的成功、原 collector 1a2c84d8479-49c7-26554 的失败分别保留。本次不能被称为 producer 重跑或原 collector 恢复成功。新 stage / collector / preparation 都有独立 key 和输出，旧 reader normal/source/key/resource 完全沿用，仍未派发。

八份 active 加外部 installer 全文在 ACTIVE_SOURCE_VIEW.txt；303D_TO_TRANSPORT_ACTIVE.patch、INSTALLER_FROM_303D.patch、PARENT_DELTA_COMPLETE.json 保全确切差分；旧303d完整source ZIP、两个数学source ZIP与失败原档在 delivery。

STATIC_BYTE_REVIEW.json 是字节/AST/ZIP/normal 元数据检查；author/KNOWN_PRODUCER_METADATA_JOIN.json 另以Python直接解析原5份H原件，39项字段/完整stream/u64/source身份检查，不调用本包或旧包的函数、不重做数学。REGISTRY_BOUND.json 明确reader最大失败前缀恰好256成员，成功255；14payload+MF不可随意追加source成员而沿用这个计数。

INSTALL_SOURCE.py+INSTALL_PACKET.json+NORMAL_INSTALL.json为具备固定pins的安装载体；NORMAL_STAGE_PRODUCER_LIFECYCLE.json和NORMAL_COLLECT_PRODUCER.json已使用已存在原件的精确pin。后续review/lifecycle模板中的null必须等root真实原件产生后填写，不能直接dispatch。模板四flags保持false，新的actual全部null。UPLOAD_ORIGINALS_PLAN.json逐项给出原5H文件的本地路径与新uploads目标，不能把H binary_write直接指向canonical或旧reader inputs。

安装与后续metadata门不是科学验证。根实际完成新的producer collection并全文审阅后，才填写root review、stage review、prepare原reader输入并派发原saved。reader若失败，完整prefix原样收集；不可用本carrier的0退出代替保存数学验证。
