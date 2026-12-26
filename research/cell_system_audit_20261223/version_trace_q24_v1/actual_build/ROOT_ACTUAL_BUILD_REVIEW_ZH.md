# 八槽版本迹：实际构建及有限栈/ABI门

唯一普通Colab execute `1a2a6548fdf-d253-182b4`与collect `1a2a657b730-d253-18311`均权威exit0；13输出完整，提供者已确认release。实际1次编译器f0、0次应用f0。原17科学源与254编译器源前后相同。实际对象79,656 B、库90,984 B；两者79,073 B .text逐字节相同。编译器u64返回与应用u32 ABI分列。

root完整读取实际build、compiler stdout、包装/终态/两attestation、normal execute/collect、frame checker源及独立peer全文。15,498条指令覆盖text，七个frame为64/15456/12720/9072/4576/2480/928 B，28个直接调用无递归。最大wrapper→Core→state→slot路径 **29,232 B**，相对f0进入后为29,224 B；仅生成库增量，不含Python/ctypes、宿主已有栈或信号帧。16字节调用对齐、callee-saved寄存器、内部完整参数/结果区间及104个输出word-store通过有限静审。宿主仍须提供有效不重叠活指针；1,305个ud2不能当成已通过的正常零写拒绝。该结果不替代原220+6资格。

8个part按000–007连接为3,113,844 B gzip，SHA256 9d12408c3b937f0b24ba1bf6b8f90ce77abeaa7de8a4fdacf37424812b01ae67，共323原成员/10,594,250逻辑B。另39,361 B命令审阅包包含58成员、9个明确h任务全部5份原命令文件及GO/plan/frame/peer；首次plan reserved-name失败和inspect BUSY均保留。没有重打原323成员包或补跑构建。

外包装至archive为3,636,187,281 ns；archive前1,981,610,030 ns和编译器native178,445,160 ns为嵌套区间，不相加。独立进程CPU/RSS分列，不合成同时树峰值。实际继承CPU600 profile的AS16GiB/FSIZE4MiB/CPU550–560s/单核nice15；编译器内部收紧AS256MiB/CPU10s/STACK8MiB。最终单样本门与provider权威终态均保留，末写退出不由早期时间样本推断。

本提交闭合实际机器码构建与有限栈/ABI核查；应用资格尚待唯一冻结执行，没有学习收益或RSI声明。
