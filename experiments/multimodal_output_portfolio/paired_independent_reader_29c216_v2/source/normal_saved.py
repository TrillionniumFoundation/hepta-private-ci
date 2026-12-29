"""Check original normal status and complete two-stream saved pages only."""
from reader_io import require, pin, tool_object

def integer(value, label):
    require(type(value) is int and value >= 0, label)
    return value

def verify_normal(status_raw, page_raws, job_id, retain, prefix):
    require(type(job_id) is str and bool(job_id), "fixed actual job identity")
    require(type(page_raws) is list and 0 < len(page_raws) <= 256, "bounded original normal pages")
    retain(prefix + ".STATUS.original.json", status_raw)
    for i, raw in enumerate(page_raws):
        retain(prefix + ".PAGE_%03d.original.json" % i, raw)
    status = tool_object(status_raw)
    require(status.get("job_id") == job_id, "normal status job")
    require(status.get("state") == "succeeded" and type(status.get("exit_code")) is int
            and status["exit_code"] == 0, "actual succeeded exit zero")
    for key in ("output_complete", "output_durable", "terminal_publication_confirmed"):
        require(status.get(key) is True, "normal " + key)
    for key in ("timed_out", "cancelled"):
        require(status.get(key) is False, "normal " + key)
    require(status.get("automatic_retry") is False, "no automatic normal retry")
    streams = {k: {"next": 0, "eof": False, "size": None, "parts": []}
               for k in ("stdout", "stderr")}
    page_pins = []
    for raw in page_raws:
        page = tool_object(raw)
        require(page.get("job_id") == job_id, "normal log page job")
        page_pins.append(pin(raw))
        for name, state in streams.items():
            part = page.get(name)
            require(type(part) is dict, "two actual normal streams")
            offset = integer(part.get("offset"), "log offset")
            following = integer(part.get("next_offset"), "log next offset")
            size = integer(part.get("size"), "log total size")
            require(type(part.get("eof")) is bool, "log EOF boolean")
            hexadecimal = part.get("bytes_hex")
            require(type(hexadecimal) is str and len(hexadecimal) <= 32 << 20, "bounded raw log hex")
            block = bytes.fromhex(hexadecimal)
            require(block.hex() == hexadecimal, "canonical exact log hex")
            require(offset == state["next"] and following == offset + len(block)
                    and following <= size, "contiguous original log bytes")
            if state["size"] is None: state["size"] = size
            require(size == state["size"], "stable terminal stream size")
            if state["eof"]:
                require(not block and part["eof"] and following == size, "no data after EOF")
            require(part["eof"] == (following == size), "actual log EOF exactly at end")
            require(type(part.get("text")) is str and part["text"].encode("utf8") == block,
                    "text agrees with original bytes")
            state["parts"].append(block); state["next"] = following; state["eof"] = part["eof"]
    result = {}; raw_streams = {}
    for name, state in streams.items():
        require(state["eof"] and state["next"] == state["size"], "full normal stream EOF")
        combined = b"".join(state["parts"])
        raw_streams[name] = combined; result[name] = pin(combined)
        require(type(status.get("log_bytes")) is dict and type(status["log_bytes"].get(name)) is dict,
                "normal status stream accounting")
        accounting = status["log_bytes"][name]
        require(type(accounting.get("seen")) is int and type(accounting.get("stored")) is int
                and accounting["seen"] == accounting["stored"] == len(combined), "seen and stored full stream")
        require(status.get("log_truncated", {}).get(name) is False, "untruncated original log")
        require(status.get("log_synced", {}).get(name) is True, "durable original log")
        require(name in status.get("log_errors", {}) and status["log_errors"][name] is None,
                "no normal log error")
        retain(prefix + "." + name + ".bin", combined)
    require(raw_streams["stderr"] == b"", "zero original stderr")
    return ({"job_id": job_id, "status": pin(status_raw), "pages": page_pins,
             "streams": result, "complete": True, "new_calls": 0}, raw_streams)
