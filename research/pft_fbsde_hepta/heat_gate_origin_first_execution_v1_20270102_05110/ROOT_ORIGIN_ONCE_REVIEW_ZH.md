# Gate-origin once：Root 逐行独立复核

Root全文读取379行模板、196行执行规格、完整plan与root freeze；
另已阅读全文审过原7个origin源及V1相对327行原证明的全部变更，
并读完独立source review和复用observer的360行修订源。
本次科学导入、fixture构造、测试、observer和loader执行均为0。

模板SHA256 a47d2229160e6dbbb100165817a9c07f8b0bb1bce709de341ec2c9e70bf77dcd；
计划fb91f0382b09d4c7621eec8485b98e48d063a7a71a00cf8ca5dcf4dcb05aac6d；
root freeze576f8e21409be4b5eef6a900fc329b7543d783ed44ea18ac1d81f0f54691c2e7；
填充脚本d6ddb3eab5a05764a765d1e71d3762da239b5a6b48cace5e1b83e2ae9664e8ac，163833字节。

两私有包共享一次types/Budget装载；absolute from-import映射至已加载私有模块，
relative import只进本family且前置模块已经包装。17份源均执行定义一次，
其中两份init仅docstring，没有加载另一份公共同名科学包。
每个模块定义后立即包装，再供后续from-import引用，避免引用绕开observer。

实际原归档22项与五外层原件均前后核hash。
root freeze绑定未填充模板，provider另绑定填充完整脚本，避免自引用摘要。
首次claim为xb且sync目录；硬中断不删除claim重启。完整源码与Library已先保存。

Root按原六组控制流独立核对：exp次数2/9/4/9/4/4合计32；
Budget构造1/3/1/9/2/4合计20；来源入口15次，其中8正常返回、7原异常。
_verify_parsed_origin为11次（8/3），_point为9次，ideal入口两次（1/1）。
这些只是执行前静态预期，不是首次运行成绩。
原fixture字节未改；没有添加实际candidate磁盘消费用例。
normal结果仍保持candidate_disk_readback_case_executed=false。

终态将fatal、缺失end_utc、活动/未递送调用、证据故障和静态次数不一致分别处理。
七条静止态等式由原observer.flush核验；异常不被替换为通过。
counter map含所有声明边界，未触达项保留0；cap外other组导致不合格。
若source写入或末尾归档失败，原文件与此前checkpoint保留，不自动重跑。

归档输入连同manifest检查30MiB，产物32MiB；
provider的600秒需要在请求中实际设置，本地脚本不冒称安装CPU/RSS杀进程器。
时间从run入口开始，排除解释器与顶层stdlib以及provider排队传输；
函数nested时间、累计Budget快照均不相加为总成本。

未发现阻止按固定六组进行唯一首次执行的静态问题。
实际功能、原始产物完整性、预算与资源释放仍须读取执行原件。
