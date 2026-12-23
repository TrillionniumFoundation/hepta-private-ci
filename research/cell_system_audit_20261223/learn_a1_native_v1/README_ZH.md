# LEARN A1：HIA 数值核与原 Reader 的冻结资格输入

本目录发布已冻结、已静态审阅的源代码；这一提交不登记编译或数值测试成功。后续原始执行结果以独立记录补充。它对应 [LEARN R1 研究设计](../learn_r1_design_v1/)，尚未读取公开任务数据、训练模型、采用参数代际或证明 RSI。

## 实现与待执行判据

eligibility.hepta 固定 n=16、d=12，读取完整49参数 head 和实际因果输入，计算 q/k、136个因果权重及25个塑性方向；Q/K固定，v/l/b可塑。update.hepta 读取16条绑定的 score、label 与 eligibility，执行带固定正则的有界整数更新。最近偶数舍入直接作用于(2θ−g)/2，再投影至合法盒；不能替换为θ−RNE(g/2)。

两核使用明确的新 readbuf/mutbuf/mutbuf→u32 ABI。完整域检查先于第一次输出写入；失败保持输入、输出、工作区原字节。算术域、溢出界、偏移和舍入见 source/ARITHMETIC_BOUNDS_ZH.md、ABI_V1.json、PROTOCOL.json。两份生成HIA原文和其手写生成器均保存。

预先固定的单次资格为106次原生调用、52次原Reader forward、6个宿主拒绝。其中38接受、68零写入拒绝；真实candidate的25参数返回完整head再forward。独立整数和Fraction参考检查完整frame；固定人工改善及相反标签退化例均保留，不声称任务收益。两次原构建完整成功后才可进行资格；首次真实失败停止该版本，不自动重试。

Reader固定原79744739890e7f8c48455d95602b6e18e09a2fe1数值路径。这不是在途R1的CURRENT/owner接入，也不资格470、默认Agentd或外部工具执行。意图、返回和unknown、redzone、buffer前后值分别保留。

## 原件和静审

冻结manifest为6a9eb20354cf2094f3e80d7e2a6d3fb7fc40eecee01cac1213a911af8f692101，共23源。原归档106952字节、46成员，SHA256为24fe6070d1f344be1f8b5d743557d3a11aa95ef938ff974808f896d63da04444。包内草稿及原静审/冻结记录保留；最终执行源由manifest单独确定。

Root已取回全部归档字节，独立核对46成员/23源身份；检查脚本、输入、ROOT_ARCHIVE_REVIEW_V1.json均附。该复核没有新增编译、native、Reader或oracle执行。Root静审覆盖21手写文件及2生成源身份、算术界、整数投影、零写入拒绝、执行计数与真实候选回读。它不是任意输入机器码的形式化证明。

18:58 UTC实际HeptaRuntime只读观测为3个Colab CPU ready且各0 active runtime，3个Kaggle返回HTTP_ERROR。优先将B3构建分配到适配的Colab合同；Reader的1200秒/4GiB/单Cargo合同不适配现有CPU600的600秒及单文件4MiB限制，使用ROG独立目录。可用性不等于分配或完成。

## 继续验证的范围

A1当前重复计算部分点积和权重，没有时间优势结论。即使本片资格通过，也只证明有界数值核与真实Reader连接。公开任务学习、两代独立selection/next-use、全成本优势以及改进器I→I′的独立未来任务收益，仍须按冻结设计分别研究和验证。
