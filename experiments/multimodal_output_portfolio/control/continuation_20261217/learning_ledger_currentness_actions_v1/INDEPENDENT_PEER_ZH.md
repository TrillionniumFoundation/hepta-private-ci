# Learning-ledger currentness 工程门：独立静态审阅

结论：PASS_STATIC_WITH_ACTUAL_EXECUTION_REQUIRED；0 AST/import、编译、测试、fix/fmt、H、ref。
完整读 helper 2bd934613bca5041042fc0657305b508b458606c（356行25395 B，SHA256 080ffa51ea9800176e357449db48dc8f45c4b488dacc9cc6a6ac87c53e9ed034）。
完整读 workflow 08e969db352186826c9b285ee23fe56c7ab6e791（114行4786 B，SHA256 ba86542e9add929dee68b00f31e060ae2878f295daa5110b71df1832537c5322）。
完整读 RUN 8cbc4044a5265835864748559c3a1cbdf9ff191e（419行17037 B）、协议0b8dafed7c69aa531a670251bd9051c25a87ae1c（73行6431 B）。
实际取基准e75848173a82f1e192028e927f0c948e00ac5d1c / fe6b89843da5accab201db73a9360adbb91c31d9。
按delta71d80c7aaaa28b291f2c3ba260adb124fe617748的14/8组替换，独立双向重放逐字相等；资源/生命周期16函数没有本轮逻辑变化。

## 源与接线

source/tree/base为4989800740e6e2935a5f4c2c3973fa960e23717c / fb4dc3e4633a357f8d963f990d8edb15192cc1ab / f60f82132080aec361d4d1c40734c493c015d8c0。
64个唯一相对路径、Git/SHA/整数长度形状和1220547 B总数已独算，45个本crate src结构计数一致。
四个Rust针对应既有currentness静审c9c1faf7346ab2ac7a9b6458ca18851296a90512；本轮不将静审当执行结果。
另全文复读Cargo ffa6b061fda885aabe867895814c98ff1b3f4092、201行新增fixture50278ad12ddfa5b403e54b344ea6e36acbdb8cc4。
实际核justfile a215a76的test/fix/fmt接线；本轮未重取全部64payload或全文语义审计45源。
helper核正常push/attempt1、工程HEAD与GITHUB_SHA、固定source/tree/直接父、完整workspace和真实tree pins。
原whole-crate just test --locked -p codex-hepta-learning-ledger不加过滤；测试和源不变门后才fix/fmt。
两新增签名ledger测试须在完整原JUnit各唯一leaf且无failure/error/skipped；实际总数从JUnit取得。
不把静态137声明或原ignored growth当已运行；默认features空，两个qualification feature未声称覆盖。
JUnit完整复制/hash后解析，失败仍尝试留原件或partial；原local profile/retry政策不变。
查阅的Cargo/fixture/命令不要求独立codex CLI，本门没有加入该构建；不扩张成全库工具缺失判断。

## 资源及失败原件

原45min job /36min gate /2040s共享窗口；test/fix/fmt=1200/600/120s，short30、cleanup2、final capture90。
每子命令另受共享剩余减5s；Python哈希/出版并非全部被2040s抢占式限制，36/45min仍属平台门。
私有/tmp/ht-*检查短路径、UID、模式、非symlink；不复用未知共享临时目录。
每子进程独立进程组，TERM/KILL后未确认absent即拒绝下一命令。
单build/test线程不冒称物理CPU/RSS硬限；8GiB free-space仅观察。
self与已reaped child CPU可相加，RSS峰值不相加；外部安装/未回收后代成本未冒领。
测试前后保固定source；后处理仅四个Rust且保DENY_ALL/grants_any/cfg，额外修改失败并保patch。
fix非零但scope合法时仍可留下fmt观察，最终gate同时要求两者exit0；没有以其中一个成功替代另一项。
postprocessed_content_tested恒false；不把后处理字节当已测原source。
原stdout/stderr/返回码、JUnit、前后/最终快照与patch列入产物；缓存目录不当证据。
平台硬取消/磁盘IO仍可缺末JSON或upload，always不是完成保证。

真实编译、运行时依赖、耗时、JUnit和后处理内容均待ROOT唯一正常工程执行；本静审不预测通过。
