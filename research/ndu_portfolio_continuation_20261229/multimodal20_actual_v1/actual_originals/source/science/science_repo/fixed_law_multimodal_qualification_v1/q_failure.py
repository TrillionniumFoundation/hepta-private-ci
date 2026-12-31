"""First exception identity and traceback survive all evidence cleanup."""
from .actions_io import error_record


class Failure:
    def __init__(self):
        self.primary = self.tb = self.stage = None
        self.secondary = []
        self.secondary_seen = self.secondary_record_failed = False

    def remember(self, stage, error):
        if self.primary is None:
            self.primary, self.tb, self.stage = error, error.__traceback__, stage
            return
        self.secondary_seen = True
        try:
            if len(self.secondary) < 32:
                self.secondary.append(dict(stage=stage,
                    error=error_record(error, error.__traceback__)))
            else:
                self.secondary_record_failed = True
        except BaseException:
            self.secondary_record_failed = True

    def attempt(self, stage, operation):
        try:
            return operation()
        except BaseException as error:
            self.remember(stage, error)
            return None

    def record(self):
        return dict(primary_stage=self.stage,
            primary=None if self.primary is None else error_record(self.primary, self.tb),
            secondary=list(self.secondary), secondary_seen=self.secondary_seen,
            secondary_record_failed=self.secondary_record_failed)

    def raise_first(self):
        if self.primary is not None:
            try:
                self.primary.add_note("qualification secondary stages: " +
                    repr([x["stage"] for x in self.secondary]) +
                    "; secondary_record_failed=" + str(self.secondary_record_failed))
            except BaseException:
                pass
            raise self.primary.with_traceback(self.tb)
