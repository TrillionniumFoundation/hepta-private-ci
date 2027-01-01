# Python 固定八调用一次资格准备协议 V1

## 状态与目的

本目录是 source-only 准备稿，没有 import、AST、资格或科学运行。主线程后来选择独立的 V8 九例路线；它不修改本 Python 八例/64KiB 历史，也不使 Python 获得通过状态。本目录只供日后明确准入时审阅；现在不派发、不重复任何旧任务。

原 brownian_laplace_box.py 保持 13517B / SHA256 1c455927610a9c5c94ef55099e5a69d278014bbb16eb53233877793c6b663ddd；原 wire_process_cleanup_v2.py 保持5292B / 68fb08f90bb11ba305aaaa8fdbe5a97405c7e351a927f03cb706cb5b55dcf8c2。源冻结恰有六文件：这两件、run_laplace_qualification.py、local_laplace_once.py、REQUESTS_V1.json、本协议。freeze自身的完整SHA由唯一调用argv携带，不自循环。

REQUESTS_V1.json为3654B / 9a9a800997f16ce7836fb1d56471e99a30825dc2be97faa20338632638be97c5，全字节固定。仅一个新子进程、一次核心模块载入、八个核心API调用；0模型/数组/采样/旧控制/网络调用。没有自动重试或自我续研任务。

## 固定小集合与独立预言

1. rho=(1,3),a=1,q=(1/2,1/4)，enclosed，预期Work3972。
2. 同rho/a，q=(1/3,1/9)，enclosed，预期Work3976。
3. 两q均1/2，ROOT_BOXES_NOT_STRICTLY_SEPARATED，Work3933。
4. q1={1/2},q2=[1/16,1/4]，UNIFORM_POSITIVE_VARIANCE_NOT_ESTABLISHED，Work3936；此盒含合法模型，not_established不能写成无解。
5. conditional_on_hit合同拒绝，Work0。
6. q1含0端点，STRICT_Q_INTERVAL，Work10。
7. rho1非规范2/4，CANONICAL_RATIONAL_REQUIRED，Work1。
8. rho1分子2^128，INPUT_BIT_CAP，Work0。

预期8 attempted、4正常returned（2 enclosed+2 not_established）、4预期InputRejected、8案通过。主要Work15828；20个核心log级数/1920项/16range/4isqrt。各案精确原异常理由及partial trace均保留，异常不算正常返回。这些均为手算的未执行预期。

独立oracle使用z=(m−1)/m，m=2、3，N=1024：
L_N=Σ(j=1..N)z^j/j < ln(m) < L_N+z^(N+1)/((N+1)(1−z))=U_N。
不调用核心atanh、256-bit定点log或sqrt。由L=ln(m)得到k1=L,k2=2L,v=1/L²,mu=1/(2L),sigma=1/L；精确代回两rho分别1、3。每个输出盒须包含整个独立参考盒，不能只比较一个近似点。两oracle每个3089次显式Fraction运算、1024项，合计6178次/2048项；不把显式运算数当全部约分/位运算/Python指令成本。

L_1024=lcm(1,...,1024)<2^2046；由L_(2n)/L_n整除(2n choose n)逐倍递推即可。级数各项与尾界有共同分母m^1024 L_1024，1025=25*41整除L_1024；因m≤3<4，分母<2^4094、分子<2^4095。保留分数4096bits，参考倒数平方8192bits；内部Fraction未约分临时整数不冒称同位限。Python底层约分/内存由整child资源和wait4另计。

## 一次本地入口与资源

固定入口为 local_laplace_once.py NEW_DIRECT_CHILD_DIR FREEZE_SHA256，调用Python须带 -I -B -S。输出目录必须是源码目录的全新直接子目录；mkdir/O_EXCL创建，任何旧目录或旧文件存在均拒绝，不能删除后重试。当前准备请求中路径只是未来物化位置，当前没有观测一个可执行环境或启动作业。

