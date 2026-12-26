# ROG 后备封装独立静态审阅

已完整阅读 launcher.py、preflight.py、协议、源码清单及成功的只读预检回执。未发现阻止这一冻结后备执行的具体控制、预算或科学身份错误；没有运行安装、模型或第三语料操作。

绑定清单 SHA256 为 865affd936c91bc73af8ee5a6fd3c18ed6a1c7b31b21ccd2d816f4d14366c815，launcher.py 为 46cd37950501e8eff740e7e1f2bb665619deb292aef372e5a48066b57375c560，preflight.py 为 8dc46aaa4d187c563447332b2e00bf4358f27cb57ee92400e2d983819ed7676e。

原科学源仍为 fb041a61b1796128090b1babcad745d95bdfdc00，实际清单仍为 a1568e825cadb79e7324d4094e5864a430d26d24a6a25b55266cab365ca70dba。两候选文件、六模型文件、面板定义与全部科学门均未改变。此运行使用已有环境和文件，不安装包、不修改 OS 限额、不重放两次已终结的云请求。

预检逐文件哈希并检查现有 Python 3.12.3、六包版本、实际导入目录和线程。已给出的回执确认 22 个文件身份、torch 2/interop 1、两 BLAS 池各 2、确定性模式与 F32 默认类型；model_loads、model_forward_calls、corpus_reads 均为 0。预检第一次目录错误的失败另行保留，没有把它记作科学尝试。

只有预检通过后才下载固定 Git blob envelope；源码检查 envelope 类型、完整解码字节数、Git 对象身份，再交给原冻结实际 runner。每阶段命令受共享 560 秒剩余预算控制；实际至多 120 秒，子进程多留 5 秒回收。协议规定的外层 H 任务须实际设置 600 秒终止上限，不能仅凭源码常量声称外部限时已实施。

finally 收集预检、阶段日志、实际全量/部分产物、错误 traceback 与按字节记录的 ZIP。completed 和 all_scientific_checks 分开；外层正常退出、成功打包或预检通过均不代表科学成功。真正执行后第三段即成为已暴露面板；结果应交给冻结独立验收器重算，不依结果改候选、门或面板。
