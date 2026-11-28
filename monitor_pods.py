import csv
import json
import subprocess
import time
from pathlib import Path

NAMESPACE = "default"
POLL_INTERVAL = 0.5  # seconds
OUTPUT_FILE = Path("results/pod_counts.csv")
SERVICE_LABEL = "serving.knative.dev/service"


def kubectl_get(*args):
    result = subprocess.run(
        ["kubectl", "get", *args, "-n", NAMESPACE, "-o", "json"],
        capture_output=True,
        text=True,
        check=True,
        timeout=5,
    )
    return json.loads(result.stdout)["items"]


def main():
    # Discover services once, including those currently scaled to zero.
    services = sorted(
        service["metadata"]["name"]
        for service in kubectl_get("ksvc")
    )
    if not services:
        raise RuntimeError(f"No Knative services found in {NAMESPACE!r}")

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    print(f"Monitoring: {', '.join(services)}")
    print(f"Writing to {OUTPUT_FILE} every {POLL_INTERVAL} seconds")

    with OUTPUT_FILE.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow([
            "timestamp",
            *[f"{s}_running" for s in services],
            *[f"{s}_ready" for s in services],
        ])
        file.flush()

        while True:
            start = time.monotonic()
            try:
                pods = kubectl_get("pods", "-l", SERVICE_LABEL)
                timestamp = time.time()

                running = dict.fromkeys(services, 0)
                ready = dict.fromkeys(services, 0)

                for pod in pods:
                    metadata = pod["metadata"]
                    service = metadata.get("labels", {}).get(SERVICE_LABEL)
                    if service not in running:
                        continue
                    if metadata.get("deletionTimestamp"):
                        continue

                    status = pod.get("status", {})
                    if status.get("phase") == "Running":
                        running[service] += 1
                        if any(
                            c.get("type") == "Ready" and c.get("status") == "True"
                            for c in status.get("conditions", [])
                        ):
                            ready[service] += 1

                writer.writerow([
                    f"{timestamp:.3f}",
                    *[running[s] for s in services],
                    *[ready[s] for s in services],
                ])
                file.flush()

            except (subprocess.SubprocessError, json.JSONDecodeError) as error:
                # A failed poll is missing data, not zero running pods.
                print(f"[{time.time():.3f}] Poll failed: {error}", flush=True)

            elapsed = time.monotonic() - start
            time.sleep(max(0, POLL_INTERVAL - elapsed))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nMonitoring stopped.")
