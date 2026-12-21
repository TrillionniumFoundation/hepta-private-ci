# R4 v2 静态阻断：LP child 仍绑定旧目录

当前作者 DEL a9c750305b5de7c32d6e363a76ac9a4ebc2629e4 的科学启动应暂缓。本记录只指出确定的源码接线错误，没有运行 child、模型、LP 或任何进程。

## 精确位置与调用关系

新 parent e211529fae97d58bf1131a1ef39ee4ef68fa9a07 已将 TASK 改为：
/home/qian-qi/HeptaRuntimeTasks/ndu-full-theta-phase1-video-null-tail-v2

但其固定 child 6b5649ab1c50ed4391d514d2690af17be3db9eb8，44660 B，SHA256 87c11a9890392922f061f584b2b23a6f7bda7c12a85452fdcddcac4bf02c34b0，在 admit 第232行仍为：

```python
root = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-full-theta-phase1-video-null-tail-v1")
```

第234–235行要求 args.input 等于该旧 root/actual_one/lp_request/INPUT.json。新 parent 按其新 TASK 创建和传递 v2 路径，因此该等式必假，不依赖任何模型数值或 solver 行为。第242行的 cfg.task_root、第250行的 source、255行 model 以及263行 output 也共同依赖同一 root。不能只去掉第一条检查。

## 最小修正边界

在新的 v2 科学 child 副本中，仅把这一固定 root 常量改为新 v2 目录，保持准入检查本身、数值算法、strict fraction、半径、LP 选项与资源帽原字不变。随后更新新的 child pin、parent EXPECTED_SOURCE_PINS、INPUT/PROCESS/source closure/stage 相关针及完整最小差分。原 v1 失败和已经冻结的所有对象不能覆盖。

此修复不要求放宽路径准入，也不应通过改父目录回到已失败的 v1 根规避新 namespace。

## focused 回归仍独立有效

focused DEL c57d7a31c394a0b018ccc0d544e824fddef1b635 明确只载入 child 定义并调用 original_model 和 prepare_lp，不调用 admit/main/runtime_admission。因此原 focused 独立 peer c8c4774d66c85668bc65e5903ca9a931915c9aac 的静态结论没有扩大到这个新科学路径，也不受该新发现推翻。原 6b5649 child 作为回归冻结输入保持不变；新的 namespace 修订另立身份。

本次还检索了新 parent/core/cold 与原 round_context 的同一旧 v1 根字面量；在这些文件中没有发现该字面量。此窄搜索不声称全部路径与运行时状态已由实际执行验证。

T 已将阻断及时通知 ROOT 与 N。当前 v2 未给出独立通过结论，ROOT 是唯一后续准入/执行者。
