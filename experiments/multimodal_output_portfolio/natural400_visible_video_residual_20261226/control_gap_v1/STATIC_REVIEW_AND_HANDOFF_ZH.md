# 本片静态交接的范围

本片含两个新可调用模块：`prefix_output_control.py` 和 `retained_dominance.py`。前者把已发表的 actor24 / learned readout / Walsh 初态 / 原 QVI / 原硬 codec 接成只走一条历史的 N=1 输出；后者只处理外部已准入的有限 Fraction 表。这里没有命令行科学执行器、数据读取器、目标释放器、训练步骤或新计费权限。

活动依赖闭包由13个已发表数值模块、1个原GenV3修复模块和5个实际已资格group模块构成，全部逐字复制。另保留5个GenV3原源码作为审读上下文，不把它们导入新候选。所有来源、长度、SHA、原SOURCE_AFTER匹配列在SOURCE_PINS。新目录不会修改原工作树、原source、原科学输出或任何ref。

静态工作只允许逐字身份、AST、compile、import依赖解析和声明检查。没有导入候选、初始化NumPy模型、调用算术helper、执行qualification、构造新observed数据或打开目标。文稿中的实际数来自原GenV3公开标量和此前只读审计。

源级审读时发现并在首次冻结前修正一个明确ABI细节：`q.State.arrays()`给四个数组，而`readout.StateWords.arrays()`给四个(name,array)对。新代码比较这两个对象时明确按boundary/active/age/escape四属性逐字比较，不把两个arrays ABI混用。这个修改没有发生任何模型执行，也没有改旧模块。

## 实际接入前的最小验证问题

1. 同一N=1参考下，使用预先封存的CDF桶内draw，使真实controller决定合法停止历史，比较实际state/actor/terminalhead/硬payload。接口不能接受path来绕过policy。N2参考的字不能直接替代N1舍入核对。
2. 对直接修复，核新三head片段与原四head片段的前三个返回相同，证明/检查被覆盖的video head不会改变硬输出；计数分别保留。禁止把未执行的第四head算成实际成本。
3. 如果要引用actor72硬缓存，必须等唯一G producer真实退出、全归档/typed/硬评分接受之后；本模块不创建第二个G。当前没有这个实际success pin。
4. 对所有新返回先保全再断言；finalizer须显式将recorded、durable、完整typed和硬bytes收敛后，才由另审的target gate开放评分。不能把本函数返回当作完整科学成功。

上述是接口剩余风险说明，不是新增已获授权的资格矩阵。任何后续运行必须单独冻结来源、样本、有限工作、实际资源和费用合同。原GenV3及所有旧资格完全保持。

## 费用与数据限制

新prefix不会把静态15或动态16+18d自动套作已测新费用。新增初态/readout/actor残差和直接跳过head的工作必须真实计量。参考质量惩罚可以单独声明，但不能冒称CPU、时延或硬件价。

受控变换方案刻意只是一份后续独立version提案。它沿固定16个已暴露context保留全部结果；合成video真值不是自然视频，也不是IID留出。其变化的public video必须重新编码，不能用旧embedding冒充同一输入。原target不进入生成端。

后续最高收益的决定点仍是唯一hard21 producer的完整返回：如果昂贵所有终端都被同owner根静态净值支配，禁止用更多actor步数掩盖没有正收益路径的事实。若有净值改善但可见状态不能辨别，问题是表示/信息；若可辨别而controller未选对，才是路由学习问题。
