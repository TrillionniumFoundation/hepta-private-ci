# Cache 独立 fix→fmt 门静态审阅
结论：PASS_STATIC_WITH_ACTUAL_EXECUTION_REQUIRED。未发现本次范围的源码/资源/历史证据接线阻断；这不是新后像测试通过或运行保证。
候选 helper d53c53977ac43e29c186f430d57188a40367cabd；workflow e142f132da0c605403f9725bdf309585ec583c55；RUN4353bb8e4bf3eba723ea2c2f71259801525c9077。
协议0eb38974116792c887a7c77390a22926d40094f1；精确差分ca90a262b8af6a3d230636709225f886f4fb65d0。

## 实读与独立核对
全文读新 helper400行、workflow114行、协议73行、RUN完整34针和原件映射；取原 helper3bd036与workflow99f183作纯文本比较。
21个helper替换及9组workflow替换（14处实例）独立正向/逆向重放逐字相同。14个身份/收件/生命周期/快照函数另逐字比较相同。
RUN34源778174B与旧RUN完整tuple逐项同；未将本次元数据比较称重新下载/语义重审这34份所有Rust源。
新RUN的helper/workflow身份实际全文SHA核；实际source f6c34307bdd884b577783bac6e5617779eaaaae9/tree d0f02b1772c101b8aea870df5e1fe3b1b362dfce/base c3955df63675bcfdb759974d914d585e21980731固定。
取回四个完整原件：receipt5f581631、JUnit541febc2、context52aeec82、旧RUNfce02f06，共196922B；每件实际字节数/SHA256与声明相同。
实际JSON另核原source/event/34 verified-pins以及before_test、after_test、final的每个原字身份和空diff，均相等。
实际JUnit以独立标准库XML reader核236 testcase、无failure/error/skipped、7必需叶各唯一。一个leaf实际完整路径为sequence_cpu_v3；准入明确按唯一leaf匹配，原完整name/classname保留，不冒称声明路径逐字等。
该纯文件reader的首次语法错误已保留；修正后只重读同XML元数据，没有导入候选/执行Rust/test/fix/fmt。其余为纯JSON/UTF8/hash/文本处理。

## 历史结果与新范围
原run50373299389/event7c6aef7e557b5397e68ec01f46d9dca82f81df26的test实际exit0、组消失、922.1446831226349秒；前后源码未变。
原fix实际timeout_seconds600、elapsed600.097060918808、exit143、组消失；原fmt仍not_started、原gate=false。
新helper在任何fix前检查四原件的完整身份、原测试状态/快照/JUnit、同source/tree/base/34针/7叶；并把四原件原字复制进新artifact/prior。
这些字节和ROOT取得正常平台原件的来源相结合；hash本身不是新的平台或owner签名。
新阶段只执行限定两crate的just fix，随后just fmt --base原c395；未调用CLI构建或新just test。
nextest只有版本检查；不能把旧236项叫作新后处理内容的测试。tests_executed_this_gate、cli_build_executed_this_gate、postprocessed_content_tested均固定false。
实际just fix仍通过真实recipe编译Clippy tests，不等于“没有编译”；不会因此制造新测试结果。

## 时间、进程与失败保全
新45分钟job/36分钟gate step；内部2040秒命令准入窗口、fix1800、fmt120、short30、cleanup2，final_capture另90。
每次timeout取该命令上限与绝对剩余窗口减5秒的较小值；不因晚启动重新取得完整时间。
1800秒是新增且显式的fix预算，依据原600秒未完成和已收冷构建/测试成本；不是改变旧失败或声称新Clippy必能完成。
2040/90不是所有Python读写/出版的内部hard wall；外层step/job实际终止可能截断末JSON。此范围协议准确。
独立进程组；正常或异常后均清理并确认组消失；未知组使后续命令拒绝。直接日志保留并流式核hash，无隐式同命令重试。
短私有create-only /tmp/ht-*、单Cargo job、固定工具版本、隔离target/CARGO_HOME及原环境限制均保留。
8GiB仅实际初始空闲观测；未声称物理内存/cgroup/aggregate CPU hard cap。self与reaped-child CPU账保留，RSS峰不相加。
before_fix/after_fix/after_fmt/final各存源字、完整patch/status/变动路径；只允许原六Rust路径且保护DENY_ALL/grants_any/cfg行。
普通fix非零可继续限定fmt并留结果，但gate仍false；timeout/异常直接收件，不假称after_fix或fmt已完成。
快照/末收件失败、硬取消、部分日志都保留真实状态。任何非空patch需ROOT另审；有限文本保护不证明任意Clippy变更的语义等价。

## 仍待实际门
新push/tree/ancestor真实绑定、工具安装、fix与fmt真实退出、完整artifact和变更后像均待ROOT唯一正常工程执行。
本次没有候选AST/import、Cargo/Rust/Clippy/test/fmt、H、模型或ref写入。Git仅read/create_blob；本意见不授予产品执行或训练权限。
