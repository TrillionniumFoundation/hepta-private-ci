# HCSN 七逻辑 owner 实际入口与来源契约 V1

本包只研究固定金融解析图的条件收缩。它不识别历史大模型权重，不证明一般端点反演可识别，也没有物理多节点实验。目前仅源码与协议准备。主线程先全文审阅，再批准一次8组stub资格；资格通过并完成实际入口审阅后，才能准备和调度一个新的正常HeptaRuntime Colab任务。

## 1. 唯一数值对象

六个原件来自 TrillionniumFoundation/hepta-private-ci 的提交 020b83f3208b06d1413e1da5642c6003ea6dd35f，由 FIXED_DEPENDENCIES_V1.json 绑定：TARGETS_ORIGINAL.json、DESIGN、centered.py、interval_ad.py、model.py 和旧 centered RESULTS。目标文件完整字节会做来源哈希，只选择 clean_d2 的七个原始有限十进制。没有 TRUTHS 读取、新目标生成或旧五目标面板重算。

原中心、七个尺度、m=1、coupon=6.39、七个观察顺序及全部49个非零A项不变。e-87量级的非零项也按精确十进制转Fraction，不能阈值截去。顺序为 (80,F)、(90,F)、(100,Call)、(150,Call)、(80,G)、(80,Call)、(100,F)。

q=3/10 依赖旧 whole-box 结果与 RAW_Q_AUDIT_V1.json 的显示舍入假设。原显示端点加精确1e-70 guard后仍小于3/10；这接受既有mpmath1.3.0格式化规则及来源审阅，不等于形式证明整个数值库。实际点值则直接解码 _mpi_ 二进制元组，不再从显示字符串取端点。两者作用不同。

## 2. 固定数值与调度

PROTOCOL_V1.json 必须与 run_contract.protocol_contract 的完整字段和值相等。

- z0=0，闭盒 ||z||∞≤1e-5，q=3/10，每坐标总误差ε=1e-14。
- 七owner；事件k写k mod7；坐标j读取max(0,k−((k+j) mod7))的全局状态版本。B=7、τ=6、L=13。
- 恒等项来自混合输入的旧owner坐标。固定2^-48最近偶数网格；总误差门覆盖整个T_i区间和实际存储值。
- 中心变换残差≤5e-6；E0=1/140000；每轮E←0.3E+1e-14，每轮仅一次完整当前快照诊断。
- 最多130坐标事件、10轮末诊断、1中心观察，point_observer硬上限141。旧草案160余量不用；无额外启动点、whole-point cache、重试或调精度。
- 主目标为后验标准化根距离≤1e-10。预算到达仍未通过，保留budget_exhausted，不称目标成功。

历史Hessian与A设计的成本另有来源，本次不重跑，也不称免费。0 autograd调用不代表算法的全部依据无导数。每个单行更新仍需全局原图的七个观察。新1e-10和旧同步容差不同，不能以wall比值宣称等精度速度优势。

## 3. 精确适配与实际方法计数

exact_endpoint_codec.py 将 (sign,mantissa,exponent,bitcount) 直接转换为Fraction。有限非零mantissa须为规范奇数且bitcount相符；零仅(0,0,0,0)。非有限特殊元组、反序区间、超过8192位的结果拒绝。输入必须是盒内七元dyadic网格点，精确十进制编码用整数运算，并验证Fraction(text)==原值；无float或Decimal环境精度。

真实加载推迟至所有来源和资格检查通过后。只加载已绑定centered及它的interval_ad/model依赖；不调用旧evaluate/Hessian/target-solver，不导入NumPy。实际mpmath版本必须恰为1.3.0，iv.dps固定80；缺失或不同则失败，入口不安装或换库。

ObservedPoint在可信串行同进程范围临时装入原ClosedHX的透明子类。原方法执行原公式，文件字节不变。构造器、equity、first_hit的attempt/completed与成本即时附着；正常返回必须看到1构造器、4方法对和7选定区间。失败只保留真实已知前缀，不推断已完成四个cache block。finally恢复class；次级记录/恢复错误不盖过主异常。

这不是恶意Python代码的安全沙箱。假设受审同进程代码串行运行，没有外部线程强改内存。原source的预后哈希及create-only输出承担来源审计用途。

## 4. 冻结、资格和云入口

SOURCE_FREEZE_V1.json 绑定核心、适配、CLI、wrapper、模板、builder、协议和原始来源。core已批准的journal补丁为 abc525457126f96fd618fbb48b5260f5e00ddd3d06d67840ada3c09d7f2f76ac；旧a9e9543b原件保留。原cleanup仍为68fb08f90bb11ba305aaaa8fdbe5a97405c7e351a927f03cb706cb5b55dcf8c2。

实际附加准入证据是STUB_CONTROLS.json、STUB_OPERATOR_RECEIPT.json和主线程明确root review。builder检查同一freeze的8/8、known terminal及0真实图资格工作，再生成ACTUAL_AUTHORIZATION_V1.json，绑定三份证据和唯一request_id。它表达主线程审阅后的单次调度决定，不是密码学签名或外部认证系统。

build_hcsn_bundle.py只封装源码与已有结果，不发plan/execute，不运行科学代码。生成HCSN_FROZEN_SOURCE.zip与hcsn_colab_once.py。正常入口为：

```text
python -I -B hcsn_colab_once.py
```

必须经主线程的正常HeptaRuntime资源契约调度，另留外部权威provider receipt。不能从本包字段推断已经在Colab跑过，也不能对未知终态自动重派。

Colab executable source硬上限是262144 B。builder会先记录生成.py的真实bytes/SHA，再检查这个门；generic 2 MiB归档上限不能代替它。归档至多64文件、压缩≤2 MiB、展开≤8 MiB；真实生成的可执行源码限制更严格。归档拒绝路径逃逸、重复、加密、symlink、NPZ、TRUTHS文件。

实际子进程单CPU、512MiB地址空间、CPU210/211秒、wall240秒；core内部wall180秒。单文件8MiB、收集工件加receipt共24MiB。预算在运行前冻结，超限只记录失败。source读取均有cap+1；旧冻结模块内部loader及Python导入仍按原字节运行，不额外改写它们。

## 5. 工件与费用边界

实际child写HCSN_PUBLIC_RESULTS.json、CORE_TRAJECTORY.json、OBSERVER_TRACE.json、HCSN_JOURNAL.jsonl、HCSN_COST.json。父封装收集两个child日志和BUNDLE_EXECUTION.json，验证预后源身份与所声明侧工件SHA。known exit0、无wall超限、全部工件及来源完整、后验目标通过才可标goal_success。

core的Arithmetic counts仅覆盖显式API，不是所有Python/JSON/哈希/整数规范化操作。core body cost含oracle和journal，排除导入、外层绑定、最终工件；完整child wait4涵盖后者。父进程解包、哈希、读取费用分开记录。instrumented file_io只涵盖显式封装读取，旧loader和数值库导入I/O不逐字节追踪，不宣称全物理I/O流量。

逻辑编码分七份初始context profile、query、reply、commit。profile含源码摘要，不是七份源码归档；query/reply实际编码再解析，commit只编码保存。没有真实网络、传输时延或多进程并行测量，不能将其作为多运营商通信或训练收益。

保留所有失败前缀，未知完整CPU/RSS为null。输出目录不覆盖；新修订或补跑要保留原版本和独立身份。本包只准备一个有界新轨迹，不自动增加后续实验。

