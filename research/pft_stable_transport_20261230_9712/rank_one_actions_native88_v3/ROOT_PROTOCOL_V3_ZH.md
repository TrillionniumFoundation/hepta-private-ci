# Native88 V3：固定供应物的 PEP508 声明比较

## 已保存的失败与具体改动

V2 run53124661446/job164507499824已经终态failure，全部原件已发布于提交3ee177c8ee7942926c012f9fa931678688622e6f。其系统链接读取、52个对象下载和全对象hash、3份原类源码均通过；B在annotated-types依赖声明比较退出1。0安装、0模型，终态非UNKNOWN。旧结果不重跑或改写。

旧 norm_requirement 只合并空白后比较字符串多重集合，不能识别PEP508允许的引号/格式等价。原B未保存失败字符串，因此实际是否仅为引号差异仍待新原件观察，不能先宣布原因完全确定。

V3采用已有52对象锁中的 packaging25.0 wheel：66469 B，SHA256 29572ef2b1f17581046b3a2227d5c611fb25ec70ca1ba8554b24b0e69331a484。全部52对象hash通过后，额外核其完整身份和有界ZIP结构，再由该wheel的zipimport加载 Requirement/InvalidRequirement。不会使用runner预装packaging、自动安装或联网寻找依赖。

依赖以 Counter(Requirement(...)) 比较，保留多重性；每条实际声明、锁中原声明及解析显示形式都写入新worker回执。没有调用marker.evaluate，不删除当前平台不激活的条目，不放宽版本/marker/extras，也不把无法解析当作忽略。完整wheel SHA、metadata Name/Version/Requires-Python、tag、原3类源码、全部安装后软件门继续有效。

此B阶段新增实际执行的是已锁定packaging解析器，large_file_content_executed将如实为true，单独记录版本、所有已加载packaging模块的zip来源、前后wheel身份。它不是旧“所有包代码都未执行”的B语义。A仍只下载/字节核验；B没有torch/transformers/model调用。外层完整wait4覆盖解析器成本，不以内部片段代全进程。

## 安装前的12个固定控制

四个正例为相同marker常量的单双引号、引号外空白、版本括号/顺序、名字大小写与extras顺序。六个不等例为版本、marker比较符、marker常量内空白、布尔连接符、缺失依赖、重复依赖次数改变。另两个非法输入为错误版本运算符和未知marker名，必须由InvalidRequirement拒绝。

这些控制只在新B中执行一次，在任何安装或科学入口之前；原始输入、预定结果、实际结果完整保留。Owner B_GATE要求12个控制通过、packaging25.0来源成立、全部供应物前后相同。任何控制、声明或环境门失败即结束该请求并保留原件。没有为了通过比较而重新写锁。

官方依据：[Requirement API](https://packaging.pypa.io/en/stable/requirements.html)；[dependency specifier语法](https://packaging.python.org/en/latest/specifications/dependency-specifiers/)。所用执行版本仍固定25.0，与当前文档版本单独记录。

## 不变的科学与生命周期配置

24份owning source中只有owner的V3版本/附加B门以及env_supply_worker改变，22份逐字不变；其中全部16份science仍与原R1树d5278511c91e0349eec79582ad37341433c20c0d相同。软件/资产锁、12patch候选、12中心、所有半径、full-V原科学门、88 forward和1136 positions均保持原样，没有重新求解候选。

新独立namespace为pft971240-rankone-actions-native88-v3。原environment basename v1在全新V3+run_id根中，不复用旧请求目录。独立ADMISSION需绑定此次fresh parent和完整新freeze，run_attempt仅1。原V1/V2工作流与ADMISSION保持原样。

仍最多7个直接受管进程，A600秒/B60秒/安装180秒独立于科学600秒；科学原outer550秒、child480秒/CPU450:460/AS8GiB/一核。B仍CPU30/45秒、AS512MiB，不增加无界重试。52对象335617260B、52 GET、至多4跳转/56 open、384MiB body cap不变。旧Colab/Kaggle和HeptaRuntime请求仍按原失败/UNKNOWN处理，V3是已有授权的Actions备用通道。

原subreaper/pidfd/wait4/UNKNOWN不重派逻辑不变。26MiB科学ZIP、32MiB公开artifact、4MiB日志总量、512KiBowner receipt、独立200MiB失败下载prefix及6GiB空闲/4GiB逻辑目录门不变。完整负结果与实际upload/download终态仍须回收。setup-python自身缓存/内部重试及未测成本仍单列，不能归为科学成本0。

本文件与源码冻结属于运行前定义；实际是否安装成功、模型是否完成、各科学门是否通过只能由后续真实run原件判断。Root此前6个文件控制的成功用于OS读取，不冒充这里12个parser控制或模型验收。
