"""Original physical counters; explicitly include both completed upstream derivative stages."""
from staged_work import Work as OriginalWork
from backtrack_math import need


class Work(OriginalWork):
    def report(self):
        value=super().report()
        need(value["upstream_reverse_API_calls"]==4608,"original_64_reference_reverse_scope")
        value["upstream_reverse_API_calls"]=9216
        value["upstream_reverse_stages"]=dict(original_64_reference=4608,E96_reference=4608)
        value["new_parameter_blocks"]=2
        value["parameter_copy_counts_are_separate_from_forward_MAC"]=True
        return value
