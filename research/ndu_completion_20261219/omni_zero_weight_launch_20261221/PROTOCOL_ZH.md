# 固定Q资格的正常research提交载荷

## 当前状态

这是一份待root审阅、发布和明确授权的启动候选。已实际进行的工作仅是本地/ROG字节复制、哈希、tar成员回读及AST；没有导入或运行bootstrap/Q、获取新资产、安装包、创建云资源或提交作业。

科学入口固定到Git `4b83f901478703f43aaae897728d21fe6ffa9927`；九源及SOURCE_FREEZE全部字节来自已发布版本。freeze为 `d57ccfe905f81260de4244beea469628a9f49071e292aace0af7576ae76e0736`。本目录没有改变Q代码、七wheel、门槛、预算或失败出口。

## 正常接口和载荷

已读普通 `hepta_colab.py` 的submit限制：代码最多262,144 B、artifact最多32项，wall不得超过所绑定profile。现有private-inputs-v1是另一套固定16文件/8 MiB/60秒接口，本候选不调用它、不扩大它的限制，也不对其元数据做伪装。

使用正常 `research-3600s-128m-v1`，原128 MiB单文件上限和8 MiB每流输出上限不变。`colab_zero_weight.py`实际123,670 B；嵌入的79,636 B xz仅是28份科学代码、补丁源、原Owner、配置和张量头部元数据，解压695,749 B。没有任何checkpoint权重、SenseVoice model.pt、秘密或云身份材料。它不是以编码方式运输大模型权重。

另八份公开HF文本/音频资产共10,604,519 B，全部URL、revision、精确长度与SHA在INPUTS.json。最长文件4,464,119 B。只通过正常允许的HTTPS网络获取，不使用私有账户或额外代理。初始URL固定；重定向限官方HF域名且始终HTTPS，响应须200/identity encoding；完整长度/SHA匹配才入Q。正常HTTP重定向不当作重试，任何下载或校验失败均停止，不补跑。最终将全部26输入及10源码/冻结文件逐项核对并拒绝未列出的文件。

ROG已有26输入的准备只是独立可复算参照，不假定Colab能读取ROG磁盘。公开资产会在获授权的真实云作业中获取并再次核对；成功的本地字节准备不是实际云兼容性证明。

## 进程、时限和资源

普通runner固定SHA `33fbb94bd16a5c652ccae44cc5494966f8fa5744efa5c1e8702de7ad77e89778`。它在新session内启动CPython，以 `-u -c` 的runpy引导code.py，并按profile设置FSIZE；本候选不修改任何限制。bootstrap检查CPython3.13.18、断言启用和实际FSIZE。准备阶段300秒工作界、每次网络I/O最多30秒；本阶段没有任意子进程。

全部身份匹配后，bootstrap在同一provider拥有的Python进程中用 `runpy.run_path(..., run_name='__main__')` 调用冻结run_once.py，并传固定argv。这里没有另一个可冒称真实OS退出的中间loader进程，也不把示例CLI的 `-I` 虚构为普通runner的实际启动flag。Q内的pip和资格子进程仍逐字使用冻结源码的 `-I -B`；原Owner负责WNOWAIT、真实Popen.wait、进程组收尾和ECHILD。

V1作者静态自审发现：普通runner没有-B，顶层helper导入会产生source/__pycache__，破坏最后的36文件集合门。V1六文件完整保留且从未执行。V2仅在runpy入口窗口保存并设 `sys.dont_write_bytecode=True`，finally恢复原值，同时记录原值、窗口值和恢复值；这是本进程的Python状态控制，不声称runner实际传入了-B。九科学源及26输入字节完全未改。

run_once.py原840秒工作deadline、pip180秒、Q300秒和各有限收尾保持不变。正常submit请求wall=1500秒，未改profile3600秒总上限；provider超时可以先终止整个普通任务，失败原件需保留。基础环境/内存/磁盘/依赖的实际检查均由冻结Q执行，不以本准备推断它必定满足。

bootstrap记录 `entrypoint_system_exit`，它只是同进程SystemExit值；真正OS终态必须来自provider的cloud_receipt及原H操作终态。run_once及Q输出身份、所有36输入首末SHA、完整archive身份与passed仍必须同时满足。Q完成只意味着零权重路径资格，不授权权重加载或生成。

## 固定产物与失败收取

普通submit声明三项：`ndu_zero_bootstrap.json`、`ndu_zero_summary.json`、`ndu_zero_evidence.tar.xz`。外部stdout/stderr另由原runner保存。若科学入口未启动或未能写summary，bootstrap只创建明确not-started-or-incomplete且passed=false的占位；若没有science archive，则创建含bootstrap失败及已存在partial evidence的失败档。原已写summary/archive不覆盖，损坏或不完整的原件仍保留。强杀或文件系统错误可能令最终产物缺失，应按真实provider失败记录，不能补造成功。

收取顺序固定：保存原submit返回身份和code/payload/runner/profile绑定；run仅一次；读取同job权威终态和完整分流日志；按实际artifact清单逐项fetch并核SHA；展开archive逐成员验证；对照内外退出、Q/source/input身份。任何unknown都保留，不能重用key隐式重新执行。源码准备H exit0不替代这些将来的实际证据。

使用新provision/submit key，账号alias仍qiqian。具体argv和H预算在LAUNCH_PLAN.json。收取不涉及凭据或其他任务。资源release属于另一个正式管理动作：既有release调用曾因FIXED_RUNTIME_NOT_FOUND失败，当前没有在本候选中伪称该问题已修复；不通过改绑、写journal或unstarted专用路径制造释放记录。新的实际终态/资源清理由root按官方接口独立保留。
