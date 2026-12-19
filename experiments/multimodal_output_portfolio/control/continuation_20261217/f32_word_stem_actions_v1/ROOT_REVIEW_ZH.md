# ROOT：固定 Neuron/NDU 联合工程运行审阅

固定 source 为 925d28ba8460d035da489a6ea8a583b942d1a0a7，tree 20071745c4491097e07aee5d128bb2b8b0e45c20；格式化基线为唯一直接父 7b34b68349dbfc167581f166f1772cc92c842468。新的工程提交只是触发和保存审阅，不替换受测 source。

ROOT 完整阅读 helper 362 行、workflow 114 行、协议 72 行和独立审阅 45 行；重放21＋9项精确差分，正反向均与旧原件逐字相同；15个监督、保存、清理和JUnit函数逐字保留。共 295 项纯文本/JSON/身份检查全部通过，包括197项唯一安全路径、5,124,545字节、来源表一致、九个必要叶、正常Git直接父比较及三个Rust新鲜读取。没有本地 AST/import/编译/测试执行。

一次真实命令是 just test --locked -p codex-hepta-neuron -p codex-hepta-ndu；原两项NDU关键测试加新七项Neuron量化测试，不加测试过滤器、不改原ignore/retry/profile。当前既有153结果属于旧NDU source，不作为本次通过证据；本次测试总数保持未知直到原XML/日志接收。

fix只限三个新改Neuron Rust文件；fmt使用实际父commit。保留完整前后像、binary diff、返回码、stdout/stderr、真实进程组清理状态。NDU回归输入不允许被后处理修改，DENY_ALL/grants_any/cfg保护行必须保持。postprocessed_content_tested仍false。

执行预算沿旧门：45分钟job、36分钟step、2040秒共享command窗口；test1200/fix600/fmt120/short30/cleanup2/final90。为197个来源，快照路径容量由160明确改为224；8MiB单文件和64MiB单阶段不变。单线程配置不称OS单核配额，开始空闲盘观察不称预留内存/磁盘。源码单副本5,124,545字节；源码与五阶段完整副本合计30,747,270字节，不把旧16MiB ZIP接收器误当本门全量接收能力。

独立peer 72d611d120f1780a3935d0326cdb94456bba93fc 已阅读全文及新来源身份。ROOT按既有用户自动推送授权触发一次正常push，attempt只接纳1、cancel-in-progress=false。原有队列/失败/成功保留。本审阅不是实际编译、测试、四模态producer认证、生产启用、encoder充分性或自然数据收益结论。
