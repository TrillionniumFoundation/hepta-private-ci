# Root：854 行真实隐藏表示捕获静态审阅

完整读取协议、方法、worker、launcher、passive capture、数值 profile、定义提取器、存储 codec、common/limits 与原存储源。本次静审没有执行数值实验。

同意按冻结协议 `de4da82212ad2ec16653598b3a0cffa1c267700d8be1b5e3645321fa0bf11de5` 执行唯一一次捕获。worker SHA 为 `1df820bd1336daa002afba42b7fd9e625e758e8485b7105735a53be28be0b465`，launcher 为 `0cedb9ba30709f4febfafd95d16501e7b5b7a89ccf36e501a7b2824bb9487817`，21 成员 ZIP 为 `c07339fbfda41bf1c626b44320fa903e7ffe4e513a835d2d0283e56ac4458c2d`。远端 argv 必须绑定该 launcher 字节，使用原 venv、isolated 与 no-bytecode 设置。

1. selector 的原协议、输入、结果、执行回执和世界顺序绑定，854 行没有重新选择。旧 1,387 行按原 NPZ/preflight 复用。
2. tanh 代理保留并返回同一 ndarray，复制发生在 predict 返回后。每行一次真实 predict、五项已有输出逐 F64 word 比较，旧 BP4 first-legal 动作另核。不存在旧 H49 的逐位对照，不能声称有。
3. 原源码、完整 BP4、物理模板、Python/NumPy/SciPy、数值库图像、单线程配置、FE_TONEAREST 和 0–47 affinity 检查。保留原 affinity 不是一个物理核的声明，CPU 总硬限仍为 30 秒。
4. 每世界及时保存实际捕获，全部通过后先冻结 capture，再合并和别名诊断。最终输入和数值身份复核保留。
5. 别名键为 H49、mask、固定 q0/q4/q5 原字节。冲突仅证明固定标签在相同共享输入语义下不能同时实现；无冲突不证明线性、范数、F32 或全局目标可行。不同 signed-zero 字节不合并，无冲突结论限于定义的字节键。
6. H 原始网格幂不低于 -873 是有限 F32 系数乘积落在正常 F64 网格的充分条件，不能替代未来候选数值资格。
7. create-only 根、唯一幂等请求、单进程硬限、60 秒 wall 均保持。未知启动核对原身份，差异/资源失败/部分输出保留，不自动重跑或放宽容差。

本次只捕获与诊断，0 DP、optimizer、backward、HIA native、新世界和权重候选。共享 Q147 求解、原 Actor/原生数值验证与模型质量验收仍需后续独立合同。
