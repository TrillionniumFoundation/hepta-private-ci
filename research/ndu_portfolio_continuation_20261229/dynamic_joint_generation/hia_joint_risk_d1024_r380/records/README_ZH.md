# D1024 四原子 HIA 原生风险资格：完整实际原件

本包保存固定源码 34 件、唯一实际运行 28 件原件及执行/来源记录。原生调用仅一次 owner/worker 流程，共 32 次：20 项有效联合风险、10 项 Core 拒绝、2 项 ABI 拒绝；全部原始返回及完整输入/输出 allocation 字节均与冻结合同一致。owner 和 worker 均 exit 0 / passed true，first_error=null，cleanup_errors=[]。

原生核直接接收原始 28 个 u64 字，以同事件的 p、alpha、loss、cost 计算 T/M1/M2/V，再执行 31 段 u64 整数开方并输出原 signed F 的宽 2^-32 外包围。20 个成功返回对应 620 段冻结源码 bit-step；这不是指令追踪。独立 Fraction/stdlib isqrt 比对在 worker20 次、owner保存记录20次，共40次 host isqrt，未输入给原生核，也不计为新增原生调用。后续封包只读取和验证字节，没有再次执行原生、模型、风险或参考算法。

offset1_3_joint_memory 的实际 pointer mod8 是 source=1、destination=3；其他固定布局值亦逐行保留。ABI overlap 返回 4<<32，extent over 返回 1<<32；所有拒绝均保留输入及完整输出原字节。有效零值案例 A=0 正常，非负端点编码没有强制正值。N/V/端点保留为十进制整数字符串，不经 JSON 浮点化。

fixed checkout a2bc7dd6d479ca667098b83bc4c9fcce87e92580 的 287 件源在 owner/worker 前后身份一致，Python/ld 原身份一致，工作树 clean。源码包保持原 SOURCE_ONLY 冻结记录，实际通过状态仅由 actual/ 和本记录表示。旧远端 UNKNOWN 请求未触碰，普通 Git ref 由根节点统一处理。

本结果仅证明固定整数域和冻结菜单的实际本地功能资格，不是已安装 HIA 服务资格、全后端形式化语义证明、全模态模型训练结果、完整最优控制闭合或性能比较。源与实际二进制、Core、链接日志、完整 rows/进程 stdout/stderr 都在包内。科学边界不扩为 16 原子；将来的推广需独立源码与审阅。
