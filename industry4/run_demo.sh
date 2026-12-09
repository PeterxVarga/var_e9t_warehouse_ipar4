#!/usr/bin/env bash
# Run only in a dedicated local container; do not expose MQTT ports.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"
mode="${1:-mqtt}"
case "$mode" in mqtt|--dashboard) ;; *) echo "Usage: $0 [--dashboard]" >&2; exit 2 ;; esac
engine="${CONTAINER_ENGINE:-podman}"
case "$engine" in
    podman) cli=(podman --cgroup-manager="${PODMAN_CGROUP_MANAGER:-cgroupfs}"); network=private ;;
    docker) cli=(docker); network=bridge ;;
    *) echo "Use podman or docker" >&2; exit 2 ;;
esac
out="$(mktemp -d "${TMPDIR:-/tmp}/warehouse-industry4-mqtt.XXXXXXXX")"
mkdir "$out/context" "$out/source" "$out/evidence"
echo "Evidence: $out"
# Private GitHub-hosted runners may have only two CPUs. Cap the
# container quota at the available logical CPUs, without changing robot gates.
cpus="$(nproc)"
if (( cpus > 5 )); then cpus=5; fi
printf '%s\n' "$cpus" > "$out/evidence/cpu-limit.txt"
git rev-parse HEAD > "$out/evidence/source-commit.txt"
# Snapshot exactly the committed source, independent of the working directory.
git archive HEAD src scripts industry4 Containerfile | tar -x -C "$out/source"
(
    cd "$out/source"
    find . -type f -print0 | sort -z | xargs -0 sha256sum
) > "$out/evidence/source-sha256.txt"
tag="${out##*.}"
base="localhost/warehouse-industry4-base:$tag"
overlay="localhost/warehouse-industry4-mqtt:$tag"
"${cli[@]}" build -t "$base" -f "$out/source/Containerfile" "$out/context"
"${cli[@]}" build --build-arg BASE_IMAGE="$base" -t "$overlay" \
    -f "$out/source/industry4/Containerfile" "$out/context"
if [[ "$mode" == --dashboard ]]; then
    dashboard="localhost/warehouse-industry4-dashboard:$tag"
    "${cli[@]}" build --build-arg BASE_IMAGE="$overlay" -t "$dashboard" \
        -f "$out/source/industry4/dashboard/Containerfile" "$out/source/industry4/dashboard"
    overlay="$dashboard"
fi
"${cli[@]}" image inspect "$overlay" --format '{{.Id}}' > "$out/evidence/image-id.txt"
image="$(cat "$out/evidence/image-id.txt")"
# Named evidence directories are writable; the snapshot is mounted read-only.
mount_flag=""
if [[ "$engine" == podman ]]; then mount_flag=",Z"; fi
entry=industry4/run_trial.py
target=/evidence/mqtt-trial
ports=()
if [[ "$mode" == --dashboard ]]; then
    entry=industry4/dashboard/run_live.py
    target=/evidence/dashboard-trial
    # Optional host-loopback access only; no MQTT or public port is published.
    if [[ "${WAREHOUSE_DASHBOARD_OPEN:-0}" == 1 ]]; then ports=(-p 127.0.0.1:1880:1880); fi
fi
set +e
"${cli[@]}" run --rm --network "$network" --ipc private --cpus "$cpus" --memory 4g "${ports[@]}" \
    -e TRIAL_ENTRY="$entry" -e TRIAL_TARGET="$target" \
    -e ROS_DOMAIN_ID=187 -e ROS_LOCALHOST_ONLY=1 -e IGN_PARTITION=warehouse_industry4_mqtt \
    -e LIBGL_ALWAYS_SOFTWARE=1 -e LP_NUM_THREADS=2 \
    -v "$out/source:/source:ro$mount_flag" -v "$out/evidence:/evidence:rw$mount_flag" \
    "$image" bash -c 'set -eo pipefail; cd /workspace
    cp -a /source/src /source/scripts /source/industry4 .
    source /opt/ros/humble/setup.bash
    colcon build --packages-up-to warehouse_control 2>&1 | tee /evidence/build.log
    source install/setup.bash
    set +e
    timeout --kill-after=20s 900s xvfb-run -a -e /evidence/xvfb.log \
        -s "-screen 0 640x480x24 -nolisten tcp" \
        bash -c "python3 -u \"$TRIAL_ENTRY\" --output \"$TRIAL_TARGET\"; rc=\$?; echo \$rc > /evidence/python-exit.txt; exit \$rc"
    rc=$?
    printf "%s\n" "$rc" > /evidence/xvfb-exit.txt
    exit "$rc"' 2>&1 | tee "$out/evidence/run.log"
rc=${PIPESTATUS[0]}
set -e
printf '%s\n' "$rc" > "$out/evidence/container-exit.txt"
if (( rc != 0 )); then echo "Container failed; evidence: $out" >&2; exit "$rc"; fi
test "$(cat "$out/evidence/python-exit.txt")" = 0
test "$(cat "$out/evidence/xvfb-exit.txt")" = 0
if [[ "$mode" == --dashboard ]]; then
    test -s "$out/evidence/dashboard-trial/result.json"
    echo "PASS: $out/evidence/dashboard-trial/result.json"
else
    test -s "$out/evidence/mqtt-trial/summary.json"
    echo "PASS: $out/evidence/mqtt-trial/summary.json"
fi
