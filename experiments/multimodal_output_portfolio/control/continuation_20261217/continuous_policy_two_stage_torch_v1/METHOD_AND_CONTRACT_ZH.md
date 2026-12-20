# 固定 index 3：真实 Torch 保存节点前向合同

本包为最终准备态。ROOT 是唯一科学执行者和 Git ref 写入者。科学源码 validate_index3.py 固定为 48,773 B / 865 行，SHA256 1654ff5427623f34ba57c5ae7fb328db41e27d0fa93cc97ceb254da8fd66d7de。它从原 raw/range-normalized 两候选 caller 通过13块精确正反字面差分派生，改为单一已选 index3，并保留全部原 checkpoint 与输入约束。准备者未执行、import、AST、compile 此源码或任何新模型。

## 1. 固定候选与原件

候选固定为两阶段实数搜索的 records[3]，经独立精确核验通过原32质量门。ROOT 已执行 F32 构造器294517，正常exit0，5件12397 B完整。机器参数片460 B的SHA256为88102b197b1c66dcb20115e082d87700817f101eaa3978a1b7ef6ddee0d75990。来源CANDIDATE、constructor源码、原精确q/p及producer正常结果全被实际caller输入字节绑定；构造器不在本程序中重新执行。

当前ROOT正常file_info分别确认复制型venv interpreter为regular/link_count1/8014048 B/SHA665275d9…，固定旧checkpoint为regular/link_count1/3308492 B/SHA677ddee8…。原响应保存在DESKTOP_PYTHON_OBSERVATION.json、DESKTOP_CHECKPOINT_OBSERVATION.json。早期template错误把实际复制型venv的resolved path写成/usr/bin/python3.12；本最终INPUT只改为真实venv/bin/python路径，没有改解释器字节、安装包、科学源码或数值后端。

## 2. 唯一科学调用

程序在原完整677d checkpoint上先实际执行72个保存输入，全部F32概率原字与原Hamilton counts须一致。任何不一致即停止，不执行候选前向。随后一次copy115个候选policy词，其它827008个参数词在前后均逐字不变，再执行同一72个输入。模型输入由保存h16、剩余步数与全4输出mask构成，保持原公开历史过滤结构。

各组实际F32 softmax词先精确归一为p，然后分别形成三类law：

1. 连续q=(1+11p)/16；
2. 既有fine64接口：N=2^60，对Np作最大余数，余数降序/动作索引升序打破平局得到整数w，q64=(N+11w)/2^64；
3. 原Hamilton16整数票。

两组乘三law共6个完整cohort，各有8输入、73终叶。各自核原32κ，使用同一保存媒体质量与原净Q32终值；原mean、逐层mean-variance、implicit cubic三profile分别报告，不平均改写研究目标。共144 policy/144 Hamilton/144 fine分配、144递归root、1152 local_value，其中384 implicit。没有encoder initial、head、advance、媒体重新评分、autograd、优化、采样或完整新生成树。

质量为精确有理数计算。递归NDU为binary64数值并记录implicit残差，不能冒充严格CE包络。诊断成功不要求候选优于baseline；负结果与质量不通过照常保存。fine64 law仍以每步新、均匀、独立、隐藏的u64为条件，其实际源和费用本次不验证。无自动采用。

## 3. 明确部署顺序

STAGE_PROCESS.json为纯数据阶段完整正常H请求，固定key ndu-two-stage-index3-torch-saved-nodes-stage-v1。其argv的-c源码绑定sys.orig_argv原字，正常stdin为1,044,986 B，小于原1MiB限制。zlib展开1,406,426 B，小于2MiB限制。21个payload保留全部原字，UTF-8用于文本、base64用于二进制；再从已确认固定远端路径复制3308492 B完整原checkpoint，并核全字前后不变。仅创建专属新目录，任何既存目录拒绝，不回收或覆盖历史任务。含STAGING_SOURCE与展开原输入、21payload、checkpoint、environment共25件，最后另写STAGING.json。stage中0子进程、0模型调用、0科学导入。

仅在ROOT确认stage正常exit0及完整结果后，使用SCIENCE_PROCESS.json固定key ndu-two-stage-index3-torch-saved-nodes-science-v1。它启动已冻结launcher；后者只允许新unit hepta-two-stage-index3-torch-saved-nodes-v1.service，Description绑定科学source/input。系统服务与正常H管理进程各自独立cgroup。launcher对已观察的同一unit确认停止及cgroup无人，系统管理客户端退出不能代替科学作业已停止。

launcher由旧正常p50版本17块精确正反差分产生，科学等待窗口缩短，输出收集改为7件，增加CPUAffinity=0；保留unit身份、预算、完整prefix与单次启动约束。移除旧HOME覆盖，只设置任务TMPDIR/PATH和Python无bytecode/user-site标记，实际用户HOME及CODEX_HOME保持。

STAGE_INPUT.json是STAGE_PROCESS.json中stdin字符串的原UTF-8字节；STAGE_INPUT.expanded.json由其zlib载荷唯一解码得到。二者已本地完整roundtrip核验，身份存于TRANSPORT_ORIGINS.json，避免在Git重复保存三份同一数据。最终完整STAGE_PROCESS和SCIENCE_PROCESS可直接作为正常H工具结构化参数使用。

## 4. 资源与完成标准

科学服务：1GiB MemoryMax、swap0、CPUQuota100%、CPUAffinity0、Nice15、RuntimeMax90s、TimeoutStop5s、KillMode control-group。科学源码要求实际cgroup值及单核，保留继承AS并要求[-1,-1]，不提升它；RLIMIT_CPU30/31s，FSIZE4MiB，NOFILE128，CORE0。工作CPU26s/wall75s，出版CPU29s/wall80s，self alarm85s。实际进程年龄从/proc/self/stat与CLOCK_BOOTTIME计算，包括Python启动，不仅计算模型调用。

launcher正常H上限128MiB/CPU100%/Nice15/120s；自身AS128MiB/CPU20,21s/alarm115s。stage同128MiB，CPU20/21s，工作18CPU/90wall、alarm100s、外层110s。管理进程与科学进程内存不声称合计只有1GiB。

正常成功需要7个科学原件、manifest全字匹配、输出namespace、原输入postimage，以及外部正常exit0和同unit停止证据。若预算、输入或baseline门失败，仅保留实际prefix和失败；没有重试、改候选、放宽κ、切换后端或改环境来取得通过。

## 5. 准备记录

早期纯metadata打包一度误填本地文件名FINAL_RESULT.json，实际文件为RESULT.json；修后全字pin匹配。最初所有payload均base64导致stdin上限assert失败，未向远端发起；将文本保留UTF-8后原21payload完整不变并满足原限制。准备包保留这两次失败及修订差分。没有科学执行与远端调用被隐藏。
