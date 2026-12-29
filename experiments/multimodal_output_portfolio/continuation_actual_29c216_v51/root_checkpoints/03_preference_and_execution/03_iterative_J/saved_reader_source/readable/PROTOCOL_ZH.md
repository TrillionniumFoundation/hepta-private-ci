# 迭代 J 的独立保存原件读回，V1R1（固定 CPU23）

## 1. 固定对象与状态

本包是新的 saved-only 程序，尚未执行。它只接收已成功结束的迭代生产者
`ndu-shared-W-iterative-J-29c21622-data-v1`，完整 MF 为
`20e1432b7cacb63d38556d765a499e060029b5055ff590e0df0f79a86cf69775`。
其根是 `/data/HeptaRuntimeTasks/ndu-shared-W-iterative-J-29c21622-data-v1`。
782 payload 加 MF 共783件；完整 ZIP5062445 B，
`bba10e4a163ab7248b3634fe4a4748cf2d302a3559224436a481415061e3d7d5`。
原 home b60f 源保持历史身份，不是本次实际输入的替代身份。
data 修订只改变 KEY/ROOT 与两个路径模板，779件原字继承。

本包不启动生产者、模型、Torch、NumPy、native worker、codec、目标评分或区间核。
作者仅进行了源码阅读、AST/compile及文件元数据核验；没有导入或调用本包函数。
所有实际归档、normal、receipt输入的 bytes/SHA 在模板中为 null。
六项 root review 默认 false；必须由 root 根据真正完成的运行另行填写。

## 2. 固定入口

安装到 `/home/qian-qi/HeptaRuntimeTasks/ndu-iterative-J-saved-reader-29c21622-v1r1/source_package`。
科学读回 key为同根 basename；独立输出 `first_saved_v1`，禁止覆盖。
运行入口 `source/run_saved.py`；纯元数据入口 `controls/BUILD_REQUEST.py`。
安装器 `controls/INSTALL_SOURCE.py` 只写冻结文件、完整读回并 AST/compile，不能执行 reader。
正式 normal 使用 `/usr/bin/python3 -I -B -u`，具体 args由已冻 builder生成。

需要的外部原件：生产者完整 `ORIGINALS.zip`、`ARCHIVE_REPORT.json`、`RECEIPT.json`；
完整 request/start/status/logs 四 normal；data生产者完整源 ZIP；root实际审阅原件。
生产者的大归档不复制进本包，也不假称本地已有。root可保留实际原位置。
完整源ZIP应运输到模板指定 `root_inputs_v1/PRODUCER_SOURCE_ORIGINALS.zip`。
所有normal仍保存原封套与完整流；不把摘录或另一个profile的PASS当准入。

## 3. 独立核查范围

1. 固定 source/binding/key/output/resources；所有原件全SHA、EOF、稳定stat；
   原START.job与真实terminal succeeded/exit0/full/durable；stdout恰为原CPU23 placement一行，加原producer receipt一行，两行序列化逐字核同。
2. 生产者全ZIP成员SHA/CRC/EOF、完整 namespace、源前后每个嵌套manifest/map。
   不要求不同来源的 SOURCE_BEFORE/AFTER 整对象同形；按真实各自字段逐项核。
3. origin及最多4个endpoint scope，全部CAS、每个原typed graph、dense tuple、
   stencil实例、图内alias、每个前置ACK、完整index/close/文件及字节分账。
4. 每endpoint完整分页读回返回：64报告/页、64KiB描述文件、原2MiB图门，
   重建原类型/字段顺序/node流/alias=0契约，与每个已独立检查的前缀graph匹配。
5. 每endpoint两行真实初始化、16付费child、256 ticks、18 readout；
   18完整bundle/72 payload全部封存后才释放三个旧已曝光export；
   每个硬返回和实际payload、目标请求、seal ACK相接。不重新计算硬评分。
6. 每current 18命令/71callback、每trial 10命令/39callback；全部wire原字、
   13 forward词及8 VJP词、handle/conditioning/seed/state/child/费用关系。
   每current八个native VJP来自该current自己八个LINEARIZE；不重用live handle。
