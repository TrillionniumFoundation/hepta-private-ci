"""Strict parsing of complete scientific receipts; malformed costs stay unknown."""


def inspect_result(value, protocol):
    if type(value) is not dict:
        raise ValueError("RESULT must be a JSON object")
    completed, exit_code, counts = (value.get(k) for k in ("scientific_completed","exit_code","counts"))
    if type(completed) is not bool or type(exit_code) is not int:
        raise ValueError("RESULT requires boolean completion and non-boolean integer exit code")
    if type(counts) is not dict or any(type(k) is not str or type(v) is not int or v < 0 for k,v in counts.items()):
        raise ValueError("RESULT counts must map string names to nonnegative non-boolean integers")
    unmatched=[]
    for name,started in counts.items():
        if name.endswith("_started"):
            completion=name[:-8]+"_completed"
            if counts.get(completion)!=started:
                unmatched.append(dict(started=name,started_value=started,
                                      completed=completion,completed_value=counts.get(completion)))
    complete = completed and exit_code == 0
    if complete:
        required={"endpoint_analysis_started":1,"endpoint_analysis_completed":1,
                  "shared_problem_load_started":1,"shared_problem_load_completed":1,
                  "original_active_rows_started":protocol["original_active_rows"],
                  "original_active_rows_completed":protocol["original_active_rows"],
                  "exact_constraint_dot_products":protocol["maximum_constraint_dot_products"]}
        if any(counts.get(name)!=expected for name,expected in required.items()):
            raise ValueError("complete RESULT missing frozen endpoint work coverage")
    return complete,unmatched
