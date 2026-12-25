# 已存 B49 候选的实际 HIA MCP 编辑与原 owner 恢复

本门复用现有 F32 safetensors owner、已资格的 MCP 二进制及 HIA patch 内核。它验证新候选的实际参数交付和精确恢复，不运行模型、优化器、KKT 或交易，也不代表新候选通过完整质量门。

## 1. 绑定对象

原 BP4 为 17,592 字节，SHA `1bdaf05d66424bf5659a4f3fe9bad4a185aec1ae4bb38b5bee97bca8fe05b134`；唯一候选 SHA `b980a64de159f9f6c1b7aaf4881d088c62a5e64599d76549b46f4b0950635feb`。只编辑 network.w2 的144至191号元素和 network.b2 的3号元素，共49个F32原字；所有非Belief字节不变。不存在新增候选、重新舍入或修改原保护目标。

Root 已用独立纯整数 IEEE 解码和有理数运算，核对完整196维原R4、49维实际修改范数、50个已存H上的精确logit和原理想区间。该独立核对执行一次，CPU0.052552696秒、wall0.105069553秒；0实际head/LP/MCP/native。原候选的50行实际head另在Colab执行，其质量结论由独立原回执承担。

MCP owner 的步长预算以 BP4 为中心，固定3/2；原科学半径以R为中心，固定4。两者不同：前者是交付这个已选候选的运输约束，不是重新定义科学搜索问题。全196原R4证明随输入一并保留；不把owner步长门冒充科学原R4。

## 2. 既有实现身份

既有已资格 MCP 二进制为94,763,328字节，SHA `b2eacdf7e84af91e89ce0e393fa292f79a811539d64bfa760263a50f884e4351`。实际执行前在desktop本次独立目录按全文件SHA复制，模式0500，执行后再次全文件核对。原F32 patch内核为22,248字节，SHA `3328b2689f05799479ad4f46ca501cf2d65038ce2d0747432cda6d7f2264420b`；原profile504字节，SHA `c2ac4c38ae57e9e092d308cedd4d3f39d7a71ea783b12d0bbc9155defdabea56`。原安装路径和本次完整原件必须逐字相同。

原qualified源manifest与build结果一起绑定。Root已核对当前读取的weight_artifact_cohort.rs全SHA与原qualified源manifest相同；实际二进制身份只指该已资格build，不宣称它含仓库随后所有变更。stdio client原4459字节、SHA `5c0dd909b9cd0f214387725294150d93496e79d790f6f72dfe9a889dcdfd5351`保持不变；driver在import前先核对其原字节。

## 3. 唯一工作流

使用新建的私有研究目录及独立runtime config：workspace只包含该研究目录，未用的fixture host禁止执行和写入，state目录为空，原HIA安装通过配置指定。公开工具请求不能选择kernel/profile或替代backend。原生产服务配置不变。

最多4个JSON-RPC request：initialize、tools/list、weight_cohort_patch、weight_cohort_restore；另有1个初始化notification。最多1次MCP进程启动、2个模型artifact发布、2个49-record HIA patch回执。没有noop anchor、旧KKT或旧身份测试重跑。

首次patch使用固定原字编辑和完整五项provenance身份。检查返回的实际HIA身份、batch_records=49、ffi_return_word=0，以及owner精确整数全局范数与Root独立结果相等。随后读回全部17,592字节，必须与既有候选相同。

独立静审发现原owner会按tensor_name排序members、按index排序edits。driver在发送前按同规则规范化request，原ELEMENT_EDITS.private.json保持原字不变；正向及逆向manifest分别与规范化的完整expected request比较。这修复了一个会在成功patch后、restore前错误拒绝的准备代码缺陷，实际MCP尚未执行。

恢复是执行前冻结的功能验证清理步骤：使用本次真实artifact_id和预先固定restore request_id，调用同一个owner的逆编辑；必须恢复全部BP4原字，且原BP4输入和候选artifact都保持不变。该步骤不虚构“实际50科学失败”，不修改live incumbent，也不声称测试了进程崩溃恢复。完整2288、NDU和部署门仍未由本门授予。

## 4. 资源和失败语义

通过已配置desktop的正常process_start启动，稳定idempotency key；外层timeout120秒、cgroup MemoryMax1GiB、CPUQuota100%、nice15。driver实际读取cgroup memory.max和cpu.max核对后，设置每进程CPU soft45/hard46秒、AS1GiB及单CPU affinity，MCP继承这些限制。45秒是每进程CPU上限；一核带宽限制不是总CPU45秒预算。逐请求30秒、driver整体RPC截止85秒，正常EOF最多等待10秒。

完整原包不超过1MiB stdin，通过create-only bootstrap写入新目录、逐成员SHA核对并fsync，然后同PID exec已绑定driver。额外源码和输入读写不构成模型计算。所有源码、候选、输入、输出、请求、响应和owner journals进入实际归档；较大的私有执行二进制保留desktop并用完整SHA绑定。stdout记录为完整UTF-8行文本，不冒充OS原始byte capture。

原请求失败或状态不明时，保留请求和实际目录，不另发新key、不额外patch、不盲目恢复未知artifact。只有正常MCP退出后，归档才标为静止的完整记录；否则明确为可能继续变化的快照。函数验证RESULT和包含归档状态的最终COMPLETION_RECEIPT分开，归档失败不会回写原结果。

本次计算选择desktop，因为这两个实际内核和既有MCP二进制安装在那里。LP与模型head的科学计算优先走正常Colab；此门不额外分配云端训练资源。
