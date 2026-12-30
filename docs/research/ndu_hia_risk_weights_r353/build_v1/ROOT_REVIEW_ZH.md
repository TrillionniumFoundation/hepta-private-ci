# R353 HIA risk_weight7：构建阶段 Root 准入

本记录接受唯一 Stage 1 构建请求，不接受尚未产生的本机运行结果，也不替代 Stage 2 的独立构建产物核验。

已全文审阅当前叶算子 396 行 HIA、数学与 ABI 契约、三个原调用方的替换、build_leaf，以及本 owner 的 BOOTSTRAP、build_owner、failure、evidence_io、stage_inputs、runtime_bindings、BIND_REQUEST、CONFIG 和请求模板。64 个构建源文件与 SOURCE_FREEZE 原件绑定；编译器实现、旧运行时和工具链来源在实际执行前后按固定字节与 metadata 核验。

请求仅可在新根目录 /home/qian-qi/ndu-hia-risk-weight7-282018-r353-v1-build 中运行。使用既有、已资格验证的 Python 环境，以 -I -B -S 进入；保留所有已有 selector 的拒绝条件。只接受固定 3 assemble、5 verify、2 emit、1 compile 调用及两条已列明的 ld 命令，native_call_cap=0。H 上限 240 秒、CPU 100%、内存 2 GiB；内部工作、收尾、读写与文件上限均保持冻结配置。

风险权重叶函数执行 7 路 p*(1-beta*(Y-mean)/scale)，直接除法及 35 个指定 binary64 运算顺序保持不变。输入、域、算术与 ABI 拒绝不得写出输出；MXCSR 完整恢复。该构建阶段不会调用新 ELF，不执行 65 次资格菜单，不重跑旧 390 项菜单，不改变 NDU、控制搜索或统计置信事件。

构建成功必须返回固定 12 件真实产物与完整 journal、命令和 API 计数；Root 将另外核验完整字节、终态和新镜像 metadata，然后才可能绑定 Stage 2。构建或工具链漂移必须保存失败原件，不能修改预期值使其通过。本次接受不表示全 HIA 迁移、训练优势或生产采用已完成。
