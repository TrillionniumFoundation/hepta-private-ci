"""Keep the first exception and traceback; cleanup faults are secondary."""

def describe(error):
    try:
        message = str(error)
        return {"type": type(error).__module__ + "." + type(error).__qualname__,
                "message": message[:4096], "message_truncated": len(message) > 4096}
    except BaseException as formatting:
        return {"type": type(error).__name__, "message": None,
                "formatting_error_type": type(formatting).__name__}

class Failure:
    def __init__(self):
        self.primary = None
        self.traceback = None
        self.primary_record = None
        self.secondary = []

    def remember(self, stage, error):
        record = {"stage": stage, **describe(error)}
        if self.primary is None:
            self.primary = error
            self.traceback = error.__traceback__
            self.primary_record = record
        else:
            self.secondary.append(record)

    def secondary_only(self, stage, error):
        self.secondary.append({"stage": stage, **describe(error)})

    def attempt(self, stage, function):
        try:
            return function()
        except BaseException as error:
            self.remember(stage, error)
            return None

    def raise_first(self):
        if self.primary is not None:
            raise self.primary.with_traceback(self.traceback)

    def record(self):
        return {"primary": self.primary_record, "secondary": list(self.secondary)}

def close_preserving(fd, first, failure, stage):
    import os
    try:
        os.close(fd)
    except BaseException as error:
        if first is None:
            return error, error.__traceback__
        failure.secondary_only(stage, error)
    return first
