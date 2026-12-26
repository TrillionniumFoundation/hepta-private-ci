# 已归档 HIA Q32 内核参与真实闭环

状态：冻结候选；尚未运行本次科学计算。

本轮把原生资格核验的固定输入回放推进到实际反馈：两个原始持久 owner 在当前 Q32 状态重新计算梯度，各自量化后进入已经发射、归档的 HIA 整数内核。24轮中真正的原生返回驱动下一状态。另运行独立 scalar-row F64 闭环作为精度对照；不是用旧轨迹替代计算，也不据不同实现的计时宣称速度提升。

原始输入和 source/ELF 的 Git 路径、blob、SHA256 均在 REFERENCES.json。固定 μ=1、γ=.25、设计 L=13/8、α=8/13、2 owner、8×12参数、24步、零初始化，不生成新样本。旧 F64 轨迹只用于一个历史误差诊断。

## 文件与执行顺序

- PROTOCOL.json：被冻结的范围、预算、门槛、计数和失败处理。
- REFERENCES.json：原字节输入、原 owner/Client 源码与已发射 HIA ELF 的身份。
- THEORY_ZH.md：整数无溢出、实际状态界、局部量化误差、条件数学界和有限观察有理包围。
- independent_math.py：显式 scalar-row/math 梯度、完整 bigint oracle、exact-ratio ties-to-even 和有理范数界。独立于 owner NumPy evaluate 和 HIA 商余数算法。
- run_closedloop.py：两个真实持久 owner、当前状态请求、实际 ctypes HIA 调用、独立 F64 闭环、终态与原始证据。
- verify_closedloop.py：不加载 ELF；读取原始证据，逐坐标/逐轮复核并重算梯度与误差包围。
- execute_once.py：只执行一次主运行和保存结果验证，记录解释器启动/子进程墙钟和CPU；超时只终止本次创建的进程组。

root 必须先将这8个文件写入 Git，提供该 commit 和外部 FROZEN.json：

~~~json
{
  "schema": "pft.hia.closed-loop-q32.freeze.v1",
  "git_commit": "<root 冻结后的40位commit>",
  "files": {
    "<PROTOCOL.json 所列每一个 source_files 文件名>": "<该文件的完整SHA256>"
  }
}
~~~

freeze 的文件集合必须和协议完全一致。然后在 root 明确 GO 后，才执行以下形式的命令；尖括号是路径/commit 参数，并非可直接执行的值：

~~~sh
python3 -B <source>/execute_once.py \
  --inputs <原字节inputs目录> \
  --owner-source <原owner_core.py和run.py及PROTOCOL.json目录> \
  --native <原归档merge_q32.native.so> \
  --freeze <FROZEN.json> \
  --go-commit <冻结commit> \
  --out <尚不存在的results_v1目录>
~~~

不调用 prepare_workload.py，不重复发射 ELF，不创建 HIA production adoption，不修改原 source 或原科学输入。外层 durable process 建议总超时300秒，main和verifier各有120秒上限，清理各最多10秒；稳定幂等键防止重复提交。若失败，读取原 job 的状态和产物；不自动重跑。

## 输出与成本

run/ 保留 ARRAYs、调用前后 JSONL、owner请求状态摘要/响应身份、完整逐次FFI计时、NATIVE_ARRAYS先行检查点、普通F64终态梯度、source/input身份和原始manifest。例外会保留部分数组与失败说明；原生崩溃的最后已写调用输入、stdout/stderr和外层退出回执也保留。

INDEPENDENT.json 记录全部验收、零/非零失配数、真实终态重新计算的F64残差、普通NumPy/scalar梯度差异、有理局部缺陷与逐轮q=5/13配对包围。验证器自身也计算梯度，这是真实额外成本，按行和调用计数，不记为免费。

EXECUTION.json 及 run/verify 的 start/finish/stdout/stderr 覆盖整次子进程。FFI计时包含ctypes和CPU计时器读取，完整闭环还包含逐调用日志写入。owner compute、FFI等为嵌套阶段，不与完整CPU/墙钟重复相加。新控制面调用/传输与旧emit/资格回执仍须单独归档；未知总成本不能写为0。

## 解释边界

这个包只测试单host、两个实际数据owner进程、96维凸目标上的 HIA 原生整数合并反馈。梯度仍在主机F64计算；不是全HIA原生训练、真实多机共识或LLM训练。没有模型forward/backward/Torch module调用。

保存anchor概率的精确质量可能不等于1，原p−q场与字面KL梯度的有限表示差异会明确报告并单独界定；原代码和数据保持原样。普通exp/BLAS梯度误差并未区间认证。观察映射超额ρ只保证已保存有限轨迹的代数包围，不证明未来行为或理想映射全局收缩。
