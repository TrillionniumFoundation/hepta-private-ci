# 原379燃料优化：最终源闭包与生成控制独立审查

## 结论

PASS，范围仅为冻结源代码、静态成本合成及 generation-only 控制的源码资格。绑定 CI tree 3c05ca9a10eb0f252026120db54a5385f20a7412，SOURCE_FREEZE.json 为 10849 B，SHA256 464933ddea54a3b156aa9de7a1e8d36ab4bbfb47ac09e789d9501d3391fff77b。45 个交付原件共 1226414 B 已从 Git 完整取回并逐项计算长度/SHA；43 个 freeze 绑定全部匹配。

本审查没有调用 optimizer、shape checker、原 author、packet/reference、Core verifier、compiler、SDK、VM、native、模型或 H 进程。没有生成新 Core；没有实际运行准入。Root 仍须单独给一次 generation admission，并检查外部终态、实际 Core 全字节及后续独立 derived-Core review。后续21例 SDK owner 尚不由此审查获准。

## 1. 数学与旧身份继承

先前完整算术独审 tree cf0f1e5c2a747ebebc2002be3cb66c4c2328ded7、主文 blob 748655d83c14eb490e137c6da600ad2d3211e732（9612 B / 9f635a8f7fca4eb81ea2c42250162729778bf745bc88ca92b4698dee4431f5a8）保留原字。本次再次核对 optimizer 11497e0a3f2925fba360a474879b73147b567132、原 Core f639256ac57c064268362f8798e5070fe464d56a、旧 proof 与旧 checker 都和此前审查字节相同。

因此本次沿用先前已审的精确整数命题：K=1223、完整 TINY、原父预算、中心对称逐列合并、96项冗余 radix-2^32 bins、carry<=95、38个u64 limb、缓存及scratch不重叠。parent old字段不被错误要求等于current。支持路径的完整输出整数及成功scratch清零保持；status1保持输出；status2整体discard，不声称旧/新dirty scratch逐字相同。三个helper溢出入口及依赖保持原对象。

新 proof 仅补成本cap机械合成与相应解释；它不增加输入域、减少354保护或替换原379约束。原21例计划、ABI、packet和reference均按原blob/全SHA冻结，但本包还没有执行fixture构造或独立oracle。

## 2. 新cap合成检查

已完整静读 check_guard379_fuel_shape.js（12838 B / 1698b36d89260a8b7bde4ed745720df0cbdcfd0159d9616487e98e70ca85092d）。检查器先核24个精确函数名/顺序、17个原对象逐JSON相同、七个新增或替换体的签名/块集合、每块op上限、全部call顺序、CFG边及zero_words常量。

五个循环分别固定为38、48、48、48、354。每个循环核初值0、唯一回边的checked +1、索引透传和j<n；去掉规定回边后必须无环，所有块可达。故额外隐藏循环/调用不能只靠手写总数通过。

块权重是op cap+terminator tick+被调函数完整上界；每函数再加invoke tick。callee先于caller合成。循环真支最长路径到header或提前ret，按n次计费；false支另计，header计n+1次。提前失败被保守重复计费，不造成低估。旧固定helper界来自原对象及此前VM计步审查，不从宿主wall时间反推。

新增组合固定值为 add3<=69、add5<=93、normalize<=1245、prepare<=4523、protected_row<=21690、parent_budget<=26406、whole entry<=8396239。检查器随后核这些值不超过原分项 padded 界9218350，且9218350<9250000<10000000。此处的8396239是按声明cap合成的静态界；不是一次实际VM ledger，也不保证42个VM case及所有保管在既定wall预算完成。

新 proof §7.1与检查器一致。SOURCE_METADATA_ONLY的保存执行记录只涉及原字/AST/diff与cap字面量算术；本独审未重跑它或checker主体。

## 3. Python launcher 与资源

完整静读 launch_generation_once.py（7225 B / 92ee6a39a8c0660bac627740f8dd4583ce1b797e7068f521ea41c1307ae4c9b6）。它固定 copied Python nominal path/完整字节SHA、Node字节SHA及generator字节SHA；以64KiB块完整读取Node，核FD/name前后身份和EOF。没有将124827920 B Node一次读入大buffer。

