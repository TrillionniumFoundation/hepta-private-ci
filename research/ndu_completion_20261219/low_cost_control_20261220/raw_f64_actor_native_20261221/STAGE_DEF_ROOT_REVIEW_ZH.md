# Raw96：D/E/F完整接线的root静态审阅

结论：D/E/F八源可进入明确ROG迁移与身份冻结。root已全文阅读五个Python源（774行）及三个阶段协议（89行），并结合已审A/B/C2、D独立审阅和完整候选身份核对；本次没有import候选、枚举fixture、计算参考、构造Core、编译或执行native。这里是源码接线结论，不是科学运行成功。

## 消费与生产端一致

D要求实际caller的Popen.wait退出0，再要求对应stage的child退出0、output_complete、最终ECHILD及observed=[]，再要求inner构建的目标、源、完整清单、Core/object/shared及build receipt身份。E按照相同命令顺序、schema、role/target、绝对路径和freeze产生这些字段；caller收据在stage真实退出后写在封存stage之外。三个层次的成功不能互相替代。

每个worker只加载本目标的新shared工件；library／函数在同步调用期间有强引用。全量2048B自有分配、真实非对齐／邻接／重叠布局、长度769仍在已拥有范围内；完整u64高低状态保留。成功只改变指定output，拒绝保持所有allocation字节。每次attempted在FFI前记录，returned在验证前记录，错误不会被计入verified。

## 固定阶段和收尾

E严格按六diagnostic及十八actor各build→worker，共48个fresh stage。每stage自己的Owner管理其child session，真实reap与drain完成后才封存；driver实际等待stage进程结束再消费。失败保留已发生调用、原日志和not_started，不继续下一个目标或自动重试。

F在建立最终Owner之前读取预发布Git的21个blob（18源／协议、freeze、两helper），逐字节比较；随后启动唯一driver。最终ECHILD之后的verify只进行当前进程字节读取、原JSON状态核对和完整成员检查，不再启动Git或新检查子进程。F重读48份caller/stage/inner与日志，并另行相加保存的计数，核对driver及固定PLAN。

全部成功的计划为24构建／48 build API、24 worker、32236 attempted=returned=verified、64472 trace行、8496成功／23740声明拒绝，成功actor6372×288=1835136 Linear MAC。静态逐目标数量与B组清单一致；这些不是本审阅实跑数据。F的保存结果汇总仍是同一实现体系内的交叉核对，不冒称作者独立算术审计。

## 资源和观察边界

180秒约束各owned child wait，3600秒约束最终driver wait；driver对stage没有额外抢先超时。最终哈希、外部IO和受限cleanup另记，协议没有承诺所有逃离group后代均被终止。任何未完成ECHILD均失败，不能由None推断空后代。整个outer还须由外部collector实际wait及HeptaRuntime权威工具终态确认。

每行gzip flush不等于fsync／断电保证；正常关闭应有完整footer，信号中断的前缀只能作失败证据。磁盘检查是运行期检查点而非全局硬配额。C2新Python／linker身份必须在ROG实际满足，旧工件只作为历史前置，不加载旧.so。driver、build、worker都会完整解析相应profile JSON；保留原F64 hex字符串不等于数值解码或读取训练数据。

## 后续门

完整18源候选清单已齐备，仍需明确source→target和每文件SHA、全新隔离目录、完整干净a2bc7 compiler、ROG身份冻结、预发布freeze及逐blob回读，之后才执行唯一正式资格。新融合组件不包含模型生成、实际fallback／STOP整路径、新joint参数、质量评价或公平时间对照；这些范围不因本次接线通过而消失。
