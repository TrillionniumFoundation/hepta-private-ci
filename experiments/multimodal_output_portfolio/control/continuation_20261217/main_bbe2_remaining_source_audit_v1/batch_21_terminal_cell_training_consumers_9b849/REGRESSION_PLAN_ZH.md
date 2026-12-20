# Batch21 普通功能回归与产品接线验收计划

状态：静态设计，未执行；ROOT 唯一负责当前 checkout、项目命令和实际资源。所有原 snapshot/阈值/权限保持。AGENTS 要求 just test、just fmt；依赖变化才需要 just bazel-lock-update / MODULE.bazel.lock。

## A. F21-01 qualification host 启动资源所有权

固定 test_support.rs 原 blob ac7ba596d49ed5fad98f7a33a9066e71a6ffddef。在第一次 spawn 前建立 cleanup owner，具体设计见 F21_MINIMAL_STARTUP_CLEANUP_DESIGN_ZH.md。

窄测试覆盖：App Server readiness 前错误；socket/health 原超时；startup future 被取消；成功后正常 shutdown。计数必须能看到每个已 spawn task 的 owner、cancel/abort 请求和正常错误路径 join，清理前后 root/store 生命期可核；不以“函数返回错误”代替任务已终止。不添加外部 provider、网络攻击或大 payload；不改变 timeout/lease/required store 门。原 runtime_shutdown_outcomes 只是已登记 task 的补充回归。

## B. 明确真实 encoder/forward 测试的身份

Cell fixture 的 Encoder/Model 常量输出继续作为协议测试保留。另一个数值验收必须使用固定具体 encoder 和已核参数；用有意义的不同原始输入，分别记录编码结果与模型 forward，避免把从 journal 重放的 representation 算作 fresh forward。共享 encoder 应验证一次真实 forward 被多个 cell 消费；输入模态/预处理、mask、缺失模态拒绝与计费必须固定。

该设计不授权本代理启动模型或新增科学菜单；也不能改变当前 task head 的 text+image、zero-state、SHADOW_ONLY 合同来制造更大支持声明。

## C. NDU/参数更新/冷恢复链

当前 cell 的 NDU 只有 snapshot digest，masked argmax 的 one-hot 不应被测试名称包装成 optimal portfolio。若增加动态 NDU 策略，应以新的明确合同接入已审数值求值器：完整约束与 STOP/UNKNOWN、资源成本、固定状态、同一参数前后 identity、策略 law 与输出费用。当前 tests 只验证 digest/next-generation/budget 的事实保持原样。

数值候选与 live 安装分开验收：真实计算 delta；编码不可变参数 artifact；独立 evaluator 读取实际候选预测而非手填 7/8/1/8；通过既有发布 owner 后关闭内存对象、读取实际 bytes 再 forward。当前候选权威仍 DENY_ALL，不通过测试直接授予生产选择/执行权限。

## D. Tabular 产品链的窄增强

使用已存在 terminal_cell_owner 与 shared_terminal_cell 路线：原 frozen dataset、拟合参数、payload pins、registry snapshot、cold reload 预测均逐项绑定。加入“观测/样本改变→重新 freeze 后参数改变→旧 pin 不被新 artifact 替代”的普通断言。有限 tabular 改进与全模态表示学习分别报告。

cross-owner 正常资格测试继续区分 A 的 training use 与 B 的 evaluation use，source/record/artifact 撤销后新使用拒绝、历史 ACK 仍可只读取得。发布已 ACK 但来源随后失效应保留 truthful ACK 并不给 usable handle。

## E. 运行合同与旧缺口

F20-01 需要专门的运行中 critical cognitive owner 丢失后 readiness/admission 更新回归；startup required 和 optional automation 两种旧测试不能替代。F19-01/02 沿原最小设计另有 ROOT 修复流程，本批不改共享生产候选。

队列成本保留真实 host admission 与 native queue 两项；cost-record fsync不重复收费。unmeasured pending 保持 unknown、精确 readback 不重发。双 agent turn recovery 要明确 original physical send 可因显式 recovery 再发生，只有 durable queued submission 期望一次；不要把 logical identity 去重写成物理模型恰一次。

## F. 证据准则

静态源码、测试定义、实际测试回执、实际训练与质量评估是四种证据。此计划不产生任何一项执行 PASS。最终验收必须保留正常命令、preimage、退出状态、完整输出、未通过结果和资源边界；本批元数据核验仅校验 source identity/全段阅读/唯一并集。
