"""Exact 48-Tensor checkpoint reader; the old prediction codec is unchanged."""
from io import BytesIO
import pickletools
import re
import struct
import time
import zipfile
from saved_tensor_codec import OPS, METADATA, _words
from saved_tensor_io import FILE_CAP, identity
from machine_mix_common import require, failure

GLOBALS = {"torch._utils _rebuild_tensor_v2", "torch DoubleStorage", "collections OrderedDict"}

def inspect_checkpoint(raw, journal):
    if type(journal) is not dict or journal:
        raise ValueError("fresh archive journal")
    journal.update(status="STARTED", members=[], current_member=None, pickle_prefix=[])
    try:
        if type(raw) is not bytes or not 1 <= len(raw) <= FILE_CAP or not raw.startswith(b"PK\x03\x04"):
            raise ValueError("bounded modern torch.save ZIP")
        journal["input_pin"] = identity(raw)
        tail = raw.rfind(b"PK\x05\x06", max(0, len(raw) - 65557))
        if tail < 0 or tail + 22 != len(raw):
            raise ValueError("ZIP end record without trailing bytes or comment")
        end = struct.unpack_from("<4s4H2IH", raw, tail)
        if end[1] or end[2] or end[-1]:
            raise ValueError("single disk unannotated ZIP")
        with zipfile.ZipFile(BytesIO(raw)) as archive:
            entries = archive.infolist()
            if len(entries) != 54 or archive.comment:
                raise ValueError("bounded archive member count")
            names, root, total, data_pickle, extents = set(), None, 0, None, []
            for index, entry in enumerate(entries):
                row = dict(index=index, name=entry.filename, status="STARTED", bytes_returned=0)
                journal["current_member"] = row
                name = entry.filename
                if (type(name) is not str or len(name) > 160 or not name.isascii()
                        or name in names or "\\" in name or entry.is_dir()):
                    raise ValueError("unique bounded file member name")
                parts = name.split("/")
                if len(parts) < 2 or any(x in ("", ".", "..") for x in parts):
                    raise ValueError("safe single archive root")
                if root is None:
                    root = parts[0]
                if parts[0] != root:
                    raise ValueError("one archive root")
                relative = "/".join(parts[1:])
                if relative not in METADATA and re.fullmatch(r"data/(0|[1-9][0-9]{0,3})", relative) is None:
                    raise ValueError("declared Tensor archive records only")
                if (entry.compress_type != zipfile.ZIP_STORED or entry.flag_bits & 1
                        or entry.file_size != entry.compress_size or not 0 <= entry.file_size <= FILE_CAP):
                    raise ValueError("unencrypted stored bounded archive member")
                total += entry.file_size
                if total > FILE_CAP:
                    raise ValueError("aggregate archive payload cap")
                if not 0 <= entry.header_offset <= len(raw) - 30:
                    raise ValueError("bounded ZIP local header")
                header = struct.unpack_from("<4s5H3I2H", raw, entry.header_offset)
                if header[0] != b"PK\x03\x04" or header[2] & 1 or header[3] != 0:
                    raise ValueError("stored ZIP local header")
                begin = entry.header_offset + 30 + header[-2] + header[-1]
                finish = begin + entry.compress_size
                if finish > archive.start_dir:
                    raise ValueError("member does not overlap central directory")
                local_name = raw[entry.header_offset + 30:entry.header_offset + 30 + header[-2]]
                if local_name != name.encode("ascii"):
                    raise ValueError("local and central member name equality")
                extents.append((entry.header_offset, finish))
                pieces = []
                row["returned_prefix"] = pieces
                with archive.open(entry, "r") as stream:
                    while True:
                        piece = stream.read(65536)
                        if not piece:
                            break
                        pieces.append(piece)
                        row["bytes_returned"] += len(piece)
                        if row["bytes_returned"] > entry.file_size:
                            raise ValueError("archive member exceeded declared size")
                payload = b"".join(pieces)
                if len(payload) != entry.file_size:
                    raise ValueError("complete archive member bytes")
                row["pin"] = identity(payload)
                if relative == "data.pkl":
                    if not 1 <= len(payload) <= 262144:
                        raise ValueError("bounded Tensor pickle metadata")
                    data_pickle = payload
                elif relative == "byteorder":
                    if payload != b"little":
                        raise ValueError("original little endian Tensor words")
                elif relative in METADATA and (not 1 <= len(payload) <= 128
                                               or not payload.strip().isdigit()):
                    raise ValueError("bounded numeric archive metadata")
                names.add(name)
                row.pop("returned_prefix")
                row.update(status="COMPLETE", relative=relative)
                journal["members"].append(row)
            if not {root + "/" + x for x in ("data.pkl", "byteorder", "version")} <= names:
                raise ValueError("required Tensor archive records")
            storage_count = sum(x["relative"].startswith("data/") for x in journal["members"])
            if storage_count != 48:
                raise ValueError("bounded Tensor storage count")
            extents.sort()
            if any(left[1] > right[0] for left, right in zip(extents, extents[1:])):
                raise ValueError("nonoverlapping local archive records")
            journal.update(aggregate_payload_bytes=total, storage_count=storage_count,
                           current_member=None, current_pickle_operation=None)
            stopped = False
            for index, (operation, argument, position) in enumerate(pickletools.genops(data_pickle)):
                row = dict(index=index, position=position, opcode=operation.name)
                journal["current_pickle_operation"] = row
                if index > 50000 or operation.name not in OPS:
                    raise ValueError("bounded declared pickle opcode")
                if index == 0 and (operation.name != "PROTO" or argument != 2):
                    raise ValueError("original pickle protocol two")
                if operation.name == "GLOBAL":
                    row["global"] = argument
                    if argument not in GLOBALS:
                        raise ValueError("declared plain Tensor reconstruction globals")
                if operation.name == "BINUNICODE" and (type(argument) is not str or len(argument) > 4096):
                    raise ValueError("bounded pickle string")
                if operation.name in ("LONG1", "LONG4") and abs(argument).bit_length() > 64:
                    raise ValueError("bounded pickle integer metadata")
                if operation.name == "STOP":
                    stopped = position + 1 == len(data_pickle)
                journal["pickle_prefix"].append(row)
            if not stopped:
                raise ValueError("complete single pickle record")
        journal.update(status="COMPLETE", current_pickle_operation=None)
        return journal["input_pin"]
    except BaseException as error:
        journal.update(status="FAILED", first_error=dict(type=type(error).__name__, message=str(error)))
        raise



