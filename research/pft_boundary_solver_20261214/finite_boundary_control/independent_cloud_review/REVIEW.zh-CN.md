# finite control：实际 Colab 结果独立读回

2026-12-14。已读取实际 Colab CPU 回收包，未运行原有限模型、未重枚举路径、未重新求 backward 势或控制律，也未导入科学模块。独立 readback.py 的 20 项检查全部通过。

## 来源、生命周期和原字节

官方 collect 回执状态为 COLLECTED，provider terminal state 为 succeeded，compute_succeeded=true，release 为 confirmed。独立核对回执中五份 provider 原产物的 byte/SHA，包括三个指定 artifact 和原 stdout/stderr。

运输 ZIP 为 119,440 bytes，SHA256 9b6c8f987306fbb20a0e4147781a6d43e7e0b1d3008fb55075b2e8b467a3b1e3。其 18 个成员的集合、byte/SHA 以及解压后的逐字节内容全部相符。内层六份冻结源 ZIP 与外层逐文件副本均与原冻结源一致；inner worker 为 2b484ee6…，outer worker 为 5a3702dd…，官方请求也绑定该外层 SHA。

实际云结果 finite_control_results.cloud.json 为 31,119 bytes，SHA256 36757f68b9d137430fada0d651a7d89c60bcab945727ded7f80557ea00c7ad86。

## 科学结果

将两个实际结果中的 execution 和各例 elapsed_seconds 排除后，云结果与已独立审过的本地首次结果**所有科学字段逐对象完全相同**；没有只比较 passed 或挑选若干摘要。此前本地实际读回的文件身份及其绑定的本地结果 SHA 也重新核对。

六例的 Z 仍严格为 17/32、19/64、97/128、23/128、57/64、31/256；记录的 27,810 条网格路径、1,677 个消息包、2,236 条瞬时边和 175 个含零因子包计数一致。原 10 项拒绝、完整耦合反例和共享 rate 反例的保留字段也一致。

因此原先逐 Fraction 核过的终端 tilt、同输入方差关系和另一输入 covariance，以及原 1e-60 log 诊断条件，均绑定这次实际返回字节。这里没有再次执行这些模型来替代云结果；详细数学读回见 sibling finite_control_actual_review_20261214。

## 执行环境与边界

云记录为 Python 3.13.18、mpmath 1.3.0，wall 2.2810735089999525 秒、CPU 2.2160023509999998 秒。本地首次记录为 Python 3.12.16，wall 0.6353294489999826 秒。两者只是此固定小规模资格及环境的耗时，不用于大模型训练或通信性能推断。

这次 Colab 确实执行了科学源，但模型中的 Cell 消息仍在同一进程的虚拟共同 snapshot 上核对；它不是一次真实异步多宿主参数控制。log/entropy 数值仍非机器严格界，所有 strict_machine_bound_claimed=false 都保留。没有修改原资格门限、源、结果，也没有 owner adoption。
