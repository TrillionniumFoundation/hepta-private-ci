"""One explicit new ROG role. No cloud or scheduler operation."""
import pc_entry
import pc_contract as C
def handler(source,mf_sha,review,writer):
    import pc_producer
    return pc_producer.run(source,writer)
if __name__=="__main__":raise SystemExit(pc_entry.main('producer',handler))
