# Industrial Telemetry Layer: ROS 2 → MQTT → Node-RED

This module adds a decoupled, observation-only M2M telemetry and supervision stack on top of the ROS 2 Humble / Gazebo Fortress warehouse CPS without modifying robot motion control or the physical validator.

## IT/OT Separation and Read-Only Supervision

The telemetry bridge (`mqtt_client`) and the optional Node-RED / FlowFuse dashboard are strictly **read-only**: there is no MQTT-to-ROS write mapping, no robot control endpoint, and the Node-RED admin API is disabled (`HTTP 404`). This enforces deliberate IT/OT separation so that supervisory software faults, browser clients, or broker restarts can never bypass or interfere with the safety-critical OT motion controller. All ports remain bound to loopback (`127.0.0.1`) for isolated lab use.

## Component Selection

- **[RWTH Aachen `mqtt_client`](https://github.com/ika-rwth-aachen/mqtt_client) (`2.5.2`):** native ROS 2 Humble package (MIT license) supporting configurable ROS/MQTT QoS and JSON/primitive serialization without writing a custom bridge.
- **[Eclipse Mosquitto](https://mosquitto.org/) (`2.0.11`):** lightweight standard MQTT broker bound to `127.0.0.1:1883`.
- **[Eclipse Paho Python](https://eclipse.dev/paho/clients/python/) (`1.5.1`):** ROS-independent telemetry consumer and JSONL recorder.
- **[Node-RED](https://nodered.org/) + [FlowFuse Dashboard](https://dashboard.flowfuse.com/):** read-only operator visualization with `2 s STALE` and `DISCONNECTED` invalidation gates ([`dashboard/README.md`](dashboard/README.md)).

## Data Path and Topic Mapping

```mermaid
flowchart LR
  C[ROS 2 mission_controller] -->|autonomy_state, cmd_vel| B[mqtt_client]
  O[heading_odometry] -->|imu_odom| B
  B -->|MQTT loopback| M[Mosquitto 2.0.11]
  M --> P[Paho 1.5.1 consumer]
  M --> N[Node-RED + FlowFuse UI]
  P --> J[Live MQTT JSONL]
  G[Independent Gazebo physical validator] --> V[Validated physical JSON]
  J --> K[telemetry_summary.py]
  V --> K
```

| ROS 2 Topic | MQTT Topic | MQTT QoS | Payload |
| --- | --- | ---: | --- |
| `/warehouse/autonomy_state` | `warehouse/telemetry/state` | 1 | State transition string |
| `/warehouse/imu_odom` | `warehouse/telemetry/odometry` | 0 | Odometry JSON with source timestamp |
| `/warehouse/cmd_vel` | `warehouse/telemetry/command` | 1 | Twist JSON (observation only) |

ROS QoS matches existing endpoints; MQTT uses `clean_session: true`, `buffer.size: 0`, and `retained: false`. QoS 1 permits duplicate delivery and QoS 0 permits drops, so this channel is an observation stream rather than a lossless transport or hardware safety proof.

## Reproduction

The overlay builds on top of the root `Containerfile` using [`industry4/Containerfile`](Containerfile) (and [`industry4/dashboard/Containerfile`](dashboard/Containerfile) in `--dashboard` mode). Run from the repository root with rootless Podman (default) or Docker (`CONTAINER_ENGINE=docker`):

```bash
# Headless ROS 2 -> MQTT live trial (recovery_scan_loss)
bash industry4/run_demo.sh

# Live trial with read-only Node-RED / FlowFuse dashboard
WAREHOUSE_DASHBOARD_OPEN=1 bash industry4/run_demo.sh --dashboard

# Docker alternative
CONTAINER_ENGINE=docker bash industry4/run_demo.sh
```

In dashboard mode, open `http://127.0.0.1:1880/dashboard/overview` while the simulation runs. Do not expose the loopback broker or dashboard configuration on shared or production networks.

## Offline Unit Controls

```bash
pytest -v industry4/test_telemetry_summary.py
```

These synthetic negative controls verify that missing odometry, missing state transitions, retained non-fresh records, failed physical validation, missing recovery motion, and post-fault motion commands are all rejected.

## Live Qualification Evidence (2026-12-09)

- **Isolated VPS live MQTT trial ([`qualification-20261209.json`](qualification-20261209.json)):** `1,378` MQTT messages (`5` state, `639` unique odometry timestamps, `734` commands), `127` zero commands after post-fault stop, `0` nonzero post-fault commands, `1,922` independent physical samples, `0` sampled collisions, `5.001 s` verified physical rest, and `0/0/0` (Python/Xvfb/container) exit codes.
- **Hosted GitHub Actions MQTT run ([run `48318392341`](https://github.com/PeterxVarga/var_e9t_warehouse_ipar4/actions/runs/48318392341)):** `1,297` MQTT messages, `1,903` physical samples, `5.013 s` verified rest, `0/0/0` exit codes.
- **Live Node-RED integration ([`dashboard/live-qualification-20261209.json`](dashboard/live-qualification-20261209.json)) & browser replay ([`dashboard/browser-qualification-20261209.json`](dashboard/browser-qualification-20261209.json)):** `406` HTTP snapshots, `1,382` live MQTT messages, `0` rejected messages, `HTTP 404` on disabled admin endpoint, and verified `FAULT` → `STALE` / `DISCONNECTED` state invalidation.
