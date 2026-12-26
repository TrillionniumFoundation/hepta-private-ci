# core v3 最小来源域接线

基线是实际已发布的 c70eaf8d1b795ccf193e55375e78f37223981ebb/source_v2。本次从该固定 Git commit 逐字读取 core、kernel、adjoint，均与保留 v2 packet 7c9f7366f3e4eb05e837008221ac0e709b638a24 相等。旧 v2 及初稿 8c55 均不覆盖。

## 唯一运行逻辑变化

每节点原来的 readout.forward + heads.forward 两个调用，替换为一次 natural400_composed.forward；它内部仍执行一次实际 readout，再执行旧 head 完全相同的 affine/tanh 语句。随后取该实际返回的 readout_tape、head_tape 与 readout.output，沿用所有原 Node 字段、全内容验证、edge/trace/input/owner 绑定及 node/tree seal。

因此消除的是原 readout/head 接受域交集这一附加限制，不是给旧 head 增大 feature tolerance。外部任意 features 不得进入新入口。不做 clipping、质量再归一或状态修补。PROFILE 单独升级为 composed.v3，原 cap52、static15/dynamic16+18d、PRICE1/2000 原字不变。

## 逆链与来源

natural400_adjoint.py 与 natural400_kernel.py 均原字不变。不能简单用 composed.pullback 替换原 adjoint 的两步，因为原 adjoint 在两步之间还合并 actor/kernel 对 boundary features 的 cotangent；本次继续原来的 head pullback、合并三支 feature bar、一次 readout pullback。因此不增加 reverse 调用或重复初态回传。

composed.forward 在返回前检查完整 combined tape。Core 不新增一个重复持有的 combined 字段，仍保留这个实际返回的两张 tape；已有 v2 验证器检查其全部原字、相同 feature、原 owner/state，node seal 绑定两个 tape identity，tree seal 再绑定新 PROFILE 与完整节点。这是内容来源约束，不是秘密认证。

## 静态 clock

actor 的两列 clock 原运算完全不动。补充注释说明：static 保存共同 dynamic-reference clock，不能当静态路径真实余额。当前 C0 系数合同只读取前八个 boundary feature，不消费 clock；未来若系数读取其他列，应新建明确合同，不沿用此说明。

## 仍未执行的范围

这里交付四个核心 Python 与源依赖/差异；未启动21节点、codec、目标评分、训练、FD、旧25/28或Rust/HIA。组合10项的完整候选 blob844c4c35 已完成 AST-only 物化，尚无数值通过结论。Core整体还需要另一个完整冻结的目标/计费/资格源闭包；不能由本接线片宣称自然质量或全网训练成功。
