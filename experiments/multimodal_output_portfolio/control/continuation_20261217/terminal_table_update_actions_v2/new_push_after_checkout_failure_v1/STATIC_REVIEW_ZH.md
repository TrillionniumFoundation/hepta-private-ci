# Private V2：新 push 事件单 RUN 差分静审

基于旧 event b8ed08e6391c7ab893523d3fba9639a4af8be088 的 RUN 1c585622367e103bdf8d948a1ebd194a09355ae3。
新候选 RUN fcdf2914f90d26b4e27acfc85ff5007f0d79ffc8，23719B，SHA256 e74c3ef64d24e8292aca3485d0643975c25f1d3cc1a16c5f2ed1bb7d4a112e94。
只追加execution_campaign对象和前一字段逗号；删除该对象后，解析对象与旧RUN逐值相等，原字前缀可精确恢复旧全文。

## 未变的执行身份

原schema/source/tree/base、68个source tuple、两engineering pin、工具版本、测试选择和资源字段全部不变。
helper 4465495754912bb02e97d955691465f0600c58b6 与 workflow effe7f0f4e00f0afb3732b0f427280df1867e559 都不修改。
helper继续只接受GITHUB_RUN_ATTEMPT=1；不是把旧事件的attempt2变成合法，也不是环境覆盖。
完整读取该421行helper与114行workflow：workflow监听本RUN路径的push；helper不拒额外execution_campaign字段。
helper读取RUN原字，保存为原件，按实际Git tree身份核验；工程HEAD须等于新的GITHUB_SHA且不同于产品source。
因此无需新增workflow路径。ROOT实际新push将由GitHub分配新的run ID，其attempt1是新工程事件。

## 失败依据与限制

新说明精确绑定旧50367523849/job155385454837/attempt1、原880B ZIP Git162536d943c1968b8f60964f502ac2bdc892ddce、完整21166B joblog及17件DELIVERY a789153。
旧失败为工程checkout三次内部fetch连接github.com:443失败；产品checkout/build/test/fix/fmt均未运行。
这些原件不会被新RUN替换、重命名或标成成功；原source、68针和预算没有因此获得执行资格。
45/36分钟是别的旧门；本门保持原90分钟job、79分钟gate、4500秒命令窗以及1800/1800/600/120阶段预算。
继续完整两crate测试、原nextest策略、真实CLI构建、后处理未测试字段和全部失败原件保留合同。
实际网络、工具、编译或测试可能继续失败，不预测新门通过。

本候选仅创建Git blobs和纯数据差分，没有创建tree/commit、更新ref、rerun/取消/派发job或运行候选。
ROOT完整复核失败原件并决定单次新push后才有新event身份；当前没有新run ID或执行结果。
