# Restart family V1 固定资格协议

状态 SOURCE_ONLY。作者只做文本构造、人工审查、文件字节/身份检查；Rust/候选/参考/数值/原生/provider执行均为0。

## 1. 集成前置

目标 package：codex-hepta-bellman-operator；源码目录：codex-rs/hepta-bellman-operator/src。
四个新.rs按同名接入，exports片段仅追加。六个旧.rs依赖必须与本包basis精确一致；既有统计与漂移ledger源码不能为新包临时修改。

主仓AGENTS要求just fmt与just test。Runtime拥有格式化/编译/执行权限；作者本轮不执行它们。格式化若改变源码字节，必须保留原冻结源、记录具体差异并重新绑定实际资格源码。Cargo.toml未新增依赖，lib.rs不得覆盖并发修改。

主仓读取到的justfile将test交给scripts/run-nextest.py。期望只选当前package内 research_restart_family::tests:: 名称下的14项；其中7项位于 ::boundaries:: 子模块。真正的具体命令、当前runner版本、编译目标、磁盘配额、终止回执和回收协议须由Runtime在实际运行冻结前读回确定，本包不冒称它们已完成。

旧 count 六项、time-uniform 八项、drift ledger 十二项测试可能因cfg(test)被编译到二进制，但本轮过滤不得执行它们。已知UNKNOWN执行不得因集成本版而重放。

## 2. 固定案例与调用图

必须执行的14项名称、入口/内部helper预期调用和返回路径列于QUALIFICATION_PLAN_V1.json。固定为95次新公开入口：new25、advance32、restart23、radius15；预期39返回、56拒绝。另有10次私有allocation直接边界调用。

全部计划路径内旧budget helper为19次：16个true、1个false、2个error；time-uniform为5次：Statistical3、NoSamples1、Singleton1，二分步骤合计17。旧fixed-n半径与旧ledger三个入口均0次。

新allocation函数合计239次，含229次入口内部调用和10次直接边界调用；预期231返回、8拒绝。失败restart的临时额度计算属于调用工作，但没有启用新段或修改已分配额。

这些数字来自冻结源码调用图与人工锚点。真正执行必须保存完整测试/编译命令、退出码、stdout/stderr、枚举测试名称与源文件身份；不得只用计划表填充“实际执行计数”。若缺少足以核验调用路径的原件，相关实际计数字段保留unknown。

本批没有benchmark、参数扫描、随机重试、自动扩增案例或附带训练。新代码失败先保留原错误和状态；修正必须新版本、独立审查后再安排明确资格运行。

## 3. 返回与失败证据

验收需覆盖完整旧段保留、预算不退回、全表漂移、scope/版本/时钟、档案和指数耗尽、样本边界、精确半径锚点和coarse Statistical=1。资格通过后只支持该有限Rust接口的已冻结案例，不改变自然校准、物理漂移或执行权限字段。

任何编译/断言/终止/收回失败都保留原件；早期某测试PASS不能覆盖最后的非零退出或未知终止。原始输出容量、磁盘可用量、所有子进程终止和归档完成需在Runtime正式RUN合同中明确。没有这些材料就不将状态改成已实际通过。

## 4. 固定边界与尚未实现的部分

新族是从0计数开始的独立预留；已花整份alpha的旧历史不可迁入。本版拒绝旧段标签，不实现missing-label修正、恢复导入、全局CAS、实际费用、NDU策略求解或自然多模态数据校准。

archive最多128条且永不释放；这是一条声明清楚的有限执行前缀。外部试图另开族必须另有未分配全局预算，不能宣称已经证明无限持续训练。

所有输出执行权限为DenyAll、物理费用为None；本冻结包不赋予Git refs、Colab、Kaggle、HIA、模型或任何外部调用权限。
