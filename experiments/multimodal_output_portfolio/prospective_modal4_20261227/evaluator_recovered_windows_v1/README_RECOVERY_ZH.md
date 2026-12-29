# 恢复窗口的 N7 准入与实际核验

本目录将已经实际完成的七个模态窗口及公开 collect 结果接入 N7 消费端。采用冻结窗口来源 `ce2abc2d1b6a965cf6029eb82c3f794351eb5fc0beca927f2de7a55e98dd3dcf`，保留最初样本计划、encoder lock、检查点、旧来源与失败原件。

消费端冻结源码清单 SHA-256 为 `704e68d1be7df603cdfa763c9c7c344f735c49d4caed0ab156297ac7b4bf017d`，共 247 个成员。原 162 个成员中 158 个逐字保持一致；4 个变更是依赖声明、计划、合同及上游准入；3 个 executor 保持原字。新增依赖用于绑定真实恢复回执与完整执行记录。

根代理已经独立读取完整公开 collect ZIP：185136 B，SHA-256 `cc71c3872f4587b6c8882b533086d91a38b28fd6b3e5ad048865109fcc774c85`。40 个成员均完成长度、SHA、CRC 与 EOF 核验，包含 28 份公开观测输入；没有释放私有目标，也没有重新执行编码器或媒体解码。

`root_integration_actual/` 保存一次真实元数据接入的完整返回：`source_admission` 与 `collected_admission` 共两次调用，核对 247 个源码成员、11 组执行记录和 8 份恢复回执，实际 exit 0。该结果闭合的是恢复来源的元数据准入，尚不代表 N7 的 G/R/T/S 科学流程成功。CPU 编码器环境及后续执行采用各自独立冻结来源和实际原件判定。

源码 packet 的完整原字以 `transport/SOURCE_PACKET.original.json.gz` 无损保存；解压后的 JSON 为 2523958 B，SHA-256 `77ba00846ff41ab9f1c1b2b4f7e448379db8188515a4624aab9be79ea6590e1b`。canonical source、独立审阅、patch 和实际接入原件在本目录同时逐文件保存。该压缩存储不改变原 HANDOFF 中 packet 的原名或身份。

