# Documentation Index

Start with the [project README](../README.md) for the system architecture, container quick start, CI overview, and summary KPIs.

## Core System Documentation

| Document | Contents |
| --- | --- |
| [System architecture and interfaces](system.md) | Warehouse graph, planning algorithms, controller, ROS 2 topics, services, QoS, and TF |
| [Usage and reproduction](usage.md) | Container build, interactive launches, launch arguments, and ROS 2 regression suite |
| [LiDAR obstacle handling](autonomous-obstacles.md) | One-command validation, scan gates, mid-edge recovery, replanning, and operating limits |
| [Industry 4.0 CPS analysis](industry4.md) | CPS component model, behavioral state machine, requirements traceability, and KPI summary |
| [Industrial telemetry (`industry4/`)](../industry4/README.md) | One-way ROS 2 → MQTT bridge, loopback Mosquitto broker, and read-only Node-RED supervision |
| [Validation and results](validation.md) | Physical simulation campaigns, CI qualification tables, and scope limits |
| [Ordering benchmark](ordering-comparison.md) | FIFO, NN, and NN + 2-opt graph-planning benchmark and reproduction |

## Manual Closure & Subsystem Verification

- [Integrated manual closure example](integrated-warehouse-demo.md)
- [Manual closure service contract](mission-closures.md) and [closure validation](mission-closures-validation.md)
- [IMU heading odometry integration](imu-odometry-integration.md) and [estimator shutdown validation](imu-estimator-shutdown.md)
- [Wheel odometry diagnostics](odometry-diagnostics.md) and [route-following validation](route-following-validation.md)
- [Mission execution](mission-execution-validation.md), [pause](mission-pause-validation.md), and [resume](mission-resume-validation.md) validation
- [Manual demonstration summary](final-validation.md)

## Machine-Readable Evidence

All raw qualification JSON records are stored in [`docs/evidence/`](evidence/):

- [`evidence/industry4-kpis.json`](evidence/industry4-kpis.json) — reproducible offline KPI summary
- [`evidence/full-ci-validation-20261209.json`](evidence/full-ci-validation-20261209.json) — complete 6-scenario hosted CI qualification
- [`evidence/recovery-fault-validation-20261209.json`](evidence/recovery-fault-validation-20261209.json) — before/after recovery scan-loss regression evidence
- [`evidence/ci-validation-20261209.json`](evidence/ci-validation-20261209.json) — hosted CI smoke qualification
- [`evidence/one-command-validation-20261209.json`](evidence/one-command-validation-20261209.json) — one-command container validation record
- [`evidence/navigation-final-results.json`](evidence/navigation-final-results.json) & [`evidence/navigation-validation-20261208.json`](evidence/navigation-validation-20261208.json) — isolated and graphical obstacle navigation records
- [`evidence/imu-odometry-integration-results.json`](evidence/imu-odometry-integration-results.json), [`evidence/odometry-diagnostics-results.json`](evidence/odometry-diagnostics-results.json), [`evidence/route-following-validation-results.json`](evidence/route-following-validation-results.json), [`evidence/mission-execution-results.json`](evidence/mission-execution-results.json) — subsystem numerical records
