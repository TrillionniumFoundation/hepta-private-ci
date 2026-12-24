# 新物理运行库资格 D3：C2 创建、C3 安装失败、C4 验证分别绑定

## 明确前提与原失败

本包 source-only，保留未执行 D1/D2、C2安装失败和C3实际H1。C3 的 pip 返回0而 RECORD 唯一性检查失败，不能作为整体H0使用。D3只在新的C4 verification-only阶段真实H0、完整持久终态/双EOF、四件原件相接后运行；C4不安装、不改VENV，其完整installed SHA/metadata/原与installed RECORD是新的验证依据。

D3显式固定 C4源MF1532 B/1c2af379…和两个helper新SHA；同时单列C3源MF1213 B/52d065a9…与原H1、pip0/one_wheel_RECORD，以及C2创建源MF1710 B/4a26c41d…/原H0。没有将不同阶段source或exit合并。AUTH字段改为verification_H/verification_files，正常四件为RESULT、MANIFEST、INSTALLED_FILES、RECORD_CHECK；C3旧pip report/requirements的来源在C4固定原件链内。

## 保留的完整物理字节门

完整当前VENV逐SHA并与C4 INSTALLED_FILES/自然metadata相等；全部原12archives、当前安装文件初末完整复核。C4的自然metadata依据已明确是原C3 owned_before_result的venv/投影，目录entries从C4新初始inventory取得，D3不假造C3缺失字段。

原14关键文件、703个原范围标准库/RNG文件规则不变：692系统路径保留，11 RNG成员平移新SITE；原字节SHA保持，新自然inode/nlink/mode/uid/gid/时间另记。系统软链接链按原target核；不制造旧hardlink或继承旧libc10恢复H。

全stdlib的.py/.so集合仍等于703表的系统部分，未知成员/不可读目录拒绝；已安装库完整SHA覆盖全部文件，未以dist-info替全库。D3不声称动态系统库或整个硬件ISA的形式正确性。

## 原9例与54API

epoch_runtime.py与D2/D1逐字相同。完整来源门后才导入NumPy2.3.5/Torch2.14.0+cpu；两个package entry、PCG64/SeedSequence和文件型sys.modules都落固定来源。torch.classes/torch.ops仍用exact type/name/sentinel/三方身份，不把虚拟文件名resolve成cwd路径。

八个预声明F64字做numpy→torch→numpy原字节复制往返：正负0、正负最小subnormal、最小normal、1、最大正负有限值。另一个2×2 CPU F64 linear期望[2.75,5.75]，完整54 API attempted/returned单列，1 synthetic linear/4 MAC；研究模型、AD/LP/reverse为0。固定线程1/1、FE_TONEAREST、grad开启/inference关闭前后核对。有限例不声称任意浮点/模型功能正确。

## 原预算与真实终态

H300/work240/final280、1GiB/CPU100、64MiB/16输出、恢复根4GiB/65536entries保持。Files显式读预约4GiB/131072calls/65536opens；以真实installed/archive/703/source pins算初末剩余界，超帽失败不升限。bootstrap一次10717 B预约单列。导入器内部I/O不冒充显式读账。

C4通用最终化保留全部输入末次SHA、metadata、结果pin、完整输出集合、stdout后截止；D3随后再核原runtime软链接/自然metadata及同一截止。迟到失败仍保存POST_FINAL_RUNTIME_FAILED/H非零，旧RESULT不能替代H终态。权限仍只有新epoch_v3 output写，网络/子进程拒绝；无pip、无安装、无VENV写权限。

## 新身份与后继

新源epoch_review_v3、output epoch_v3、AUTH EPOCH_V3_AUTHORIZATION.json、唯一key尾v3；旧所有目录不写。D3结果以verification_H/verification_files和prior_install_H/prior_install_files分别保存新H0依据与旧H1，source MF同样分列。

后继端点须消费本D3实际五文件、新14/703 profile和完整installed epoch；不能继续用D2/旧C3成功模板。原pure-interior alpha0/24字值资格不代替物理资格。原3seed/512ID/96列/r=1/16/eta5/epsilon1/512/8步first-five-gates和独立robust后诊断不改。最终端点仍需独立source publication、同一10state和prelaunch实际通过。

当前只做精确源码差分、全文回读，未执行C4/D3/导入/54API/H/模型/安装/Git。所有尚未执行的actual字段保持null；Root唯一派发和发布。
