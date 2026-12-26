"""Resume only transport-level incomplete reads of the same selected ZIP extent."""

import http.client
import time

import appraise

get_once = appraise.c.get


def retry(url, extent):
    for attempt in range(5):
        try:
            return get_once(url, extent)
        except http.client.IncompleteRead:
            if attempt == 4:
                raise
            print("incomplete response, retrying same range", attempt + 1, flush=True)
            time.sleep(2 ** (attempt + 1))


if __name__ == "__main__":
    import sys
    from pathlib import Path

    appraise.c.get = retry
    appraise.main(Path("check"), Path("validated"), sys.argv[1])
