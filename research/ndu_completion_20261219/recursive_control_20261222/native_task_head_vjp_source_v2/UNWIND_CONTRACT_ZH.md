# Head VJP V2：预扣费用与 unwind 前缀

## 固定父件与缺口

父包 ce9ae6c1c029501560c55a8f2c6d726892d28854，
549358 B / SHA256 9990d51a256de288433f8a1c7bf95a2ec471d97a0cc6a62168fc521e37451852。
V1、原13个未执行回归、全部数值证明原字保留。

Root源码审阅确认：原NDU AttemptGuard在unwind时已吸收账户失败，
但charged_work_units/first_error仅在闭包正常返回后写入。
因此外部catch_unwind之后，可观察到真实工作已付而Progress显示0/None。
Neuron Progress也未表达未正常返回。这里记录的是静态确定缺口，
没有把它写成已发生的Rust/数值失败。

## 私有一次尝试状态

两个Progress新增私有in_flight与公开错误变体Unwound。
首次执行先设started=true、in_flight=true，再进入原闭包。
只有闭包正常返回Result才清in_flight，只有Ok才设completed=true。
正常Err仍保存原错误；first_error()优先返回该已存错误，
否则若in_flight未清则返回Unwound。

原独占&mut Progress使安全调用方不能在执行中借同对象检查或修改。
调用退出后保留的in_flight表示未正常返回；没有公开setter或Clone。
后续重用仍在最前返回ReusedAttempt，不调用checkpoint，不清错误/前缀。
生产代码不catch_unwind、不吞panic、不返回伪造Ok。
panic=abort、进程终止或丢失内存的恢复不在此合同内。

## 每次成功返回的precharge立即入报告

保留同一私有EpisodeCounter及initial=counter.spent()。
原三个charge仍为1、131072、原vector reservation，顺序和数值不变。
每次charge成功返回后，下一行立即写
charged_work_units=counter.spent()-initial。

原counter只在全部检查通过后同临界区提交local/global累计，
失败增量不改变两者。counter非Clone且该方法持独占&mut self，
数值callback只checkpoint，没有中间charge；故差值非负且为本次已准入工作。
第二或第三次charge失败时，前次报告已经保存。
predict/trace/reverse或已准入callback中unwind也不会丢最后成功precharge。
原正常返回末尾核写同一总量保留，不新增counter、不退款、不反写账户。

镜像保证以charge成功返回为界。私有counter始终是准入权威；
不能把公开报告当成任意meter内部故障的全部真值。
若另一meter在提交后、返回前自身unwind，后置镜像无法恢复未返回效果。
当前固定counter提交路径只含已核整数赋值、Ok与锁释放；其源码不改，
也不声称已测试任意内部故障。

AttemptGuard完整原字不变。unwind仍交原account.reject，
已有更早账户失败保持首因。它与本次Progress的Unwound各自记录其范围。
原graph digest/primal/native return/tape及部分向量不回滚。
正常错误优先于Unwound，重用错误不覆盖首次失败。

## 数值、预算和权限不变

只改两个生产文件和一个测试文件。其余12候选及8 inherited源原字。
Neuron原numeric闭包逐字不变；interval/nonlinear/trace/reverse原字。
原predict/ABI、参数排列、input/seed域、70733825最大新增结构units、
10MiB逻辑vector帽与原200m账户均不变。
新增状态位和镜像写是原固定入口/metadata内有限bookkeeping；
无新分配、数值循环、predict/replay或账户准入。

仍为最多1次真实predict和1次bitwise replay。
结构费用不是实测CPU或wallclock，SHADOW_ONLY/DENY_ALL不变。
种子仍是条件cotangent声明；assessor/encoder/环境联合law VJP与参数采用
不会因本修复而闭合，task posterior不当环境概率。

## 唯一新回归，尚未执行

checkpoint_unwinds_keep_actual_prefix_and_refuse_reuse使用真实公共
continuous_pullback_v1及真实checkpoint闭包，固定panic_at=[1,2,5]。
第1门在numeric/manifest读取前；第2门在实际predict已保存后；
第5门在首down/GELU tape行之后、首up行之前。

测试外层catch_unwind检查原panic payload、调用次数、Unwound、
started/未completed、各阶段binding/input/native/tape前缀、
未完成的cotangent向量、权重不变、重用不再调用checkpoint。
它不手工改私有状态，原13测试完整保留，作者回归总数14，actual=null。
原Neuron Cargo已列pretty_assertions dev-dependency，无新依赖。

NDU公共入口没有注入callback。不新增生产测试孔、不假称NDU已作
caught-unwind测试。其即时镜像/原guard/同counter由源码和exact diff核对；
原3个NDU回归仍覆盖完成、binding失败、未完成/取消/不足预算，
后续必须真实运行正常门才能取得执行资格。

## 重建与正常门

包含3份完整before/after、V1_TO_V2.patch、15源freeze及23文件overlay索引；
其余源按固定ce9ae member取得。原包和原失败诊断均保留。
源码不写普通refs，不碰52目录/target，无H/编译/formatter/模型或数值入口。

Root接合准确父件后，正常门至少包括codex-hepta-neuron和codex-hepta-ndu；
若真实组合修改Bellman亦按范围加入。沿TEST→FIX→FMT→CAPTURE，
fix/fmt后不复测。本包只是源，不是已绑定的process请求或执行授权替身。
