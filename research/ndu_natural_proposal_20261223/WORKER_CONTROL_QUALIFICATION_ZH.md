# Worker 控制与原件保全的标准库资格

此资格补充独立的20项约束/site算术资格。它执行真实 `Store`、`save_checkpoint`、`restored`、`train_candidates` 和 `select_first`，但**模型、数值轨迹、实际生成律、质量与CE数值均为明确替身**。不导入Torch、NumPy、模型生产模块、`proposal_numerics` 或真实 `proposal_training`，不读取自然bank或训练结果。

fixture checkpoint只有8个假字节：一个head标量和一个非head标量。metadata的schema明确是 `mock-control-checkpoint-not-scientific`。真实checkpoint保存/读回与SHA接口仍执行，最终 `api.restore` 是检查这些假字节/layout的替身；本资格不验证827147坐标科学模型的layout、数值梯度或实际优化。这一简化不会绕过worker中的非head字节比较、原文件身份、固定里程碑顺序与真实gate选择。

九个预定case包括两个Store边界检查和七个worker流程。Store检查60000+5536字节的无换行canonical JSON恰好占满site reserve；多1字节拒绝；相同副本不重复计数；修改副本与未分配binary拒绝。另一case先占满256个metadata名额，再验证128个source名额独立可用；第257/129个拒绝，最终化使用单独reserve。

七种worker路径固定为：head8/joint1首通过；head8拒绝、32通过且joint1拒绝、2通过；两head都拒绝而保留baseline；两joint都拒绝而保留warmup；非head字节改变在actual前终止；公开node字节改变在两actual都保留后终止；缺少head里程碑在actual前终止。每个case显式从模拟baseline的1批/8树开始，假actual调用按真实worker流程递增，成功/失败终点必须对应协议规定的批数和树数。

fake numerical module只在 `patch.dict(sys.modules, ...)` 的作用域内出现。记录“完整32步轨迹已返回”和“两步joint轨迹已返回”的事件，真实选择器外再包一层顺序断言：两个实际评分事件都必须位于对应轨迹返回之后、首次选择调用之前。这里验证的是worker依赖关系，不能据此声称32个真实优化步已经执行。

所有完整源字节、假checkpoint、actual摘要、选择记录、Store manifest、预期拒绝和意外失败的完整traceback均保留。Store边界导致拒绝的输入字节也另外保留；被拒绝后的原文件和计数必须不变。全目录最终inventory包含所有实际文件，既有科学源保持原字节。stdout/stderr及真正进程退出状态由外层启动记录保存。

```bash
python -B qualify_worker_control.py \
  --source-manifest-sha256 FROZEN_WORKER_CONTROL_SHA \
  --output /mnt/data/task-owned/new-worker-control-qualification
```

`WORKER_CONTROL_SOURCE_MANIFEST.json` 的 `files` 恰好绑定10份被执行或审阅的源：六个candidate、三个原base模块和原transport `zip_volumes.py`。协议与本说明另有明确SHA，不算作10份Python源。第一次资格的成功或失败原件均不覆盖；它不会自动放行真实Colab科学或改变任何训练阈值。
