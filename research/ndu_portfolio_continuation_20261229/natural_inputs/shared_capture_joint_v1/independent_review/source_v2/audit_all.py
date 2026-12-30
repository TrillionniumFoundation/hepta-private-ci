"""Single bounded public consistency audit; no scientific code is imported."""
from audit_support import Audit, exception_record
from audit_public import public_checks
from audit_archive import archive_checks

def main():
    audit=Audit();summary=None;error=None
    try:
        q,run=public_checks(audit)
        artifacts=archive_checks(audit,q,run)
        summary={"physical":{"paths":3,"dense_macs":7518720,"neural_calls":30,"events":1428,"logical_output_bytes":156864},
            "owner":{"normal_operations":20,"crash_operations":7,"resume_additional_operations":13,
                "epochs":{r["process_id"]:r["epoch"] for r in q["resumed"]["restored_frontiers"]}},
            "crash":{"exit_code":q["crash"]["exit_code"],"before_bridge_return":not q["crash"]["bridge_returned"],
                "parent_pid":q["parent_pid"],"crash_pid":q["crash"]["pid"],"resume_pid":q["resumed"]["pid"]},
            "rejections":20,"reported_bitwise_payloads":q["model_payloads_bitwise_equal"],
            "semantic_controller_public_equal":q["normal"]["controller"]==q["resumed"]["controller"],
            "controller_raw_byte_equality_claim":False,"reclaimed_serialized_outbox_bytes":18578,
            "raw_model_loader_calls_fresh":q["resumed"]["raw_attempts"],"descriptive_only":q["normal"]["descriptive_only"],
            "scope":{"common_capture_derived_views":True,"four_modal_common_semantics":False,
                "future_video_scored":False,"new_training":False,"ndu_optimization":False,
                "external_delivery_acknowledged":False},"artifacts":artifacts}
    except BaseException as exc:
        error=exception_record(exc)
    passed=audit.save(error,summary)
    raise SystemExit(0 if passed else 1)

if __name__=="__main__":
    main()
