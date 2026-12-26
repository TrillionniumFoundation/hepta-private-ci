# HIA → 实际单路径生成独立源码审阅

## 结论

最终索引 f9a9f97c118805c2e974c700191f2c8b14923d38 的限定独审未见新的确定源码阻断。实际 refined token j 和原第4张 Q52 票送入原生函数，原生返回值实际决定 T／TI；Python selector 只作对照，无失败回退。FD／映射／原 Epoch 首末门及失败费用接合成立。

这是源码结论。新 H、当前加载集合、618 次 FFI、1107 次生成均未取得；旧80资格不替代新执行。本审0 H／宿主／ref／模型／候选导入、0 ELF加载／SMT重跑。仅Git原件、字面patch、base64解码／SHA／整数及JSON核算。

## 1. 来源与覆盖

仓库 TrillionniumFoundation/hepta-private-ci。最终索引22402 B，SHA196e01cfb2c92d90f1fe3a35fddf06c3e7cf1fdf8dc98f49f729cd5ed11a39a3；MF b0b82316eef01e93665f444b805d9d5b0034af4d；core5f52bb27c5841909d1038d847deabc4303c8adc0。

65不同对象849358 B首末全文／SHA相同。六候选Python1427行82722 B全部语义审阅：

|文件|blob|
|---|---|
|at_hia_native.py|03f6a083620612d19c1505d1f38b9fcd45e28a16|
|at_hia_checks.py|261283320e66f8bdd295e570a921efe48cde7672|
|at_profile_control.py|475dcc9097bf584540c64f4e4198cd7431deb14b|
|single_path_generate.py|978f6dbdc8ea6e6155c89e286ff4e2d311695cc5|
|at_profile_study.py|d3bbd8cfb0ba32fc3179aa8480185d4e938100df|
|run_at_hia.py|8b293e6f8d295e2d657fdf398569ed935aa2e9f4|

必要复用的rescore_runtime、recovered_runtime、single_path_support、at_q52_control、at_profile_reward、bootstrap亦全文读。path_comparison_study只语义读实际调用的imports／identity_pass／prepare；其他旧库全字节核收不计为重新语义审遍。详细对象／覆盖见READ_IDENTITIES。

适用patch464b226f6963a159d9f23c4e04381bf9e46e7432的21hunks +83/−21独立正反逐字相同。原逻辑patch只差outer旧文件名header。原outer的need/pin/stamp/checked/put/json_bytes/closed_prior/admit_history八函数原字保持。

## 2. 真实分支控制

generate的at_native只允许固定profile；None保留旧路径。T先执行原encoder/p0/a0/text_refiner/pt得到实际j，再传internal_tickets[3]。

select在FFI前核exact int（bool/float拒绝）、j∈[0,9]、ticket∈[0,2^52)，本次work已准入／到达控制点、node为最后节点且共4个、policy=mean600、a0=T、前pt选择=j、末票相同且已经消费4票、没有重复调用。

实际_function(j,ticket)返回先保留，然后对照Python selector；不一致拒绝并使native绑定失效，不能用Python结果继续。返回0/2直接决定T输出或真实image_refiner的TI；输出连接ELF SHA及native call index。keep_at保留旧at神经forward，omit_at保持冻结省略规则；不改p0/a0/pt、refiner、reward、模型或样本，第4票仍消耗。

## 3. 原ELF／FD／映射与Epoch

原base64 e232c4c896231c5d1082bf02b36eaa6b0628c1b3独立解码13720 B，SHA4b4e6b21332945dc750349a3a2e37b2b98ffa46288c10f0c951aa17eeaf046f5；ELF64小端／ET_DYN／x86-64头字段同。

open要求Linux x86-64/LP64/小端、固定普通单链接文件和完整pin；一次O_RDONLY/NOFOLLOW/CLOEXEC打开并持有FD，以/proc/self/fd/N加载。最多3次pread，每次先预约13721 B，读前后fstat/lstat dev/ino/mode/nlink/size/mtime/ctime对初始身份、完整SHA对原件；无自动重试。

库在Epoch.before之前加载。outer明确核ELF在before maps/files、映射dev/inode等于FD、文件pin等于原ELF。未改Epoch继续全modules/maps/loaded-file，不增加允许根或忽略deleted/memfd/未知可执行映射。原Torch两个虚拟alias门保持。

