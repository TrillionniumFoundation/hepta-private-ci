# BASE V2 完整原件恢复与内容审阅

## 身份与读取范围

本附录关闭原覆盖账中 BASE V2 的外部完整原件缺口，不重写先前“尚未取得”的记录。
原 ZIP 为 101,577 B / cc27b065b9e995e0c94c25ee39228fbd0bdfa57db5c63364357174c3cd34671f。
Root 保存的两页原 binary_read 响应使用同一版本
66306:37547512:101577:1798544229829768630:1798544229829768630。
本代理只从本地 BASE_V2_RECOVERY_PAGES.json 还原原字，没有调用 H 或重新收集科学输出。
两页块校验、整包 SHA、ZIP CRC、唯一成员名、无绝对/父路径/符号链接/加密项均核实。

20 个成员全部恢复，成员名称、bytes/SHA 与 a809 发布的 ARTIFACT_REVIEW.json
（Git 790451cbe05c04fb89285403ae559f3c3d5bbe）逐项相同。
13 个源/规范/冻结成员均与本批已全文审阅的 Git 正文逐字接合；新增的 bootstrap、
资源原件、stdout、空 stderr、RUN_RECEIPT 全读。checkpoint 私有字节没有复制入本包。

完整 QUALIFICATION.json：
414,184 B / 0a7d0a32cd9f8016e067f978147f95a52dd6cde98e3d57aefd05542eb7357b06。
完整 PARTIAL.json：
412,556 B / 6cdfd40b1159882be0ec5ba6d7b868c10848a3db68ae93a413624d74c72359d9。
RUN_RECEIPT 与先前 a809 Git 4cba0066c0579ab07f603692d527d60a5eb08926 全字相同。

## 不以摘要代替完整案例

全部46组记录按27种字段schema和405个原hash的可逆行表读取；反解严格等于完整JSON，
未舍弃浮点值、错误、账单、trace或hash。原始JSON继续完整保留。
读取9 short、12 generation、9 switch、12 fault、3 baseline_failure和1 admission组。
最后一组包含7个独立拒绝输入，故是52个具体案例而非46个。
独立 saved-record checker 只做保存字段和整数账接合，共1103检查全部通过；
它不是重跑原资格、模型、参考、native或训练。

450条事件账为402 base、36 memory、9 explicit_base_fallback、3 baseline_failed。
逐事件核 budget_before−charged=remaining、remaining≥base_reserve≥0，
同case前后余额和已消费输入连续，最后账与trace精确一致。
这证明保存账的内部一致性；不把实现定义的单位直接等同真实货币或CPU指令。

short全部108步透传的logit/cache差为0且保留原返回对象；独立one-shot与stream比较
有预声明容差内的非零F32差，最大logit差2.86102294921875e−6。
generation的12组各16步，直接/包装输出token、逐步logits/cache hash与RNG末状态
完全一致；未构造或运行可选memory。
switch九组每组12步，memory只见所选位置，BASE阶段不消费可选token，
缓存存储分离与RNG保留字段均通过；额外模型10624参数，组合35712参数。
活动logit确实改变，范围约0.0881–0.11993；这不是自然质量改善结果。

fault预算例在调用optional前拒绝，后续BASE完整；构造失败仍保留7单位首费，
NaN与forward异常保留9单位首费，显式回退原BASE且拒绝optional重试。
三条基线故障在第二次真实baseline forward完成后抛错，记录2次attempt/forward、
仅1次成功公布，消费前缀与9单位余额保留，cache失效，两个后继请求都拒绝，
fallback_returned=false。不能把这些预期失败记录删除成“全程没有错误”。

## 完成状态与历史边界

QUALIFICATION completed/all_passed=true；PARTIAL两个字段仍false。
两文件的46个case数组完全相同；PARTIAL仅含前两个已完成baseline后验，
最终文件另补第三个后验及最终统计。它是最后保存的未封口前缀，不是另一个
被“修成通过”的科学运行。全部原failed/partial语义不改。

三份baseline权重前后SHA一致，实际均冻结；0 optimizer、0 training、
learned_controller=false、ndu_solver_used=false、natural_quality_evaluated=false。
配置identity中的all_parameters_trainable描述原模型构造，实际资格另外明确冻结，
二者不可混写成进行了训练。原资格科学7.753128829秒，外层12.100187362秒，
1 CPU affinity、2 GiB AS、四线程变量均1，子进程峰值325476KiB。
这些为原receipt记录，本次未测硬件或新环境。

本资格闭合有界BASE旁路/可选memory按需调用、缓存身份及失败账处置，
不证明新控制器学会分配、不证明自然文本质量或全模态NDU收益。
它也不把当前 frozen-jet evaluator/optimizer 的 SOURCE_ONLY 合同改为可执行。

## 审计自身留痕

首个本地大JSON转存封装在保存exec响应前抛“local read failure”，没有保留其原返回体；
原磁盘文件未变。后继改为固定32768字符本地页，57个新页加已存首页完整组回25件、
1,257,569原字并逐件SHA核同。该本地传输记录不计为科学失败。
初次源接合用了旧ledger不统一的pin字段，出现空匹配；最终改为原content逐字相等，
13件全部定位到已全文阅读记录。原空匹配观察及说明保留，不当作来源不同。