def load_checkpoint(raw, phase, expected, journal, torch):
    require(type(journal) is dict and not journal, "fresh checkpoint record")
    journal.update(status="STARTED", phase=phase, archive={}, load_entered=False,
                   load_returned=False, tensors=[], current=None, started_ns=time.monotonic_ns())
    try:
        require(phase in ("initial", "final") and type(expected) is dict and len(expected) == 48,
                "same original full 48 parameter registry")
        inspect_checkpoint(raw, journal["archive"])

        def cpu_storage(storage, location):
            require(location == "cpu", "original checkpoint CPU storage")
            return storage

        journal["load_entered"] = True
        obj = torch.load(BytesIO(raw), weights_only=True, map_location=cpu_storage, mmap=False)
        journal["load_returned"] = True
        journal["returned_type"] = type(obj).__name__
        fields = {"models", "generation"} | ({"accepted_steps"} if phase == "final" else set())
        require(type(obj) is dict and set(obj) == fields, "exact checkpoint fields")
        require(type(obj["generation"]) is str and
                re.fullmatch("[0-9a-f]{64}", obj["generation"]) is not None,
                "original checkpoint generation")
        if phase == "final":
            require(type(obj["accepted_steps"]) is int and obj["accepted_steps"] == 1,
                    "same accepted update count")
        models = obj["models"]
        require(type(models) is dict and set(models) == {"image", "speech"}, "two checkpoint modalities")
        observed = {}
        for kind in ("image", "speech"):
            child = models[kind]
            require(type(child) is dict and set(child) == {"model", "head"}, "model and context head")
            for part, count in (("model", 22), ("head", 2)):
                state = child[part]
                prefix = kind + ("." if part == "model" else ".context_head.")
                names = {k[len(prefix):] for k in expected if k.startswith(prefix)
                         and (part != "model" or not k.startswith(kind + ".context_head."))}
                require(type(state) is dict and len(state) == count and set(state) == names,
                        "complete exact checkpoint keys")
                for name, value in sorted(state.items()):
                    full = prefix + name
                    row = dict(name=full, words={})
                    journal["current"] = row
                    journal["tensors"].append(row)
                    spec = expected[full]
                    require(set(spec) == {"shape", "dtype", "device", "sha256"},
                            "original parameter identity fields")
                    words = _words(torch, value, tuple(spec["shape"]), "torch.float64",
                                   phase + ":" + full, row["words"])
                    row["actual_identity"] = words.identity()
                    require(row["actual_identity"] == spec, "original parameter word identity")
                    require(bool(torch.isfinite(value).all()), "finite checkpoint values")
                    observed[full] = row["actual_identity"]
                    row["status"] = "COMPLETE"
        require(observed == expected, "complete 48-value checkpoint identity")
        journal.update(status="COMPLETE", current=None, generation=obj["generation"],
                       tensor_count=len(observed),
                       logical_bytes_copied=sum(x["words"]["word_copy_bytes"] for x in journal["tensors"]))
        return models
    except BaseException as error:
        journal.update(status="FAILED", first_error=failure(error))
        raise
    finally:
        journal["ended_ns"] = time.monotonic_ns()


