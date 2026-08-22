#!/usr/bin/env python3
"""
Rehearsal replay — writes fake wire-log lines to both logs with realistic
delays, so you can rehearse the DASHBOARD's visuals and timing without
burning a real Copilot call every time you want to check how it looks.

This does not talk to any model. It is purely for checking the split-screen
presentation looks right before you rely on it live.

    python3 rehearse_replay.py \
        --uncurated-log ../tool-curation-uncurated/wire.log \
        --curated-log   ../tool-curation-curated/wire.log

Then have monitor.py running and the dashboard open in a browser, and watch
it animate as if a real agent were making these calls.
"""

import argparse
import os
import time

# A representative "wanders through decoys before finding it" sequence.
UNCURATED_SEQUENCE = [
    ("incidents", "list_services"),
    ("cloudops-stub", "get_service_health"),
    ("cloudops-stub", "list_alerts"),
    ("cloudops-stub", "query_logs"),
    ("incidents", "get_slo"),
]

# The curated run should get there fast — that's the point.
CURATED_SEQUENCE = [
    ("incidents", "get_slo"),
]


def write_sequence(log_path, sequence, delay_range):
    import random
    os.makedirs(os.path.dirname(log_path) or ".", exist_ok=True)
    with open(log_path, "a", encoding="utf-8") as fh:
        for server, tool in sequence:
            time.sleep(random.uniform(*delay_range))
            ts = time.strftime("%H:%M:%S")
            fh.write(f"[{ts}] {server:<16} -> tools/call  {tool}\n")
            fh.flush()
            time.sleep(random.uniform(0.3, 0.8))
            ts = time.strftime("%H:%M:%S")
            fh.write(f"[{ts}] {server:<16} <- response\n")
            fh.flush()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--uncurated-log",
                        default="../tool-curation-uncurated/wire.log")
    parser.add_argument("--curated-log",
                        default="../tool-curation-curated/wire.log")
    args = parser.parse_args()

    print("Writing a fake uncurated run (wanders through decoys)...")
    print("Writing a fake curated run (goes straight there) at the same time...")
    print("Watch the dashboard now.\n")

    import threading
    tU = threading.Thread(target=write_sequence,
                          args=(args.uncurated_log, UNCURATED_SEQUENCE, (0.8, 1.6)))
    tC = threading.Thread(target=write_sequence,
                          args=(args.curated_log, CURATED_SEQUENCE, (1.5, 1.5)))
    tU.start()
    tC.start()
    tU.join()
    tC.join()

    print("\nDone. Both journeys should now show a 🎯 FINAL ANSWER card.")


if __name__ == "__main__":
    main()