7. J的原raw action/context CE、四H的normalized gross CE、原费用位置；
   47保存CE cell/94 raw返回逐图拼接。只检查已保存的减法/转换包装，
   不重新求exp/log/tanh/cubic，不声称独立数值验证这些算子。
8. 新共享W的8次Linear/8次pool完整返回、两新ticket、同点五列root cotangent；
   只J进入一次共享8输出Torch VJP。seed F64→F32和返回F32→F64按保存词检查。
9. 全393216维dyadic20代理、固定1/16、F64加法再F32落点、96个精确词点积block；
   这是保存字整数恒等式核查，不调用候选propose，不重算梯度。
10. current与上一已接受endpoint五词完全再现；第二current还核18完整output binding。
    拒绝即停止；trial完成全部close后才能写owner selection；最多2提案/2接受。

旧F来源08d556、新R来源3e7cd4分开。完整原V4准备仍是历史准备；只接受冻结的
13项wheelhouse变更，23,088条已安装venv行及其它行逐字不变；两轮环境原件相同。
这只是检查本次生产者保存的环境证据，不对当前reader机器做新的环境准备。

## 4. 成功、失败和解释

成功必须所有门合取：原生产者成功、全部归档完整、所有scope闭合、所有语义关系通过、
reader自身完整输出归档及receipt成功。生产者失败前缀不能由本reader标PASS。
任何输入缺失、未知字段、计数不符、词值不同、资源超限均失败，保留已耐久前缀。
无自动重试、无key替换、无继续未闭合scope。deadline/CPU/磁盘终止只保证此前已同步原件；
不承诺在硬截止后补完ZIP或receipt。

最终`accepted_updates`只描述冻结输入、两个开发context和既定implemented-word J规则。
四H按原规则报告，不添加逐模态不降条件；旧三臂判决不改。
固定hard表的条件伴随不被升级为hard codec梯度；保存J词增加不构成严格实数证书，
也不构成风险偏好校准、外部质量、泛化、全局参数最优或外部模型adopt证据。
旧F/旧三臂大归档依赖既有原件和root独立准入，本reader不声称再次扫描它们。

## 5. V1R1 的唯一新增 normal ABI

原1999b24f直接入口reader仍原字保留。本版只接受固定CPU23 wrapper，完整508 B源在
`provenance/placement/PREEXEC.original.py`，SHA c7f9bbf4a84bb1eab6c2dd856b5eb3457a4c639696cb0549a7af4dc15f7e9c67。
外层只能是 `/usr/bin/python3 -I -B -S -c <该完整字符串> 23 <原venv解释器> <原args>`。
旧lazy任务的CPU22仅证明这份wrapper源码的历史来源，不构成本次iterative生产者的normal或成功证据。
本版不接其他CPU、其他wrapper、直接未包裹入口、额外argv或环境变量。

完整inner entry/args/source/binding/output与原data20e143入口完全一致；host/cwd/key、
20100秒/16GiB/CPU100/nice15均等于原normal。wrapper仅设置并核对亲和性后execv；
原生产者自己的min(affinity)由此取得23，科学源、输入、费用、阈值和资源预算不变。

stdout必须是恰好两个非空JSON行并有最后换行：第一行完整schema/cpu/pid/available_count，
CPU恰23，其余两计量为正整数；第二行恰为原producer的sort_keys/allow_nan=False receipt序列化。
不做逐行过滤、不删进度文本、不忽略额外字节。START原ABI未提供pid字段，故不虚称pid与START比较；
实际wrapper字节、完整原normal、成功终态及原receipt均同时绑定。stderr仍完整保存且沿原门，不新增清空要求。

所有旧图、ACK、owner、J/H、源、环境、预算、全档及成功合取核验原字继承。
`metadata/STATIC_SOURCE_CHECK.json`为继承V1历史报告；本版静态记录是`metadata/REVISION_STATIC_CHECK.json`。
作者只核字节/AST，没有运行placement helper、reader或生产者；本次actual仍null。
