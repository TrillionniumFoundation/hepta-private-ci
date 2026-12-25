"""Transparent Work observation only; original arithmetic and caps are inherited unchanged."""
def snapshot(work_instances, owner_first_error):
    result = []
    for item in work_instances:
        row = {k: v for k, v in item.items() if k != "object"}
        if item["construction_returned"]:
            obj = item["object"]
            row["counts"] = obj.report() if item["family"] == "column_exporter" else dict(obj.counts)
        row["primitive_in_flight"] = {name: count["attempted"] - count["returned"] - count["failed"]
                                     for name, count in row["primitive_calls"].items()}
        row["owner_interruption"] = (owner_first_error if any(row["primitive_in_flight"].values()) else None)
        result.append(row)
    return result
def observe(work_instances, module, family, caps, require, failure, case_name):
    parent = module.Work
    class RecordedWork(parent):
        def __init__(self, *args, **kwargs):
            require(sum(x["family"] == family for x in work_instances) < caps[family],
                    "declared_Work_instance_cap")
            row = {"family": family, "construction_attempted": True, "construction_returned": False,
                   "first_error": None, "primitive_calls": {}, "check_failures": 0, "object": self,
                   "case_name": case_name()}
            work_instances.append(row)
            self._owner_observation = row
            try:
                super().__init__(*args, **kwargs)
            except BaseException as error:
                row["first_error"] = failure(error)
                raise
            row["construction_returned"] = True
    def observed_method(name, original):
        def call(obj, *args, **kwargs):
            row = obj._owner_observation
            count = row["primitive_calls"].setdefault(name, {"attempted": 0, "returned": 0, "failed": 0})
            count["attempted"] += 1
            try:
                value = original(obj, *args, **kwargs)
            except BaseException as error:
                count["failed"] += 1
                if row["first_error"] is None:
                    row["first_error"] = failure(error)
                raise
            count["returned"] += 1
            return value
        return call
    for name in (("q", "add", "mul") if family == "column_exporter" else ("q", "op")):
        setattr(RecordedWork, name, observed_method(name, getattr(parent, name)))
    if family != "column_exporter":
        def checked(obj):
            try:
                return parent.check(obj)
            except BaseException as error:
                row = obj._owner_observation
                row["check_failures"] += 1
                if row["first_error"] is None:
                    row["first_error"] = failure(error)
                raise
        RecordedWork.check = checked
    module.Work = RecordedWork
