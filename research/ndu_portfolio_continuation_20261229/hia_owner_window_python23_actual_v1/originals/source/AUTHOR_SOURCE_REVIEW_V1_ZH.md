# HIA 原 owner 窗口修复：作者源码交付
状态 SOURCE_ONLY；本报告不是独立peer或执行通过。

## 已实现
在固定 Hepta f9d9ed74298cf323c15df3371d5f89642c371c27 与 Runtime 9af04654e504c6b8a7887eff1b2e27c5378aa547 上交付七份生产原文。
新增 window187行、progress223行；其余五份仅按完整before/after补丁修改。
provider 使用显式管理员 Linux 单一枚举；未选择时字段省略、旧argv与普通workload域不自动加门。
原执行主机 supervisor 在原 Popen 前计算保守 CLOCK_MONOTONIC 截止；原 owner 定时器位置不动。
原context墙钟、native claim和runner相对预算仍在；绝对cap只取更早者。
child继承最终min，intent pipe写回后再核同一cap；不是实时调度原子保证。
一个原stderr账预留所有entry intent/return，最大6000槽/448KiB；失败不退款、不启动替代job。
三个完成的final artifact引用可先保留，再由相同截止拒绝晚成功。
primary优先，cleanup/retention失败仅作为有限secondary；不可捕获终止仍由原owner原件约束。

## 直接闭合的审阅项
R1：旧preview会对普通路径隐式加flag并可能覆盖Mac；最终enum+Linux和selected-owner排除闭合此问题。
R2：旧child cap比原native预算更宽；最终runner min→同账cap→child一致，原native claim读now在新增I/O之后。
作者补充：wall末门的monotonic采样在wall读取之后；intent写后截止门保留未返回前缀。
progress普通源码相应计入cap行的真实预留字节，未假定该行免费。
原worker与preview逐字相同；jobs补上未选flag时不改原env的次序门，全部preview原件仍完整保留。

## 未执行及未闭合
五个普通测试文件27方法只写源；没有AST/import/fixture/test/VM/native/provider/部署/ref。
mock Popen只验证错误接缝，不伪装真实HIA或进程终止。
原START_CODE SHA改变为0bd9197b3ebf185364b42fe4c84f7c0b1685caf865ff3c38fb57539fd5828f52。
旧current retirement pin及历史资格均未改；新source将拒绝旧qualified-closure门，须原资格流程联合重验。
Hepta worker/backend source inventory也需新安装绑定，当前没有任何实际owner配置改变。
原serial2超时结果与所有费用保留；实际VM/native次数仍UNKNOWN，本源码不能归因旧安装版本。

## 原件与元数据
原五文件before、完整七生产after、五普通源、十二补丁、preview完整七件及六组精确delta均保留。
依赖包括原55ac17…budget透传、store/contract/observer/config及原retirement九源输入。
所有patch只做文本重建核对，不做AST或动态求值。
本包从已冻结Git恢复临时缓存，不重跑任何实验；全部当前source原字在恢复前后相同。
ROOT应独立核对最终包并决定下一资格步骤；本作者记录不替代该接受。
