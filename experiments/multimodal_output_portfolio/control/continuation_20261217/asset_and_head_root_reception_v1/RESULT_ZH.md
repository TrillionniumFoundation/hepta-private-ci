# 模型短读失败与 EPIC16 HEAD 实际终态

本报告依据本目录原始收件与 ROOT 独立数据核验；189 项检查通过，没有执行模型、训练、候选源码或新的科学重复。

## 模型资产的实际失败

正常 job 1a28a3e2d7b-774e-5fc8 最终 failed/exit1，非timeout/cancelled，7696 B stdout、0 B stderr完整durable。
前两次status和第一次read运输失败保留，后续原始status明确terminal_publication_confirmed=true。
HTTP200对model.safetensors声明1488915288 B，但读取在524178767 B终止；原业务严格报ASSET_INCOMPLETE。
整过程wall325.58941872417927s、CPU8.67508s；单权重303.3119854182005s。没有将短读归因于未经证明的服务器、代理或额度原因。
7个小资产30758 B已完整收回，逐字SHA256/Git blob和固定API核对；8条逐项记录与原receipt相同。
35件原件160687 B全部核bytes/SHA/Git；完整原process_read的hex/text/offset/eof与receipt相同。
两次read_multiple的18件原文件均与传输原文字节一致；独立读取并非原子快照。
权重partial只保留，不读取、不宣称全盘身份、不复用；15资产未齐，模型未加载，首12forward未准入。
旧1a28a362b03-774e-5f81的retired_unobserved历史仍unknown，不由新job的失败反推旧历史。
新分段传输仍是待根审的独立阶段，必须完整LFS验证，不能把已有partial当训练输入。

## HEAD 元数据及终态

原job 1a28a215fe3-774e-5ed0 的原stdout14206 B已经完整收回。
16原URL均HEAD200、无redirect、未读取body，长度总1956384776 B；它们只说明元数据。
五次process_status运输失败均保留，没有把这个接口写成调用成功。
后来通过同一正常job目录读取exit.json/witness/started，三件同job/nonce，witness匹配原exit完整SHA。
原exit0、非timeout/cancel、14206/0日志完整durable，协议1；这闭合了HEAD终态。
19新增原件5210 B及旧7原对象全部独立核验，原7a45历史pending记录不修改。
这项终态不证明进程物理quiescence、视频正文身份、解码/PTS或模型验收。

## 当前后续

正文GET已经由正常 H 唯一启动，源码和实际启动记录见 ../epic16_full_get_v1/，本报告没有把启动当完成。
完整模型资产、64次自然encoder、四臂神经生成和真实预算下质量收益仍按各自条件验收。
V5/V6环境原件归档均已生成exit0，完整archive接收/CRC和逐成员验证另行报告。
原始记录中的超53位数值没有经JSON重序列化冒充原件；ROOT_VERIFICATION是新派生核验结果。
