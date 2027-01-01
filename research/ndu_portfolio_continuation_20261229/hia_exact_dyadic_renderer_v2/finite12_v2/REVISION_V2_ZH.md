# HIA finite12 准备模块的首错与末期限修订 V2

状态：SOURCE_ONLY，等待 ROOT 独立 delta 审阅。作者没有执行 AST、import、fixture、oracle、HIA、test 或 provider；未写 Git ref。

## 修订原件与角色

V1 完整包 f5fc28eb11128bb635adf52d7ef88e7b6e6055be 的35件原件逐字保留在 history_v1/；V1 map另保留。
V1 独立审阅 599b9e8804c113b91be2dbeb0ec966bb059c808f 发现 R1，原 FAIL_SOURCE_PENDING_R1_MINIMAL_FIX 不改写为通过。
该同行审阅者随后按 ROOT 明确任务成为本次 prepare-only 修订作者，所以 V2 自检不算独立接受。

## R1 的确切问题与最小修改

原 renderer_workload_preparation.py 第184–188行已捕获 primary，却先执行两个时钟与 str 诊断，之后才 partial.update。
诊断再次抛异常时，会替换原错误；primary_exception 可能还未保存。
原第177–183行又在标称末 checkpoint 后进行两个时间读取。

V2 只改这一准备模块。进入实际时钟前，先给 fresh partial 建立原错误、secondary、lost 和 provisional槽。
初始两时钟移入原 try；成功路径先构造结果与时间观测，再调用原同一个最终 checkpoint。
只有最终 checkpoint 正常返回后，才置 completed=True 并返回已构造的 result。
成功时钟字段准确改名 before_final_checkpoint，不声称覆盖其后的最终检查耗时。

失败首先保存原 primary 与 traceback 对象；wall/CPU 诊断分别 best-effort。
每次诊断失败保存实际 secondary 异常和 traceback；该保存再失败时尝试标记 secondary_diagnostic_lost。
连 lost 标记写入失败也不得覆盖原异常，最终 bare raise 保持原 primary 与原 traceback。
原 stage/pending/输入与oracle前缀均不被清空。partial 是内存证据，仍须 Runtime原有有界保留器真实落盘/收取。

## 不变项与同步绑定

原 HIA、fixtures、integer oracle、result checker 三件 Python依赖及全部12数值输入不变。
prepare 数据回执 schema 仍为 hepta.hia-renderer.workload-preparation.v1；原 checker无需变更。
新 source generation 为 0a6cfcb63fc9a0b3111e1df8b00d4db82a12bf9a4f99dcadb85294d51198835c，覆盖唯一活动 source/ 下四件。
只更新源码路径/字节身份与 partial诊断接口说明；活动import root仍只有 SOURCE_PACKET/source。
旧 history_v1/source 不可加入活动 sys.path，避免加载旧准备模块。

8正常+4拒绝、12 oracle、24 VM+24 native计划、52数据原件、64件/4MiB数据帽、
1MiB通用单件/4096 ORACLE/65536 PREPARATION、660000 checkpoint帽以及600/540/60秒合同均保持。
没有新增checkpoint调用，也没有数值故障注入、第二次参考、重试或新runner。
正常成功时钟读取次数不增；失败诊断最多保守4条secondary对象引用。
Runtime仍须独立绑定实际安装/profile/context/source/原件/共享绝对deadline，不能仅凭本source包启动。

## 文本验证

标准 unified patch以原188行构建新221行，三个hunk可逐行重建完全相同的源码。
三件未改活动依赖与V1逐字比较；完整V1 35件和原上游18件不变。
所有本轮验证均是源文字/UTF8长度/SHA与Git逐字读回；没有任何 Python语法器或代码运行。
