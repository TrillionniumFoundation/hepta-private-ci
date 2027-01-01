"""Actual durable Tensor readout and acknowledgment; no inference for replay."""
from pathlib import Path
import torch
from state_codec import tree_digest
from shared_capture_conditional_data_v1.trace_files import Emissions
from .q_io import canonical,identity,write

def slot_one_copy(session,meter,directory):
    value=session.value()
    mode=session.mode if value is None else value["selected_plan"]["image_mode"]
    if mode!="copy":
        return dict(covered=False,reason="the actual plan did not select copy",no_replacement=True)
    j=session.joint;operation=session.batch_prefix+".slot.1:image"
    before=dict(owner=session.owner.inspect(session.run_id),meter=meter.totals())
    raw=session.owner.read_committed(session.run_id,operation,j.members["image"].binding)
    a=j.committed_emission("image",operation);b=j.committed_emission("image",operation)
    if (any(meter.rows["image"].values()) or raw["acknowledged"] or not isinstance(a,torch.Tensor)
            or tuple(a.shape)!=(1,28,28) or a.dtype!=torch.float32
            or not torch.equal(a,b) or a.untyped_storage().data_ptr()==b.untyped_storage().data_ptr()
            or tree_digest(a)!=session.registry.request["input_tensor_digests"]["image"]):
        raise ValueError("same slot1 receiver gets the exact known target")
    after=dict(owner=session.owner.inspect(session.run_id),meter=meter.totals())
    if canonical(before)!=canonical(after):raise ValueError("copy outbox replay is not a new model or reservation")
    row=dict(covered=True,operation_id=operation,logical_bytes=3136,actual_frame=3,
        read_twice=True,image_physical_by_actual_hooks=dict(meter.rows["image"]),
        copy_neural_calls_observed=0,actual_tensor_sha256=tree_digest(a),
        serialized_outbox=identity(raw["emission"]),owner_and_meter_unchanged=True,
        acknowledged_before_final_export=False,external_delivery_acknowledged=False)
    write(Path(directory)/"COPY_SLOT1_OUTBOX.json",row);return row

def export_and_ack(session,meter,filename,directory):
    stream=Emissions(filename);primary=None;ack_rows=[]
    owner=session.owner;j=session.joint
    operations=owner.inspect(session.run_id)["operations"];frames={"image":3,"video":4}
    before_view=owner.inspect(session.run_id);before_meter=meter.totals()
    records=[]
    try:
        for row in operations:
            if row["ticket"]["cost"]["output_bytes"]:
                kind=row["process_id"];op=row["operation_id"];member=j.members[kind]
                raw=owner.read_committed(session.run_id,op,member.binding)
                if raw["acknowledged"]:raise ValueError("unexported output prematurely acknowledged")
                value=j.committed_emission(kind,op)
                stream.append(kind,frames[kind],value)
                if kind=="video":frames[kind]+=1
                records.append((kind,op,raw["emission_digest"],len(raw["emission"])))
        result=stream.close()
        if canonical(owner.inspect(session.run_id))!=canonical(before_view) or meter.totals()!=before_meter:
            raise ValueError("readout-only export changed model or budget")
        storage_before=owner.storage_receipt(session.run_id)
        for kind,op,pin,size in records:
            binding=j.members[kind].binding
            first=owner.acknowledge(session.run_id,op,binding,pin)
            second=owner.acknowledge(session.run_id,op,binding,pin)
            after=owner.read_committed(session.run_id,op,binding)
            if first is not True or second is not False or after["acknowledged"] is not True or after["emission"] is not None:
                raise ValueError("exact local-consumer acknowledgment without duplicate production")
            ack_rows.append(dict(kind=kind,operation_id=op,emission_digest=pin,
                                 reclaimed_serialized_bytes=size,first=True,repeated=False))
        storage_after=owner.storage_receipt(session.run_id);after_view=owner.inspect(session.run_id)
        if (after_view["run"]!=before_view["run"] or meter.totals()!=before_meter
                or storage_before["retained_bytes"]-storage_after["retained_bytes"]!=sum(r[3] for r in records)
                or storage_before["snapshot_bytes"]!=storage_after["snapshot_bytes"]):
            raise ValueError("ack affects retained outbox only, never neural work or the resource balance")
        write(Path(directory)/"OUTBOX_ACK.json",dict(passed=True,records=ack_rows,
            before_storage=storage_before,after_storage=storage_after,owner_run_unchanged=True,
            meter_before=before_meter,meter_after=meter.totals(),external_delivery_acknowledged=False))
        return result
    except BaseException as error:primary=error;raise
    finally:
        try:stream.close()
        except BaseException:
            if primary is None:raise
