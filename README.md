# Industry 4.0 Cyber-Physical Warehouse AGV

ROS 2 Humble / Gazebo Fortress cyber-physical warehouse intralogistics system by Varga Péter, Széchenyi István University (GKNB_INTM087, 2026–27/1).

[![ROS 2 Humble](https://img.shields.io/badge/ROS_2-Humble-34aec5)](https://docs.ros.org/en/humble/)
[![ROS 2 validation](https://github.com/PeterxVarga/var_e9t_warehouse_ipar4/actions/workflows/ros2-validation.yml/badge.svg?branch=main)](https://github.com/PeterxVarga/var_e9t_warehouse_ipar4/actions/workflows/ros2-validation.yml)

A differential-drive warehouse AGV executes multi-stop picking missions and returns to its depot on a 20-node, 22-edge aisle graph. The system combines Dijkstra shortest paths with FIFO, nearest-neighbor (NN), and 2-opt order optimization, 360-degree GPU LiDAR obstacle detection with fail-closed recovery and replanning, and a decoupled ROS 2 → MQTT → Node-RED industrial supervision layer.

![Warehouse obstacle recovery and replanning in Gazebo and RViz](docs/images/warehouse-autonomous-demo.gif)

---

## Architecture

The system separates safety-critical Operational Technology (OT) control from Informational Technology (IT) telemetry and operator supervision:

```mermaid
flowchart LR
    G[Gazebo Fortress: AGV, warehouse, IMU, LiDAR] --> B[warehouse_bridge]
    G --> L[warehouse_lidar_bridge]
    L -->|/warehouse/scan 10 Hz| C
    B -->|/warehouse/odom, /warehouse/imu| E[heading_odometry]
    E -->|/warehouse/imu_odom| C
    B -->|/clock| E
    B -->|/clock| C
    subgraph OT[OT Control Loop - Single Velocity Publisher]
      C[mission_controller + ObstacleSupervisor]
      P[warehouse_planning library] --- C
    end
    C -->|/warehouse/cmd_vel| B
    B --> G
    O[Operator / RViz] -->|Pause / resume ROS 2 services| C
    C -->|autonomy_state, cmd_vel| M[mqtt_client 2.5.2]
    E -->|imu_odom| M
    subgraph IT[IT Read-Only Supervision Layer]
      M -->|MQTT QoS 0/1| BR[Mosquitto 2.0.11 loopback]
      BR --> PA[Paho 1.5.1 logger]
      BR --> NR[Node-RED + FlowFuse UI]
    end
```

### Packages

| Component | Role |
| --- | --- |
| [src/warehouse_sim](src/warehouse_sim) | Gazebo Fortress world, differential-drive robot SDF model, and `ros_gz_bridge` config |
| [src/warehouse_planning](src/warehouse_planning) | 20-node warehouse graph, Dijkstra routing, and FIFO / NN / 2-opt ordering |
| [src/warehouse_control](src/warehouse_control) | IMU-assisted heading odometry, waypoint tracking, LiDAR obstacle supervisor, and RViz markers |
| [src/warehouse_interfaces](src/warehouse_interfaces) | Custom ROS 2 messages (`ClosedEdge`) and pause/resume services |
| [industry4](industry4/README.md) | One-way `mqtt_client` bridge, loopback Mosquitto broker, Paho consumer, and Node-RED/FlowFuse dashboard |

### Read-Only IT/OT Supervision Design

The Node-RED and FlowFuse supervisory layer is intentionally **read-only**, with no MQTT-to-ROS command path and the Node-RED admin interface disabled (`HTTP 404`). This enforces strict IT/OT separation: supervisory dashboards, network hiccups, or broker restarts cannot bypass or override the safety-critical OT motion controller, which remains the sole `/warehouse/cmd_vel` publisher. Freshness (`2 s STALE`) and disconnect (`DISCONNECTED`) gates in the UI prevent stale telemetry from being misinterpreted as live robot state.

For full ROS 2 topics, QoS profiles, TF frames, and safety gates, see [docs/system.md](docs/system.md), [docs/autonomous-obstacles.md](docs/autonomous-obstacles.md), and [docs/industry4.md](docs/industry4.md).

---

## Quick Start

The repository uses **two distinct container definitions**:
- **Root [`Containerfile`](Containerfile):** builds the base ROS 2 Humble + Gazebo Fortress image used for core simulation, regression testing, and one-command obstacle validation (`scripts/run_autonomous_demo.sh`).
- **Telemetry overlay [`industry4/Containerfile`](industry4/Containerfile) & [`industry4/run_demo.sh`](industry4/run_demo.sh):** layers `mqtt_client`, Mosquitto, Paho, and optionally Node-RED/FlowFuse (`industry4/dashboard/Containerfile`) on top of the base image for live M2M supervision.

### 1. Run core ROS 2 simulation and obstacle validation

**Fedora (rootless Podman — default):**
```bash
git clone https://github.com/PeterxVarga/var_e9t_warehouse_ipar4.git
cd var_e9t_warehouse_ipar4
bash scripts/run_autonomous_demo.sh          # default: mid_edge obstacle recovery
bash scripts/run_autonomous_demo.sh scan_loss # fail-closed LiDAR loss scenario
```

**Docker (Linux / CI):**
```bash
docker build -f Containerfile -t localhost/var-e9t-warehouse:humble .
CONTAINER_ENGINE=docker bash scripts/run_autonomous_demo.sh
```

### 2. Run live ROS 2 → MQTT telemetry and Node-RED dashboard

**Podman (default) or Docker (`CONTAINER_ENGINE=docker`):**
```bash
# Headless live ROS 2 -> MQTT qualification (recovery_scan_loss)
bash industry4/run_demo.sh

# Live simulation with read-only Node-RED / FlowFuse dashboard
WAREHOUSE_DASHBOARD_OPEN=1 bash industry4/run_demo.sh --dashboard
```

While the dashboard run is active, open `http://127.0.0.1:1880/dashboard/overview` (loopback-only; no public ports are exposed, and the container stops automatically when the run finishes). For interactive launches and launch arguments, see [docs/usage.md](docs/usage.md).

---

## Tests & CI

### Fast offline verification (no container required)

```bash
pytest -v industry4/test_telemetry_summary.py
python3 scripts/test_industry4_kpis.py
python3 scripts/industry4_kpis.py | diff -u docs/evidence/industry4-kpis.json -
```

### Full ROS 2 regression suite (inside built container workspace)

```bash
colcon test --packages-select warehouse_planning warehouse_control --return-code-on-test-failure
colcon test-result --verbose
```

### GitHub Actions workflows

- [`.github/workflows/ros2-validation.yml`](.github/workflows/ros2-validation.yml): KPI summary check, clean container build, 988 ROS 2 unit tests, and 3 smoke (or 6 full) physical Gazebo scenarios.
- [`.github/workflows/industry4-telemetry.yml`](.github/workflows/industry4-telemetry.yml): synthetic telemetry negative controls + live ROS 2 → MQTT `recovery_scan_loss` trial.
- [`.github/workflows/industry4-supervision.yml`](.github/workflows/industry4-supervision.yml): Node-RED flow tests, live HTTP dashboard qualification, and Chromium browser replay.

---

## Measurement Evidence

All raw qualification records are stored under [`docs/evidence/`](docs/evidence/) and [`industry4/`](industry4/) with source commits and SHA-256 checksums.

### Route-ordering comparison

| Strategy | Planned distance (3 pickups) | Simulated duration (s) | 100-mission exact optimum | Median build time (μs) |
| --- | ---: | ---: | ---: | ---: |
| FIFO | 32 m | 264.805–267.367 | 4 / 100 | 136.7 |
| NN | 28 m | 234.541–237.472 | 72 / 100 | 462.8 |
| NN + 2-opt | 24 m | 197.582–199.987 | 94 / 100 | 2,292.6 |

### Qualification summary

| Verification suite | Recorded outcome | Evidence record |
| --- | --- | --- |
| ROS 2 regression tests (hosted CI) | 988 / 988 passed (458 planning, 530 control; 0 failures/skips) | [`docs/evidence/full-ci-validation-20261209.json`](docs/evidence/full-ci-validation-20261209.json) |
| Six physical LiDAR scenarios (hosted CI) | 3/3 completions (max 4.90 cm depot error) + 3/3 safe holds; 33,228 physical samples, 0 sampled collisions | [`docs/evidence/industry4-kpis.json`](docs/evidence/industry4-kpis.json) |
| Recovery-fault regression (before/after) | Reduced post-fault nonzero commands from 126 to 0; 5.012 s verified rest | [`docs/evidence/recovery-fault-validation-20261209.json`](docs/evidence/recovery-fault-validation-20261209.json) |
| Live ROS 2 → MQTT observation | 1,378 MQTT messages (5 state, 639 odom, 734 cmd), 0 post-fault nonzero commands, 1,922 physical samples | [`industry4/qualification-20261209.json`](industry4/qualification-20261209.json) |
| Live Node-RED + FlowFuse supervision | 406 HTTP snapshots, 1,382 MQTT messages, 0 rejected, clean `DISCONNECTED` invalidation on broker stop | [`industry4/dashboard/live-qualification-20261209.json`](industry4/dashboard/live-qualification-20261209.json) |
| Browser replay qualification | 1,297 replayed messages, `FAULT` → `STALE` transition, `HTTP 404` on admin endpoint, 0 browser errors | [`industry4/dashboard/browser-qualification-20261209.json`](industry4/dashboard/browser-qualification-20261209.json) |

### Scope and limitations

Simulation evidence uses a known static map, ideal simulated IMU attitude, low-speed planar obstacles (`0.15 m/s` max), and sampled physical clearance checks. It does not claim plant OEE, throughput, energy savings, SLAM, multi-robot coordination, or certified hardware safety.

See [`docs/README.md`](docs/README.md) for the full documentation index. License: [BSD-3-Clause](LICENSE).
