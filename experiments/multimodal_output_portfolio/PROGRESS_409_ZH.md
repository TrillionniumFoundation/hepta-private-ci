# 进展409：原生完整导数、真实窗口返回与HEAD方法修复

前序提交：`1ac251d50a278a1ae10df40a95e1f77a715d830a`。

## 本次实现与数值证据

新增原生有限条件律 JVP/VJP，复用同一加权primal与Cholesky因子，完整处理raw weight、状态increment、continuation、费用、mean、stored covariance、raw B和Z。RatePerSecond的双侧换算明确，返回保持DENY_ALL。

主审完整核对4个正式源文件、57成员源码闭包、33个既有依赖绑定和10个新测试。实际offline编译exit0，10新测试exit0，原25项只被筛除。59个完整API返回包含47成功与12预期拒绝；37个固定数值比较最大差3.219646771412954e-15，未修改原2e-12判据。

两次外围normal均保留FAILED：首次compile cwd错误，未进入rustc；修正后的第二次编译与测试成功，但日志parser未处理nextest序号，之后失败。根直接核完整65457B stderr及实际REQUEST/RETURN，不把外围失败改名为成功，也没有重跑数值。后续source-after57项相同。实际C0/全局训练图连接仍待完成。

## 真实媒体窗口

V2同一P25_05窗口已完整返回：9新GET、0重试、8558872新字节，加上旧3866624B，12完整块共12425496B；2容器/8codec全部返回。原normal仍FAILED：运行后出现3个原环境清单未列出的系统ELF，原已知映射字节没有变化。完整729成员原ZIP由冻结outer逐SHA/CRC/EOF核验。根读取16个完整元数据原件及完整文件清单，未转移全部私有原字节。

下一步以新producer只读验收已保存窗口，显式绑定这3库，并修正原未执行validator把请求Range误写成空格的单处问题。不会重下载/重解码，也不宣称原V2通过。

## 模型官方HEAD

v1真实只收到官方302；标准库构造重定向Request时未保留HEAD，旧检查在任何第二请求之前拒绝，GET和重试均0。这是本地兼容问题，不是新的403或200准入。v2仅增加显式HEAD方法赋值，原host/path/强ETag/长度、期限和隐私门保持；9源完整主审，待本次发布后执行。

## 研究与HIA

新增《IMPLEMENTATION_AND_HIA_ZH.md》将条件事件概率、策略概率、资源份额分开，说明encoder初值、NDU/HJB与有限训练链怎样接线。读取Hepta固定源的16类型/54指令catalog与NDU bridges后，HIA适合控制/预算/资源合同；当前Rust数值接口不能称为全HIA浮点训练栈。

完整模型、其余15窗口、64新encoder forwards、三个冻结生成方案、真实质量收益及共享神经策略全局最优仍开放。无定时续研任务、无长运行预算冒充研究时长。
