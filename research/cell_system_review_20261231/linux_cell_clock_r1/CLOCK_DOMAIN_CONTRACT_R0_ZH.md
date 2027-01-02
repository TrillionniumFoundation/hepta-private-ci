# Cell时钟域：新起点合同与Linux读取候选

会话日期：2026-12-31，America/New_York。源父固定为f9357e12607725ac29e957b7dc683a20b9009025。此文及四源候选建立真实host时钟读取接面；没有发行迁移采用、worker或续写许可。

## 1. 现有记录能证明什么

原Gaussian HPTAGC01完整checkpoint在offset208保存u64微秒数，但没有保存boot/time namespace/domain记录。CellGaussianHostClockV1只返回now_micros；现有worker使用同一Arc读取启动及完成时间。原HcsnClockIdentityV1则显式包含clock_epoch和owner/model绑定，源码已注明这些绑定不是credential，且新boot/epoch须显式迁移。

把旧clock数值、writer epoch、Arc地址或新计算的非零摘要拼起来，不能恢复历史上没有记录的时钟域。模型世代、观察cursor、owner revision、实际编辑次数E和运行时钟域仍是不同量。

## 2. 缺失域的不可识别性

设两个域的读数为c1(t)=t+b1与c2(t)=t+b2，均满足域内严格单调。若仅观察源读数x和目标读数y，则真实间隔为Δ=(y-x)-(b2-b1)。固定x,y和任意允许的Δ，都可以选择b2-b1使记录相同。因此，单凭两份u64不能识别跨域间隔，不能判断它是否小于一个有限deadline，也不能为连续时间HCSN补出dt。增加与时钟无关的模型世代或owner revision不会改变这个结论。

在同一已绑定域内，偏置相消，可以比较时间差。这个充分条件要求来源真实、语义相同、域在读取期间不变，并由原owner在事件起点持久绑定；相等metadata本身不创造这些前提。

## 3. Linux原语与四源候选

新增独立opt-in feature linux-cell-clock，只启用已有rustix依赖的time模块；host的forbid(unsafe_code)保持。LinuxBoottimeCellClockV1只读CLOCK_BOOTTIME，采用含休眠时间的语义，整纳秒向下取微秒，检查负值、溢出及本对象读数倒退。相同微秒读数保持相同，不通过加一伪造时间进展。

每份64B HPTACB01记录包含boot UUID、持有的time namespace描述符device/inode、monotonic与boottime两组有号秒/无号纳秒offset。样本读取前后分别重查实际完整域；原namespace fd在对象生命周期内保持，读取器检查nsfs，boot/offset入口检查procfs且有64B/4096B边界。

Linux的proc_timens_show_offsets实际取time_ns_for_children。因此本版本还要求当前线程time与time_for_children的真实nsfs身份相同，并在读取offset后再次检查。尚未进入的新子命名空间不能冒充当前线程的时钟域。此限制可能拒绝可额外证明的其他部署，是当前明确支持域，不靠猜测放行。

observe_matching从OS重新观察后比较完整记录。调用者必须从独立保留的owner历史取得expected；该函数不读journal、不验证owner、不发行采用许可。没有公开可调用的clock赋值构造器，未增加namespace/时钟写入、setns、unshare或系统服务。

信任边界仍是实际host OS和受控host代码。这个读取器不声称检测恶意内核、虚拟机快照回滚或特权host伪造，也不把UUID当密码凭证。

## 4. 后续原owner接线

1. 新profile从新Seed起点把真实domain记录与scope、model、原执行、checkpoint及原witness同一持久记录绑定。旧HPTAGC01不自动补域。
2. 相同host域恢复须由真实host重新读取并与原已确认记录匹配，再完成原owner生命周期和pending operation对账。readonly数据恢复与可继续执行分别取得条件。
3. 观察历史与运行deadline分开：历史cursor不因域改变而增加，旧观测时间不重标；新执行预算只在其实际域内计算。
4. 若要支持跨boot/跨host，须单列版本化的epoch-cut记录，保留旧历史域及新运行域。离散Gaussian的数值递推不以墙钟间隔为自变量，可以研究有明确事件语义的切换；连续时间HCSN仍需要真实间隔或另一个完整重初始化合同。当前代码没有实现该epoch-cut，也没有放开UnissuedGenesis。
5. 新clock接面接受后，才与qualified prior原执行、独立selection及新owner一次性采用共同绑定proposal/target。一个真实时钟读数不能补齐另外两项。

## 5. 实际状态

四候选文件、两份完整生产父像；七个Rust测试已编写，涵盖负offset/歧义拒绝、完整UUID、整数边界、域字段区别、普通文件拒绝、真实Linux独立读取及错误expected拒绝。Rust/fmt/native执行0；两项真实Linux测试不应因缺入口而静默skip。

当前工具环境一次实际只读探测在/proc/thread-self/ns/time返回FileNotFoundError。随后只读枚举确认time/time_for_children均未暴露；原失败保存在LOCAL_AVAILABILITY_R0.json。没有据此声称内核必然关闭CONFIG_TIME_NS，也没有回退为进程相对Instant。原GitHub原生作业的clock支持尚待实际检查。本候选未合入生产、未改变旧owner状态。

## 参考原文

- Linux原始实现，proc_timens_show_offsets与timens_for_children_get：https://android.googlesource.com/kernel/common.git/+/4664fb427c8fd0080f40109f5e2b2090a6fb0c84/kernel/time/namespace.c
- Linux time_namespaces手册源：https://kernel.googlesource.com/pub/scm/docs/man-pages/man-pages/+/master/man/man7/time_namespaces.7
- Linux boot_id文档：https://docs.kernel.org/admin-guide/sysctl/kernel.html#random
- Linux nsfs/procfs常量：https://raw.githubusercontent.com/torvalds/linux/master/include/uapi/linux/magic.h
- rustix ClockId与clock_gettime：https://docs.rs/rustix/latest/rustix/time/enum.ClockId.html
- Rust Instant语义：https://doc.rust-lang.org/std/time/struct.Instant.html

当前workspace声明rustix 1.1.4兼容范围；锁定版本及实际构建结果须随正式源码资格读取。这里只使用现有包，不下载或替换当前工具链。
