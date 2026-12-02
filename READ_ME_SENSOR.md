# Physical Sensor Integration

## Overview

The Campus IoT Dashboard supports physical waste-bin sensors through a sensor-agnostic telemetry API. The current hardware integration uses a Dragino DDS04 connected through Bluetooth Low Energy (BLE).

## Features

- Physical sensor communication through Bluetooth.
- Universal telemetry API supporting different compatible sensors.
- Distance-to-fill percentage conversion.
- Individual compost, recycling and landfill monitoring.
- Adaptive sensor sampling.
- Real-time dashboard updates.
- Configurable sensor registration and test mode.
- Stable map navigation during incoming telemetry updates.

## Architecture

Physical Sensor → Sensor Adapter → FastAPI → Supabase → React Dashboard

## Installation

Install the required sensor adapter dependencies:

```bash
pip install bleak requests python-dotenv
```

Follow the main project README for backend and frontend installation.

## Test Configuration

Add the following variables to the existing `backend/.env` file:

```ini
TEST_MODE=true
TEST_BIN_ID=128
TEST_SENSOR_ID=2
TEST_CAN_TYPE=landfill
TEST_EMPTY_DISTANCE=1500
SENSOR_REGISTRY={}
```

Do not remove existing Supabase credentials or commit the `.env` file.

Test mode currently writes to the existing database. Use only the designated test station.

## Running the Sensor

1. Start the backend.
2. Start the frontend.
3. Enable Bluetooth.
4. Disconnect the Dragino from DeviceTool.
5. Run the following command from the project root:

```bash
python3 backend/scripts/dragino_ble.py
```

6. Enter the Dragino AT PIN when prompted.
7. Select Bin 128 on the dashboard.
8. Change the measured distance to demonstrate live fill-level updates and adaptive sampling.

Press Ctrl+C to stop the sensor adapter.

## Adaptive Sampling

| Status | Threshold | Test Interval | Production Interval |
|---|---|---|---|
| Normal | Below 60% | 10 seconds | 4 hours |
| Warning | 60–79% | 10 seconds | 4 hours |
| Critical | 80–100% | 5 seconds | 10 minutes |

Adaptive sampling reduces unnecessary measurements when waste levels are low and increases measurement frequency when capacity becomes critical.

The adapter currently uses its own `DEMO_MODE` variable and configured thresholds.

## Universal Telemetry API

Endpoint:

```text
POST /api/telemetry
```

Distance-based sensor example:

```json
{
    "sensor_id": 2,
    "bin_id": 128,
    "distance_mm": 450
}
```

Percentage-based sensor example:

```json
{
    "sensor_id": 2,
    "bin_id": 128,
    "fill_percentage": 70,
    "battery_level": 95
}
```

Each request must contain either a distance measurement or a fill percentage, but not both.

## Integrating Additional Sensors

The backend is designed to support different compatible sensor manufacturers and communication protocols.

Additional sensors require registration and a compatible adapter or direct HTTP communication.

Example production sensor registry:

```ini
SENSOR_REGISTRY={"101":{"bin_id":128,"can_type":"compost","empty_distance_mm":1500}}
```

Production registration requires `TEST_MODE=false` and corresponding adapter configuration.

## Fill-Level Processing

The backend updates the individual waste stream assigned to the sensor while preserving the other stored waste-stream readings.

The highest fill percentage determines the overall station fill level. Individual sensor fill percentages determine adaptive sampling behavior.

## Development Status

**Tested functionality:**

- Physical Dragino communication.
- Telemetry transmission and storage.
- Live dashboard updates.
- Adaptive sampling.
- Map stability during incoming readings.

**Pending development:**

- Shared dashboard-controlled thresholds.
- Supabase sensor_settings table and permissions.
- Centralized adapter configuration.
- Production sensor authentication.
- Concurrent multi-sensor testing.
- Long-duration battery performance testing.

## Development Branch

```text
feature/shared-sensor-thresholds
```

The current implementation has been tested with the physical Dragino sensor. Additional hardware integration and production deployment require further validation.
