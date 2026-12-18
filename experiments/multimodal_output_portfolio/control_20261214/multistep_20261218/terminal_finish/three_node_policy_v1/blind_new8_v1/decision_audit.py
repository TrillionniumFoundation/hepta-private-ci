"""Independent verification of the already sealed histories; never selects replacement actions."""
from decimal import Decimal

from observations import array_sha


def inspect(records, observations, policy, oracle, tolerance):
    expected = [(row["path_id"],b,eta) for row in observations.index
                for b in (2,4,16) for eta in (0.0,0.125,1.0,2.0)]
    if len(records) != 144:
        raise ValueError("The complete sealed decision grid is required")
    stats, reports = {}, {}
    for record, identity in zip(records,expected,strict=True):
        path,budget,eta0 = identity
        good = (record["path_id"],record["budget"],record["eta0"]) == identity
        context,noise,_ = observations.cohort(path)
        node,spent,stopped,near_ties,errors = 0,0,False,0,[Decimal(0)]
        visited = []
        for row in record["decisions"]:
            good &= not stopped and row["node"] == node and row["remaining"] == budget-spent
            good &= row["prefix_spent"] == spent == 2*node
            good &= row["physical_work_executed_by_replay"] == 0
            visited.append(node)
            state = observations.state(path,node)
            good &= row["state_sha256"] == array_sha(state)
            good &= row["context_sha256"] == array_sha(context)
            good &= row["initial_noise_sha256"] == array_sha(noise)
            if (path,node) not in stats:
                stats[(path,node)] = oracle.stats(state,context,noise)
            values = stats[(path,node)]
            errors.extend(abs(oracle.dec(a)-b) for a,b in zip(row["statistics"],values,strict=True))
            exact_eta = oracle.dec(eta0)*(-Decimal(2).ln()*spent/32).exp()
            errors.append(abs(oracle.dec(row["eta"])-exact_eta))
            if node == 7:
                good &= row["action"] == "finish" and row["scores"] is None
            else:
                weights = policy["head0"] if node == 0 else policy["head1"]
                raw,clipped = oracle.value_scores(values,row["eta"],weights)
                column = (2 if budget-spent>=16 else 1) if node==0 else 1
                feasible = budget-spent >= (4 if node==0 else 14)
                expected_action = "continue" if feasible and clipped[column]>clipped[0] else "finish"
                saved = row["scores"]
                actual_comparison = "continue" if feasible and saved["projected"][column]>saved["projected"][0] else "finish"
                near = (expected_action != row["action"] and
                        abs(clipped[column]-clipped[0]) <= 2*tolerance)
                near_ties += int(near)
                good &= (saved["continue_column"]==column and saved["continue_feasible"]==feasible
                         and actual_comparison==row["action"]
                         and (expected_action==row["action"] or near))
                errors.extend(abs(oracle.dec(a)-b) for a,b in
                              zip(saved["raw"]+saved["projected"],raw+clipped,strict=True))
            increment = 2 if row["action"]=="finish" or node==0 else 12
            good &= row["new_batch_nfe"]==increment and spent+increment<=budget
            spent += increment
            if row["action"]=="finish":
                stopped = True
                good &= record["stop_node"]==node
            else:
                node = 1 if node==0 else 7
                good &= row["next_node"]==node
        exact_terminal = oracle.dec(eta0)*(-Decimal(2).ln()*spent/32).exp()
        errors.append(abs(oracle.dec(record["terminal_eta"])-exact_terminal))
        good &= (stopped and record["stop_node"] in (0,1,7)
                 and spent==2*record["stop_node"]+2==record["counterfactual_batch_nfe"]
                 and record["model_calls"]==0 and record["observation_nodes_read"]==visited)
        reports[identity] = {"passed":bool(good and max(errors)<=tolerance),
                             "max_error":float(max(errors)),"near_ties":near_ties}
    return reports