Epoch.after在FD关闭前；CDLL/function引用保留到进程终止，不手动dlclose。模块和所选映射文件身份首末严格相同；raw maps文本只记录。2048文件并集/4096模块、2GiB/16384calls/4100opens、8×512 Reader及旧Reader局部门保持；当前真实集合是否能通过须新H，不预填。

原build 0ecb21993ae490479444a3570fab2d58febd8e0b、machine 090d7982ff8c4b87afa6c8741172fe5145891970与ELF相接。本审仅核保存证据与边界，不重跑证明。标量acyclic export、SysV和loader/CPython/libffi/ISA/solver信任不等于整个生成器正确性；FD/路径双核亦非对恶意并发writer的原子防护。

## 4. 固定预期与失败费用

以下是新H静态预期，非实际：

|类别|生成调用|native|
|---|---:|---:|
|原qualification|27|18|
|两mode×两context全部正叶|1080|600|
|合计|1107|618|

18=两个后续模型预算拒绝前已发生FFI+16边界返回。6 legacy不绑定、3坏profile在绑定前拒。每正叶组T100+TI50，共600；STOP10+I10+IT100四组480绑定非T。1098绑定=1107−6−3=618+480；1102返回、5指定拒绝。

新8参数拒例仅arguments，0FFI/模型，不重跑旧80。audit逐行连接实际输出或失败work、顺序call index/j/ticket/selected，非只相信总数。后续模型预算失败保留已发生FFI；native本身错误阻止后续native调用。

参数预留1236字、参考比较618×16=9888槽、audit1107×24=26568槽。资格MAC258848+正叶13133440=13392288独立手算同。源码槽位不是CPU指令数或完整物理费用。加载、FFI、对照时间分列，不冒未来驻留/内存上界。

## 5. 奖励／预算／输出／失败

STUDY实际写且全文回读后，reward接其真实SHA。旧字值/law门后仍1个认证exp因子和300区间乘法；无新逐叶exp、训练、AD、LP或checkpoint选择。

source_root=/home/qian-qi/.cache/ndu-single-path-generation-282018167c22-v1/at_hia_binding_source_v1；
output=/home/qian-qi/.cache/ndu-single-path-generation-282018167c22-v1/at_hia_binding_run_v1。

42payload531078 B，加freeze/manifest28029 B，共44native559107 B。32 unchanged_parent逐项同父blob/bytes/SHA。map目标唯一，1 ELF明确解码、43 UTF8原文。AUTH/plan/map/request的source/output/pycache相同；原对象插值问题未出现在本包。

15输入14817999 B；payload、输入和AUTH/freeze/manifest两遍120次高层读。AUTH按65536 B上限得named30885404 B，再加ELF41163 B=30926567 B，低于32MiB2627865 B。此固定流程和不含loader分页/kernel物理IO，也不代替Epoch独立2GiB账。

正常6输出单件帽之和30539776 B，加1MiB晚期失败31588352 B<32MiB总写；16尝试/回读门保持。first_error和cleanup_errors分开，失败尽量保存native/checks/study partial；已尝试文件不覆盖、不自动重跑。native abort/外部信号/绝对时限可阻止Python收尾，不保证每种失败完整落盘，必须据真实H终态与已有原件判断。

请求600s/work480/final540、2GiB/CPU100，-I -S -B -X pycache_prefix固定到新output。AUTH source_review_complete/previous_results_review_complete仍false，source_publication为null，未预填Root尚需确认的事实。

## 6. 执行后才能关闭的边界

本审不要求更改冻结源。Root的新单次H仍须保留实际Epoch、618 FFI和1107生成连接、8参数拒例、原27、1080正叶、奖励和完整终态。两训练context不能推广新512外域；原HIA证明、神经生成、全策略物理费用、部署权限及一般NDU最优各自独立。wall/memory/当前加载并集/全物理费仍未知。

READ_IDENTITIES列完整65对象与真实语义范围；STATIC_CHECKS记录本审字面patch、ELF和整数预算核算。它们证明本次源码审阅完成，不证明候选已经执行。
