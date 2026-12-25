# v4 的控制窗口修订

旧v3源码、228de adapter、旧context及首次失败不改。母档SHA802a46ba71a5a9462a60bfbd876c2df5f2d93d83cef9bcb8cb2938589862dac5，257 payload加manifest。旧证明只属于旧candidate，不移为本轮资格。

资源唯一改动是max_total_wall_ms由600000到1200000，低于已观察正常工具上限86400000。其余科学合同原样；1200s约为原600s窗口两倍，不是精确两倍600.195828s、没有人为等待、也非完成保证。正常admission仍可拒绝。

原科学核、oracle、345 WORKLOAD、builder和8277B executor逐字不变。纯预检增加old_v3拒绝并消除固定-v3字符串替换，计划66+66/20/11。源阶段只AST/compile-without-import；没有预检或科学执行。

待实际科学Git pin产生后，远端adapter必须单独发布最小严格绑定修订，保留原228de逻辑、56状态机测试及一次新I/O。旧I/O和旧proof不能被重标。新fresh345/14计入实际工作；失败/unknown守卫不变。

公开收据不含宿主、账户和私有路径；完整母档在已授权宿主保全，Library当前不可用不会被写成已保存。
