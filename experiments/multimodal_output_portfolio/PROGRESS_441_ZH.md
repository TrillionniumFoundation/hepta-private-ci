# 441：编码旧前缀 ABI 修复通过真实只读集成

记录时间：2026-12-27 00:22:35 UTC；上一研究提交：8fc6244e763113d21e8841114b7e8a694e8d6f90。

## 已完成

本提交保存 V2r4b 完整52源、只读实际原件与两个完整差分。31个 Python 文件中只修改 erp_prior.py；原 vendor30、共享记录器及 Fraction5文件保持原字。旧 scan_log 的七字段 ABI 不变。完整帧文件在扫描前、扫描后及全部类型展开后分别核对字节数/SHA与文件状态，Reader fd 对应同一文件；六个 frame_identity/frame_stat 局部量避免与逐对 hook 字典重名。

实际只读作业 1a2b4d3e203-d253-36958 成功退出0，完整且持久化 stdout257B/stderr0B。全部303帧、212capture、91event、1000内容记录均被消费；212capture完成类型化解码，29旧F32对、118旧具名返回、待补pool的208896B hidden与544B mask、64原公开输入均通过原字检查。旧第30次forward的hook缺口仍为null。

Root逐文件核对完整52源与发布索引，回读10份远端小原件、完整212项类型元数据与源码前后身份；独立核对3520025B ZIP整文件SHA。原执行脚本对200成员逐一完成SHA/CRC/EOF。Root没有把再次分析原件说成新科学计算。PROCESS记录只读wall31.079253347s、CPU10.558540417s、RSS105252KiB，不能据此推断模型耗时。

V2r3科学失败已经保存在440；本提交另保留V2r4只读失败的完整510726B源包、normal、PROCESS、FAILURE及归档身份。该失败由新增临时变量before与原逐对hook字典覆盖引起，不表示原输入发生改变。没有重写旧失败状态或null计数。

## 下一实际执行

冻结合同仍为103个新逻辑阶段：34 processor、34 model forward和35 pooling，其中第一项pool复用旧forward89的hidden。原29对不重算，目标为补全至64对。work/CPU1200秒、hardCPU1230秒、normal1470秒、8GiB内存及各输出上限均不变。本提交发布时尚未启动该科学恢复；发布回读后创建实际commit绑定再启动。

440已发布的generation53源与新的52源成员、vendor/shared字节及PRIOR接口相容，不需要修改生成算法。它仍必须核真实成功的恢复normal、257具名返回、GROUP_CLOSE、源码及完整归档；本次只读成功不能替代恢复成功。之后才进行48联合输出/192硬payload的封存与授权评分。

## 研究范围

可学习8维读出、完整NDU充分商状态与物理预算证明继续并行推进。Dense线性critic完整图资格与保留树的严格实数正增益已有独立证据，但硬输出质量优势、强Direct/静态对照、foundation训练及HIA浮点原生后端仍未闭合。本轮没有创建定时续研，没有将预算或作业存活时长认作20小时连续研究，也没有声称全部原始blocker关闭。
