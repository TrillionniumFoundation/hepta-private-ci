# 七列固定策略 source_v3：实际首照文件集合超帽

原 H 已完整失败退出，RESULT 840467字节与MANIFEST 113字节均全文读回并核对。状态为 exit1，complete/durable/terminal，356/0字节双流EOF，无超时、无取消。

当前1977个模块记录包含1858个file记录、1853个不同模块文件；与61个maps文件和18个preflight文件合并后是1887个文件，超出固定FILE_CAP1280。程序在run_rescore.py的before快照阶段抛出bounded_loaded_file_union，未开始任何一列评分。首照不完整，没有末照，不能称数值epoch已经闭合。

4项数组布局资格和5项虚拟模块/读预算资格按原预期通过。七列attempted/completed均为空，forward MAC、metric work、moment exp、reverse、训练更新、随机采样、root log均为0；complete_cost仍null。模型及输入准备不能冒充已经完成数值评分。

保留原请求和失败输出，不重新派发source_v3。后继修复依据本次真实1887文件集合，重新推导两次快照加preflight的有界file/open/reader/call/byte预算，保留原局部读门与逐请求全局预扣；新source、输出目录和幂等键独立。七列硬约束组合结论仍等待成功评分及独立LP复核。