Linux CPython仅接受3.11–3.14；真实解释器版本和单CPU affinity在parent/child记录。无依赖安装。parent设置CPU40/45s、AS768MiB、NOFILE64、CORE0、FSIZE64KiB；单child设置CPU30/35s、AS512MiB、NOFILE32、CORE0、FSIZE0。child stdin为DEVNULL，stdout/stderr必须是PIPE；不得在FSIZE0时把stdout直接重定向常规文件。传给child的环境仅LANG/LC_ALL，不传服务令牌或用户凭据。

parent观察child最多45s；原cleanup仅针对自身Popen句柄及其新session/process-group，最多5s/1000poll，不碰其他进程。parent初始alarm60s、finally窗口15s，正常调用器总墙钟上限75s，保留最后终态；文件系统不可中断或外部失联时不能由这些代码推断终止。仅一次Popen，无备用命令、换key、自动tactic或重派发。

source模块和request读取均严格大小/SHA、常规文件、O_NOFOLLOW、同fd前后stat；返回bytes/read_returned紧接read，位于with内部。close/identity成功才增加validated。外层前后核全部六源及freeze，child前后核自身/core/request/freeze。仅这些显式读取计入source I/O账本，不等于Python标准库或OS全I/O。

## 64KiB完整留存分配

| 输出 | 最大字节 |
|---|---:|
| child.stdout | 45056 |
| child.stderr | 2048 |
| OUTER_INTENT.json | 1024 |
| OUTER_RECEIPT.json | 14336 |
| outer stdout pointer | 1024 |
| outer stderr | 2048 |
| 合计 | 65536 |

case上限为14336、14336、4096、4096、1024、1024、1024、1024；metadata上限4096，整JSON另强制45056门（连接开销亦由总门覆盖）。core返回的not_established partial以明确path引用同一core_trace.partial，保留原返回的完整序列化SHA；此为无损字段归并，不是新结果。两oracle完整log区间以hex保留，其他参考盒由冻结公式重建并保留其完整规范序列化SHA；此Python历史准备与后来保留所有参考盒的V8版本分开。

普通失败仍保留已完成计数；任何case/总JSON超cap都必须失败并明确省略/原长度/原SHA，不能把部分诊断称完整。不会增大cap重跑。outer两pipe非阻塞读取，在每次read返回时先记全部实际字节，再判cap，超cap只保留上限前缀并标truncated。成功必须两pipe到EOF、无truncation、child exit0、子结果通过、所有源前后相同。

outer stderr本身也限2048B，普通异常经过小fallback；需要完整原stdout、stderr和外部观察exit0一起验收，单独看到receipt中的passed不充分。stdout最终flush失败或最终receipt无法写出不能算成功。模块首次导入前/解释器崩溃/强制终止等无法得到receipt的边界由调用器保留失败/未知，不能补写成功。

## 成本、失败与UNKNOWN

whole-child CPU/user/system和peak RSS仅来自该owned child的wait4原usage，涵盖其模块加载、全部新数学资格、JSON写入和退出；不等同服务端/调用器费用。wall记录从launch attempt到bounded collection，并另保留正常wait4终态观察时点，不能称无观察延迟的内核运行时。

Popen attempted但未返回句柄时，无论cleanup(process=None)的原缺省如何，外层强制launch_unknown，完整child CPU/RSS为null；有句柄但无法取得终态为terminal_unknown。未attempt才可记child CPU0。迟到、kill或部分原始结果不得自动转通过。失败/UNKNOWN没有新key或第二次运行授权。

parent自己的CPU/wall只截止最终receipt序列化前；包括其cleanup CPU，不包括模块初始import、最终JSON/write/fsync、stdout写/flush和退出。最后文件写入的I/O也在该截点之后，不冒充已在receipt内总计。服务和调用器成本为null，除非主线程另有真实观察。

原cleanup不改；outer复用其wait4/owned-child收尾结构，但为本任务FSIZE0改成双pipe有界采集，并加source/输出门、no-handle修正和普通异常fallback。它不升级为对恶意Python、未知后代或内核不可中断I/O的隔离机制。
