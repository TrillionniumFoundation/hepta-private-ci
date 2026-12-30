    def problem(self, job_id, error_code):
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT state,submit_attempts FROM jobs WHERE job_id=?", (job_id,)).fetchone()
            if row and row["state"] not in TERMINAL:
                next_state = "unknown" if row["submit_attempts"] else row["state"]
                # A failed refresh must not hide the failure that first made this
                # observation uncertain. A verified receipt clears it in reconcile.
                db.execute("UPDATE jobs SET state=?,error_code=COALESCE(error_code,?),updated_at=? WHERE job_id=?",
                           (next_state, error_code, time.time(), job_id))
                self.event(db, job_id, "observation_problem", {"error_code": error_code})
            db.commit()

