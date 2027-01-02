# Gaussian迁移与ACT正式构建：增量审阅R2

本轮继续实现迁移所需接面。已写源码、静态审阅、实际执行和生产晋升分别记录。会话日期按客户端为2026-12-31；原服务UTC时间保留在执行原件中。

## 已推修复及原运行

source-pair R0原run53282258243失败于私有codec导入；R1依据该次实际格式后源，将路径修正为crate::cell_journal_codec::gaussian::RETURN_TAG，其余数值语义不变。R1已推main提交3f5d53f69a584709cfc268a554e249d1ee4c7c1c，21路径远端完整回读一致。首次原run53288079198/job165025987336/attempt1本次读取仍queued，无artifact。prior reference原run53287665678/job165024718714同样queued。没有重派同一实验，也未把排队计为成功。

R1保存件reader5350c365ce7e9d6e6186e182fbd4610dd548485d仅改变8绑定常量与2路径/来源文字，21函数保持。实际执行封套补明确的SIGALRM/SIGXCPU解除mask前提；原reader算法、120秒/90–100 CPU/512MiB条件保持。

## Gaussian专用source fence

完整候选25c891699b8aef10ce3880b7cff52ac80b485aa9为12唯一路径、6完整父像。Root已读39396 B全增量、新代码及原parent fence、journal replay、Gaussian commit/failure和writable相关路径。

binding固定header、shared head、definition、完整checkpoint、frontier、writer epoch与revision；另绑定原Gaussian operation/semantic和唯一migration proposal。来源必须是原committed状态，两类pending拒绝。首次append沿原File/witness持久化后才安装fence，再核witness。exact retry不append；其他scope的后缀不改写历史来源。单个私有fence变为Parent/Gaussian变体，通用writable拒绝任一变体。新tag10独立编码，原记录格式不变。

七项测试已写、Rust执行0，覆盖cold retry、字段拒绝、pending/expiry/cancel、共享容量、witness故障与cold replay。源码仅冻结source，未完成target、route、adoption或effect。

迁移后target的genesis不是原RETURN observation receipt。再次编辑需显式Migration origin及持久lineage，不能放松原观察前驱cursor加一/同模型条件，不能以generation代替真实编辑次数E。

## 19源组合与25项定向回归

source-pair6、typed prior7、fence12已三方合成19唯一路径，完整胶囊ac83c43a33d688209cf99c6b0d588ba9d0947d88，7生产父像、12新路径。共享三文件是cell_journal.rs、lib.rs和cell_gaussian_journal_tests.rs。Root完整审阅4696 B接线增量；其余16件保留各自原字节。

预定25测试为17新增结构测试+8原parent-fence正常/故障/replay回归，保留完整nextest清单、过滤和ignored区别。实际测试0。四控制程序与原R1逐函数比较，qualifier28函数不变，三处只改范围/计数/schema；sourceguard11函数不变，prepare/launch主要改独立目录。13命令及原资源限额保持。

此草案明确UNBOUND：必须先接受原R1实际fmt_final，核当时生产父像，再冻结最终源码。没有加入prior原生19、ACT23或Gaussian target安装；不将旧Temporal split/genesis结构测试误称Gaussian数值迁移。

## prior原生桥接的正向覆盖缺口

桥接c20b5a88bed86ae92c30dcbb6f08ec7ea9f20845含19源、14父像、5新路径；独审0fdf68953516e60d849833db33a99d64d47ad98a与Root完整非Core增量审阅未见ABI/错误码/请求保管的必须先改问题。Core44e83c6b1d1ce78e4edf05e9810537a7901f6cf3保持62809 B；编译/native执行0。

输入/输出/work为21072/17648/0 B。正常attempt保留完整请求、输出前后、原状态、archive身份和方法墙时；trap不保证正常返回。feature独立opt-in，正式static/B1/B2/B3另验收。

现有六次正向native计划仅翻opaque tag，prior arrays不变。它们不能排除“只复制重标而不reweight”的错误实现。后续桥接应复用已接受reference的native_seed/tilt、native_t1/tilt、native_t64/tilt完整input/output，确认prior与joint真实改变并核全部17648 B。参考尚未完成，不预填实际期望。固定面板复用不算新自然轨迹或泛化证据。

与ACT共有14路径；两方单独combined注册各期待3模块，组合须明确核4模块。正式总集合独立194+2，组合预期195+2，最终仍逐条核真实role；原Gaussian独立两模块scope保留。

## ACT控制四项定点修订

canonical ACT仍是23唯一路径095b02d7e6dd90dce74ed092c0882b721d0efab8，错误重复路径草案不参与合并。独审e4e8fe0ffe38d343ddc9fcd5e929e91b52e66a65完整读两Rust harness、14 controls及原数学字节。

| 项目 | 具体问题 | 修订 |
| --- | --- | --- |
| A | 正式binding需要尚未产生的fmt/fix后源码 | 复用原监督器作preparation-only，保管真实差分再绑定正式门 |
| B | 原58207文件git ls-tree为9031132 B，超过两层4MiB cap | 仅两条精确source/compiler ls-tree放至16MiB，读取端同步，其余4MiB不变 |
| C | COMPLETE ZIP路径可能先于CRC/SHA/fsync成功存在 | 以成功回执及匹配archive判断完成，失败件保留，原预算内另名partial capture |
| D | handler不会解除继承signal mask | 固定核SIGALRM/SIGXCPU，90/95 CPU、180秒、2GiB不变，最终save后核wall |

B的16MiB inventory并非已确认超限：原真实清单按控制紧凑编码为15844228 B，需继续核最终实际大小。

原raw8633=8591成功+39Core拒绝+2extent+1alias，typed ACT40、forecast3，总计划8676不变。原字节长度盘点RAW_PANEL10564786 B、INTENTS10564770 B、RETURNS5420509 B均在限额内。它们是保存字节核对，正式执行仍0。

## 准备资源及后续闭合

沿用先前Colab/Kaggle可用性检查，两原Actions运行各自保持唯一身份。另以HeptaRuntime在ai395和desktop各作一次60秒上限的只读工具链探查，均exit0、完整输出、候选构建0。两机都有Rust1.96.0安装，但默认版本与其他工具未达到冻结版本；ai395发现路径缺just/Bazel，desktop的Bazel wrapper版本查询超时。精确工具需显式绑定，不改机器默认配置。私有路径及原回应保存在Library。

这些改动按source freeze→target genesis→route渐进扩展原框架。源冻结后恢复沿同一事务继续；已采用后的新观察不能被旧checkpoint回滚抹去。真实E须从持久lineage推导，每前缀满足5E_s<=12+3s。当前one-edit数值资格不因此扩大为无限编辑。

完整参数变化、正确数值状态、原owner持久采用、不同未来任务收益仍分别验收。固定数值/故障面板不能替代实际采用与全成本独立净收益。