def restore(models, predictors, expected, journal, original, torch):
    require(type(journal) is dict and not journal, "fresh restore record")
    journal.update(status="STARTED", effects=[], actual_after=None, secondary_errors=[])
    primary = None
    try:
        for kind in ("image", "speech"):
            for part, module in (("model", predictors[kind].model), ("head", predictors[kind].head)):
                row = dict(kind=kind, part=part, effect="STARTED_OUTCOME_UNKNOWN",
                           started_ns=time.monotonic_ns())
                journal["effects"].append(row)
                returned = module.load_state_dict(models[kind][part], strict=True, assign=False)
                row["returned"] = dict(missing_keys=list(returned.missing_keys),
                                       unexpected_keys=list(returned.unexpected_keys))
                row["effect"] = "COMPLETED"
                row["ended_ns"] = time.monotonic_ns()
                require(not returned.missing_keys and not returned.unexpected_keys, "strict restoration")
                module.eval()
        journal["actual_after"] = original.value_identity(predictors)
        require(journal["actual_after"] == expected, "restored original complete parameter identity")
        require(not original.buffers(predictors), "original empty buffer registry")
        for kind, predictor in predictors.items():
            inactive = {n for n, p in predictor.model.named_parameters() if not p.requires_grad}
            require(inactive == {"stem.blocks.1.gate.weight", "stem.blocks.1.gate.bias",
                                 "stem.blocks.1.out.weight", "stem.blocks.1.out.bias"},
                    "original inactive tensors retained")
            require(all(p.grad is None for p in predictor.parameters().values()), "no accumulated gradient")
        journal["status"] = "COMPLETE"
    except BaseException as error:
        primary = error
        journal.update(status="FAILED", first_error=failure(error))
        raise
    finally:
        if primary is not None:
            try:
                journal["actual_after_failure"] = original.value_identity(predictors)
            except BaseException as error:
                journal["secondary_errors"].append(dict(scope="observe_partial_restore", **failure(error)))

