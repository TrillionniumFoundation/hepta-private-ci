# HIA at 节点实际联接候选 v1

## 范围与状态

本包把已保存的 at_q52_control ELF 接入原 single_path_generate 的固定 keep/omit-at 分支。作者只做源码、字节与精确差分核对，未导入 Python、模型或 ELF，未执行 H、资格或 FFI。原 HIA 的80次调用和机器证据是历史输入，新联接结果仍全部为 null。

模型、encoder、text/image refiner、decoder、输入、票带、Q52计数与奖励定义不变。原 Epoch、checked、put、closed_prior、admit_history 完整原文保留。新旧运行根分开，原源、输出及失败记录保留。

## 实际调用位置

原 pt 节点从真实概率选出 j，前三票已消费。在原固定 at 节点登记第四票后，新接口接收该 j 与原 internal_tickets[3]。先验证精确 Python int（排除 bool）、j 属于0..9、票属于0..2^52−1，再以两个 c_uint64 调用唯一导出，返回类型为 c_uint64。

HIA 返回0才进入原T输出，返回2才执行原 image_refiner 后输出TI。原 Python selector 仅核对该返回，差异即停，不回退。keep_at仍支付原 actor/softmax/Q52 诊断；omit_at保留原已授权省略。新比较不会把旧 actor 概率冒作固定表的来源证据。

## 加载与原 Epoch

Root 从原 base64 blob e232c4c896231c5d1082bf02b36eaa6b0628c1b3 解码一次，create-only 写成新 source 根下普通单链接的 at_q52_control.so。原 ELF 为13720 B，SHA256 4b4e6b21332945dc750349a3a2e37b2b98ffa46288c10f0c951aa17eeaf046f5；不重编、不重链、不下载。

只打开一个 O_RDONLY|O_NOFOLLOW|O_CLOEXEC fd。完整字节 SHA 和 fd/路径的 dev、inode、mode、nlink、size、mtime、ctime，在加载前、加载后和关闭前核同。CDLL 使用 /proc/self/fd/N、RTLD_NOW|RTLD_LOCAL；此 fd 指向普通 source 文件，不是 memfd。

原 Epoch 允许 source 下普通映射，但不据此预称本机加载通过。新入口必须在原 before maps/files 找到该 canonical ELF，核同 fd 的设备、inode及完整pin后才调用模型。未知、删除或越界可执行映射仍拒绝。新 ELF 和 ctypes 实际依赖进入原完整 loaded-file 集合与2GiB读帽，不增加允许根。

原 after 继续比较完整 modules/maps/files；比较完成后才第三次读取 ELF 并关闭 fd。CDLL/function 引用保留到进程退出，无手工 dlclose。若实际映射无法满足原门，结果失败，不放宽隔离。

原机器证明的 ABI、受信 loader/libc/hardware、栈及无敌对并发等前提保留。八项参数拒绝不执行 native abort；信号、故障或 native trap 仍不保证 Python finally 一定运行，Root 必须核真实 H 终态和原件。

## 资格、实际路径和费用

先做8项纯主机参数拒绝：两个 bool、两个 float、j=-1、j=10、ticket=-1、ticket=2^52。全部0模型/0FFI。之后同一新运行做原27项定向案例，再做四组各270个正支持叶；共1107次generate、1102返回、5项原指定拒绝。

固定profile绑定1098次；6次legacy非T不绑定，3次坏profile在绑定前拒绝。480个绑定非T返回不进FFI。到达at的618次为前27项中的18次加600条正路径；两项 image_refiner.2 预算拒绝发生在FFI之后，保留已付调用。

每次FFI调用前预约日志行、两参数字与比较槽，分别保留返回、比较、异常与耗时。审计逐条接合1107个原摘要、1098绑定及618调用，核真实j、第四票、选择、输出、顺序和失败前缀，不重算模型或native。

原实际线性MAC计划13392288，完整操作向量继续比较。没有新增AD、训练、RNG、LP、full-tree或旧80调用重放。原STUDY全文写回后才执行原奖励核的一次认证exp。有利收益不是执行成功条件；部署票均匀性、物理总成本仍未知。

## 有限预算

H600秒，工作480秒、收尾540秒，2GiB、CPU100。原named reader32MiB/192次和Epoch2GiB/16384次/4100opens不变。42payload加2metadata，共44native559107B；15科学/历史输入不变。AUTH至多65536B时，两遍named读取最多120次、30885404B预约；三个fd读取另预约41163B。两部分固定流程合计30926567B，低于32MiB；失败不额外重试。

618次FFI预约1236参数字、9888比较槽；1107行审计另预约26568槽。槽数是源级账，不能称硬件指令、CPU时间、全部MAC或物理成本。load_ns只计CDLL，ffi_ns和comparison_ns分列；不覆盖完整哈希、读盘、驻留、票生成或decoder费用。

输出总帽32MiB，最多16次create-only/回读保持。正常六件STUDY、REWARD、HIA_NATIVE、HIA_CHECKS、RESULT、MANIFEST；另保留一次FINALIZATION_FAILED。详见BUDGET。省略线性MAC不意味着selector、加载、FFI或decoder物理费用为零。

## 派发

Root审阅、正常分支发表、create-only物化43文本与1ELF并全文读回，再填AUTH三个审阅/发表槽及实际SHA。模板未填不可派发。新输出根一次使用，不自动重试；全部失败原件和已付费用保留。本包没有实际通过、性能或新H身份。
