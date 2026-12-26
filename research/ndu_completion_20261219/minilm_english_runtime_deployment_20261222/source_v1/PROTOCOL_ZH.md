# English MiniLM 固定依赖部署协议

## 真实前件和范围

本包是 source-only 的 resolve/deploy 执行入口，作者未执行下载、安装、ORT/NumPy/tokenizers 导入或模型。原 ABI 由 Root 完成：c9cae113a56df959dffb768faa698125a55bd69b，stdout1282B/SHA b61353ddf301ba1cb8ea5f2fd937d03499fe3119037b745540ba3444aefc2ca9。ordinary CPython3.14.4、x86_64/glibc2.43、venv/ensurepip/ssl 存在，numeric_epoch_admitted 仍 false。

原ORT1.23.2外层、旧环境缺失负结果与ABI源不变。新根只用于本次独立环境；不修改系统包、原Native/Cargo树。11源107289B，freeze2015B，原ABI1282B，共13固定物化件110586B；两个批准AUTH另加。原Owner f63107c6786ada223029e7ea0a572b5ed796f783 完整18154B原字，原I/O仅doc/root两行变化。

## 先解析，再独立批准部署

resolve 只读本机固定venv/ensurepip源码和由原sysconfig/ensurepip选择的本地pip wheel。读域仅 /usr/lib/python3.14 与可选 /usr/share/python-wheels；后一目录只在原配置使用时枚举，<=256名字，不搜索用户/缓存。20个原Owner各取一次固定release JSON，每件15s/2MiB、合计16MiB。必须恰有既定filename/SHA、非yanked、实际正整数长度和files.pythonhosted.org HTTPS URL；保存20raw及RESOLVED_INPUTS。

Root必须完整收回resolve RESULT/MF/H与20closed Owners，并核实实装venv/ensurepip源码选择器、实际local pip身份后批准deploy。官方CPython3.14.0/pip25.2源码只支持接口说明，不替代实装3.14.4身份。没有相容的真实选择器就停在该前件。

deploy完整重读resolve全部原件，由raw20重新构造URL/长度/SHA，并核同源freeze、source首末、20fetch顺序/Owner、当前bootstrap。26个新Owner精确下载20wheel+原English6；wheel总<=96MiB，English恰23514300B，单件<=32MiB，每件60s且受共享deadline。HTTPS验证chain/hostname，环境proxy禁用；允许最多4次固定白名单重定向。公共下载query只记hash。每请求越界检测最多额外1 body byte，TLS/HTTP framing不算作body计数。

全部wheel完整hash后，逐ZIP member核CRC/普通类型/安全路径/重复与大小写碰撞/RECORD完整SHA和长度；展开总<=1GiB、成员总<=20000（含local pip）。METADATA/WHEEL实际记录保存。仅导入已验纯packaging25.0原解析器，按实际ordinary CPython3.14/default markers/空extras核20节点19边及真实版本约束。多依赖、标签不符或任何差异均失败，不重新选版本。

local pip wheel也经全ZIP/RECORD/METADATA检查，不能有未列活跃依赖；立即复读bootstrap身份后，4原Owner依次运行private venv --copies、offline hash-lock install、pip check、stdlib-only distribution inventory。PIP_CONFIG_FILE=/dev/null；--no-index/--no-cache-dir/--no-deps/--only-binary=:all:/--require-hashes/--no-compile，不upgrade-deps。实际命令以固定Python源码argv为准。ensurepip执行已验local pip属于部署，不是神经前向。

最终21个distribution恰为20选择+local pip；全量venv文件清单、原model/source.json、26下载物首末、全部source/ABI/bootstrap/resolve首末相等，30原Owner必须闭合。invoke.started只记调用attempt，实际launch看原receipt.started；没有receipt不得推断已启动或关闭。

## 预算与失败语义

resolve建议H300s/512MiB/CPU100，work240/final280；deploy建议H900s/1GiB/CPU100，work780/final860。各命令最大时长之和可超过共享deadline；耗尽真实失败，不保证时间够用。原Owner保留一次start、wait/ECHILD、双EOF、group absence及first-error/cleanup；读取receipt/失败前缀的二次异常不覆盖primary。

采样新根2GiB，初始free>=剩余增长+2GiB，free余量2GiB。10s fullscan与>=1s cheap-free节流不是连续采样保证；实际max gap记录，无全局writer/独占free保证。父8GiB read/200000calls、1GiB write只计显式父IO；ZIP展开另计1GiB，pip/venv内核IO不伪称纳入父计数。输出<=128MiB/256文件，单JSON32MiB。

全失败保留已建目录、原日志和prefix，不删/回滚/重试。可能仍有writer时不hash该文件并明确标记。RESULT之后MF/readback/close/stdout出错仍退出非0；Root必须RESULT+MF+terminal H联合验收。

## 独立科学阶段

部署成功不能填写数值epoch或8+4+1资格。原13科学Owner及Rust/Cell/completion语义保留；ORT1.24.1/Python3.14需要新module/ELF实际目录、input binding、线程和Unix-socket门。没有384截断/随机投影，没有替代Cell owner。具体模型前向、数值同一性与质量全部仍待真实后续。