launcher只接受新root的新GENERATION_ADMISSION及generation=true/science=false/no-retry；写create-only intent并fsync，然后same-PID exec Node。CPU15/16与FSIZE2MiB跨exec保留；没有额外科学child。模板中嵌入launcher文本与独立源逐字相同。

20秒由Root外部provider承担，覆盖Python前缀、exec、Node及fsync；Node自己的10秒check与最多8秒vm.Script timeout不能替代该外部界。cgroup1CPU/256MiB、nice>=15在Node入口读取实际值后硬核；Node heap128MiB不等于整个进程内存。包明确不声称RLIMIT_AS256MiB。

Python与Node时钟各有起点，不可把两个prefix相加或把结果写入前elapsed当作完整外层wall。可执行字节绑定也不冒整个OS/共享loader闭包。

## 4. Node生成与源前后核

完整静读 generate_core_once.mjs（18274 B / 6330abb49a3e738122a211408cbba820cf9ade7c679ba0a40007a81796a32cd1）。它固定新root/key、实际Node版本和路径，禁止NODE_OPTIONS/NODE_PATH；同一个Node FD在前后各完整64KiB流式哈希，核FD/name/realpath身份，最终关闭。合计Python1次+Node2次完整Node字节哈希，代价没有隐藏为零。

独立review必须是所需schema、PASS并绑定同source freeze；全43源先逐字核对，明确本generator也在freeze。optimizer、shape checker、旧Core同时固定bytes/SHA。新目录generated_once必须不存在。原Core保留，原author不再调用。

唯一vm.Script载入两个固定定义，记录transform entered/returned与shape entered/returned。它执行一次IR对象转换及一次静态shape检查，不执行Core程序。vm上下文禁止动态string/wasm code generation，未注入FS/进程API；源仍按冻结身份审查，不把该上下文称作通用安全沙箱。

新Core只接受v9、指定新module、24函数、无exports；shape结果必须满足17保留/3替换/4新增、五循环、精确cap合成与SDK=false。整数JSON元数据先核Number.isSafeInteger。新Core<=1MiB且SHA不同旧Core，随后create-only写入、fsync、完整读回；shape也完整读回。所有冻结源及freeze随后再核，Node再核。没有放宽官方10M fuel、case数量或foreign-buffer接口。

## 5. 终态与失败证据

生成固定文件最多为INTENT/Core/STATIC_FUEL_SHAPE/RESULT/FAILURE五项，每项<=1MiB；均O_EXCL并逐次write、文件和目录fsync。Core与shape有完整readback，INTENT/RESULT的原字需Root随后采集。stdout/stderr有各自程序的固定字节/行数门，须连同外部原始终态保全。

RESULT中的计时/计数明确是写RESULT前prefix。RESULT写完后仍due检查；若超限或后续失败，不能只看已有RESULT升级成功。失败时可能只有prefix或Core文件，deadline以后不强写失败文件。catch/finally关闭持有Node FD，真实exit/timeout仍由外层决定。

模板false、未知新Core bytes/SHA为null、derived review仍必需。新审查只设置generation_source_eligible=true，不给generation_execution_admitted、SDK或science许可。

## 6. 后续门与限制

后续仍是21固定case、2compile、42VM、42native、warmup0/repetition1、同artifact两role。context总240000ms与两native role共享10000ms claim不能分别再给每role完整预算。240秒成功、4秒cleanup、245秒provider以及原CPU/memory保持；静态fuel界不承诺wall完成。

本次只审当前45源与其generation模板，不审尚未交付的SDK owner或source-stager附件。真正的支持域资格须绑定新Core实际原字、17原对象、所有新块与shape，再冻结fixture/oracle/运行时/owner并由Root单独准入。有限21例不能冒实际全部候选、模型或生产接受证明。

## 7. 可核结果

- 45/45交付原件完整Git读取；43/43 freeze长度/SHA相符。
- optimizer/旧Core/旧proof/旧checker与此前独审原字一致。
- request内嵌Python launcher与独立源原字相同。
- 无源码修改要求；本scope没有阻断。
- 本审查target调用、AST/compile、fixture、reference、H、模型、SDK、VM/native均0。
