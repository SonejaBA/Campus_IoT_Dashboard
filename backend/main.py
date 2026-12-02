from fastapi import FastAPI, HTTPException, Query, Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from collections import defaultdict
from overserviced import find_clearings
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware
from supabase import create_client, Client
from dotenv import load_dotenv
from datetime import datetime, timedelta, timezone
from typing import List
import os       # Access environment variables
import json     # Parse sensor registry configuration
import math     # Validate numeric sensor readings

load_dotenv()
# ---------------------------------
# SENSOR CONFIGURATION
# ---------------------------------

# Enable accelerated testing when true.
# Production mode is the default.
TEST_MODE = os.getenv("TEST_MODE", "false").lower() == "true"

# Waste station assigned to the test sensor
TEST_BIN_ID = os.getenv("TEST_BIN_ID")

# Unique identifier of the test sensor
TEST_SENSOR_ID = os.getenv("TEST_SENSOR_ID")

# Waste stream being tested: compost, recycle, or landfill
TEST_CAN_TYPE = os.getenv("TEST_CAN_TYPE")

# Distance in millimeters when the test can is empty
TEST_EMPTY_DISTANCE = os.getenv("TEST_EMPTY_DISTANCE")

# Registered production sensors and their assignments.
# Loaded from environment configuration to avoid hardcoded
# sensor assignments within the telemetry endpoint.
SENSOR_REGISTRY = json.loads(
    os.getenv("SENSOR_REGISTRY", "{}")
)
security = HTTPBearer()

SUPABASE_CLIENT = os.getenv("SUPABASE_CLIENT")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")


supabase: Client = create_client(SUPABASE_CLIENT, SUPABASE_KEY)

app = FastAPI()

default_origins = [
    "http://localhost:5173",    # Standard Vite React port
    "http://127.0.0.1:5500",    # VS Code Live Server
    "http://127.0.0.1:5173",
    "http://localhost:5174",
    "http://10.0.0.73:5173",
    "http://localhost:4173",
]

env_origins = os.getenv("ALLOWED_ORIGINS")

origins = (
    [origin.strip() for origin in env_origins.split(",") if origin.strip()]
    if env_origins
    else default_origins
)

#allows frontend to connect to server
app.add_middleware(
    CORSMiddleware,
    #limit frontend to testcases for now
    allow_origins=origins, 
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

def require_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    token = credentials.credentials
    try:
        user_response = supabase.auth.get_user(token)
        if not user_response.user:
            raise HTTPException(status_code=401, detail="Invalid or expired token.")
        return user_response.user
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=401, detail="Authentication required.")

def require_admin(user=Depends(require_user)):
    profile = (
        supabase.table("profiles")
        .select("role")
        .eq("id", user.id)
        .maybe_single()
        .execute()
    )
    if not profile.data or profile.data.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required.")
    return user

@app.get("/")
def read_root():
    return {"message" : "FastAPI is running! (json)"}

class BinCreate(BaseModel):
    id: int
    lat: float
    long: float
    location: str
    zone: str | None = None

class BinUpdate(BaseModel):
    lat: float
    long: float
    location: str
    zone: str | None = None

# Universal data model for incoming sensor readings.
# Supports both distance-based and percentage-based sensors.
class TelemetryCreate(BaseModel):

    # Unique sensor identifier (numeric or alphanumeric)
    sensor_id: int | str

    # Optional waste station identifier
    bin_id: int | None = None

    # Distance from the sensor to the waste in millimeters
    distance_mm: float | None = None

    # Fill percentage for sensors that calculate fill directly
    fill_percentage: float | None = None

    # Optional remaining sensor battery percentage
    battery_level: int | None = None

# Shared operational thresholds for all sensors
class SensorSettings(BaseModel):

    warning_threshold: int
    critical_threshold: int

class BinDeactivationUpdate(BaseModel):
    is_deactivated: bool

class UserCreate(BaseModel):
    email: str
    password: str
    display_name: str
    role: str = "viewer"


@app.post("/api/bins", dependencies=[Depends(require_admin)])
def create_bin(bin_data: BinCreate):
    try:
        response = (
            supabase
            .table("bins")
            .insert({
                "id": bin_data.id,
                "lat": bin_data.lat,
                "long": bin_data.long,
                "location": bin_data.location,
                "zone": bin_data.zone,
                "fill_level": 0,
                "battery_level": 100,
                "compost": 0,
                "recycle": 0,
                "landfill": 0,
            })
            .execute()
        )
        return response.data[0]

    except Exception as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )
@app.patch("/api/bins/{bin_id}", dependencies=[Depends(require_admin)])
def update_bin(bin_id: int, bin_data: BinUpdate):
    try:
        response = (
            supabase
            .table("bins")
            .update({
                "lat": bin_data.lat,
                "long": bin_data.long,
                "location": bin_data.location,
                "zone": bin_data.zone,
            })
            .eq("id", bin_id)
            .execute()
        )

        if not response.data:
            raise HTTPException(
                status_code=404,
                detail="Bin not found.",
            )

        return response.data[0]

    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

@app.patch("/api/bins/{bin_id}/deactivation" , dependencies=[Depends(require_admin)])
def set_bin_deactivation(
    bin_id: int,
    deactivation: BinDeactivationUpdate,
):
    try:
        response = (
            supabase
            .table("bins")
            .update({
                "is_deactivated": deactivation.is_deactivated,
            })
            .eq("id", bin_id)
            .execute()
        )

        if not response.data:
            raise HTTPException(
                status_code=404,
                detail="Bin not found.",
            )

        return response.data[0]

    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )



@app.delete("/api/bins/{bin_id}", dependencies=[Depends(require_admin)])
def delete_bin(bin_id: int):
    try:
        response = (
            supabase
            .table("bins")
            .delete()
            .eq("id", bin_id)
            .execute()
        )

        if not response.data:
            raise HTTPException(
                status_code=404,
                detail="Bin not found.",
            )

        return {
            "message": "Bin deleted successfully.",
            "id": bin_id,
        }

    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )




@app.get("/api/bins", dependencies=[Depends(require_user)])
def get_bins():
    # Go to the 'bins' table, select all columns (*), and execute the query
    response = supabase.table("bins").select("*").order("id").execute()
    
    # Return just the data portion of the Supabase response
    return response.data

#time range definitions for analytics page
TIME_RANGES = {
    "24h": timedelta(hours=24),
    "7d": timedelta(days=7),
    "30d": timedelta(days=30),
}


@app.get("/api/analytics/{bin_id}", dependencies=[Depends(require_user)])
def get_bin_logs(bin_id: int, time_range: str = "7d"):

    timeDelta = TIME_RANGES.get(time_range) #this variable is used to translate the time the client requests
    
    if timeDelta is None: raise HTTPException(
        status_code=400,
        detail = f"Time range is invalid. Please use {', '.join(TIME_RANGES)}"
    )
    start_time = (datetime.now(timezone.utc) - timeDelta).isoformat()
    
    # Get this bin's latest readings since start_time (this is paged; Supabase caps responses at 1000 rows)

    rows = []
    page_size = 1000
    start = 0

    while True:
        batch = (
            supabase
            .table("telemetry_logs")
            .select("*")
            .eq("bin_id", bin_id)
            .gte("time", start_time)
            .order("time")
            .order("id")
            .range(start, start + page_size - 1)
            .execute()
            .data
        )
        rows.extend(batch)

        if len(batch) < page_size:
            break
        start += page_size

    return rows

SENSOR_FIELDS = ("compost", "recycle", "landfill")


def analyze_sensor_maintenance(bin_id: int):
    response = (
        supabase
        .table("telemetry_logs")
        .select("id,time,compost,recycle,landfill,is_manual")
        .eq("bin_id", bin_id)
        .order("time", desc=True)
        .order("id", desc=True)
        .limit(100)
        .execute()
    )

    # Ignore manual pings when checking whether a sensor is stuck.
    automatic_logs = [
        row for row in response.data
        if row.get("is_manual") is not True
    ]

    sensor_status = {}

    for sensor in SENSOR_FIELDS:
        latest_values = [
            row.get(sensor)
            for row in automatic_logs[:3]
        ]

        sensor_status[sensor] = (
            len(latest_values) == 3
            and all(value is not None for value in latest_values)
            and latest_values[0] == latest_values[1] == latest_values[2]
        )

    return {
        "bin_id": bin_id,
        "needs_maintenance": any(sensor_status.values()),
        "sensors": sensor_status,
        "automatic_readings_checked": min(len(automatic_logs), 3),
    }


@app.get("/api/maintenance/{bin_id}", dependencies=[Depends(require_admin)])
def get_maintenance_status(bin_id: int):
    try:
        return analyze_sensor_maintenance(bin_id)
    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=str(error),
        )


def analyze_all_sensor_maintenance(bin_ids):
    results = {
        bin_id: {
            "bin_id": bin_id,
            "needs_maintenance": False,
            "sensors": {sensor: False for sensor in SENSOR_FIELDS},
            "automatic_readings_checked": 0,
        }
        for bin_id in bin_ids
    }

    if not bin_ids:
        return results

    automatic_logs_by_bin = {bin_id: [] for bin_id in bin_ids}
    page_size = 1000
    start = 0

    while True:
        response = (
            supabase
            .table("telemetry_logs")
            .select("id,bin_id,time,compost,recycle,landfill,is_manual")
            .filter(
                "bin_id",
                "in",
                f"({','.join(str(bin_id) for bin_id in bin_ids)})",
            )
            .order("bin_id")
            .order("time", desc=True)
            .order("id", desc=True)
            .range(start, start + page_size - 1)
            .execute()
        )

        batch = response.data

        for row in batch:
            bin_id = row.get("bin_id")

            if bin_id not in automatic_logs_by_bin:
                continue

            if row.get("is_manual") is True:
                continue

            if len(automatic_logs_by_bin[bin_id]) < 3:
                automatic_logs_by_bin[bin_id].append(row)

        if (
            all(len(logs) >= 3 for logs in automatic_logs_by_bin.values())
            or len(batch) < page_size
        ):
            break

        start += page_size

    for bin_id in bin_ids:
        automatic_logs = automatic_logs_by_bin[bin_id]

        sensor_status = {}

        for sensor in SENSOR_FIELDS:
            latest_values = [
                row.get(sensor)
                for row in automatic_logs[:3]
            ]

            sensor_status[sensor] = (
                len(latest_values) == 3
                and all(value is not None for value in latest_values)
                and latest_values[0] == latest_values[1] == latest_values[2]
            )

        results[bin_id] = {
            "bin_id": bin_id,
            "needs_maintenance": any(sensor_status.values()),
            "sensors": sensor_status,
            "automatic_readings_checked": len(automatic_logs),
        }

    return results


@app.get("/api/maintenance", dependencies=[Depends(require_admin)])
def get_all_maintenance_status(bin_ids: str = ""):
    try:
        if bin_ids.strip():
            requested_bin_ids = [
                int(value.strip())
                for value in bin_ids.split(",")
                if value.strip()
            ]
        else:
            bins_response = supabase.table("bins").select("id").execute()
            requested_bin_ids = [row["id"] for row in bins_response.data]

        return analyze_all_sensor_maintenance(requested_bin_ids)

    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="bin_ids must be a comma-separated list of integers.",
        )

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=str(error),
        )

@app.get("/api/health", dependencies=[Depends(require_user)])
def health_check():
    try:
        supabase.table("bins").select("id").limit(1).execute()
        return {
            "status": "online",
            "database": "connected"
        }
    except Exception:
        raise HTTPException(
            status_code=503,
            detail={
                "status": "offline",
                "database": "disconnected"
            }
        )


# Export telemetry data
@app.get("/api/export/telemetry", dependencies=[Depends(require_admin)])
def export_telemetry(bin_id: int | None = None):
    # This function will return the full telemetry history for the CSV report.
    # Giving the function a bin_id will allow us to view history of a specific bin.

    # We have to use bins table instead of the telemetry_logs table to get the location.
    bins_response = supabase.table("bins").select("id, location").execute()
    locations = {b["id"]: b["location"] for b in bins_response.data}

    rows = []
    page_size = 1000 # According to Supabase documention, max number of rows you can return is 1000
    start = 0

    while True:
        query = (
            supabase.table("telemetry_logs")
            .select("*")
            .order("time")
            .order("id")
            .range(start, start + page_size - 1)
        )
        if bin_id is not None:
            query = query.eq("bin_id", bin_id)

        batch = query.execute().data
        rows.extend(batch)

        if len(batch) < page_size:
            break
        start += page_size

    for row in rows:
        row["location"] = locations.get(row["bin_id"], "")

    return rows
    
# ticket 44 Reset Endpoint
@app.post("/api/bins/{bin_id}/reset", dependencies=[Depends(require_admin)])
async def reset_bin_status(bin_id: int):
    try:
        last_log = (
            supabase.table("telemetry_logs")
            .select("battery_level")
            .eq("bin_id", bin_id)
            .order("time", desc=True)
            .limit(1)
            .execute()
        )

        previous_battery = 0
        if last_log.data and len(last_log.data) > 0:
            previous_battery = last_log.data[0].get("battery_level", 0)

        log_response = supabase.table("telemetry_logs").insert({
            "bin_id": bin_id,
            "compost": 0,
            "landfill": 0,
            "recycle": 0,
            "fill_level": 0,
            "battery_level": previous_battery,
            "is_manual": True
        }).execute()

        return {
            "message": f"Bin {bin_id} successfully reset via telemetry log",
            "data": log_response.data
        }
    except Exception as e:
        print(f"Error resetting bin: {e}")
        raise HTTPException(status_code=500, detail=str(e))

    
# Receive real sensor readings from Dragino

# ---------------------------------
# SHARED SENSOR THRESHOLDS
# ---------------------------------

# Retrieve current operational thresholds
@app.get("/api/sensor-settings")
def get_sensor_settings():

    response = (
        supabase.table("sensor_settings")
        .select("warning_threshold, critical_threshold")
        .eq("id", 1)
        .limit(1)
        .execute()
    )

    if not response.data:
        raise HTTPException(
            status_code=404,
            detail="Sensor settings not found"
        )

    return response.data[0]


# Update operational thresholds (administrators only)
@app.patch(
    "/api/sensor-settings",
    dependencies=[Depends(require_admin)]
)
def update_sensor_settings(data: SensorSettings):

    # Validate threshold ranges
    if not 0 <= data.warning_threshold < data.critical_threshold <= 100:
        raise HTTPException(
            status_code=400,
            detail="Invalid threshold values"
        )

    # Save shared thresholds to Supabase
    response = (
        supabase.table("sensor_settings")
        .update({
            "warning_threshold": data.warning_threshold,
            "critical_threshold": data.critical_threshold
        })
        .eq("id", 1)
        .execute()
    )

    if not response.data:
        raise HTTPException(
            status_code=404,
            detail="Sensor settings not found"
        )

    return response.data[0]

# ---------------------------------
# UNIVERSAL SENSOR TELEMETRY API
# ---------------------------------

@app.post("/api/telemetry")
def receive_telemetry(data: TelemetryCreate):

    try:

        # Convert sensor ID to a consistent string format
        sensor_id = str(data.sensor_id)

        # ---------------------------------
        # TEST / PRODUCTION MODE
        # ---------------------------------

        if TEST_MODE:

            # Only accept the configured test sensor
            if sensor_id != TEST_SENSOR_ID:
                raise HTTPException(
                    status_code=400,
                    detail="Sensor is not assigned to test mode"
                )

            # Retrieve test assignments from .env
            bin_id = int(TEST_BIN_ID)
            can_type = TEST_CAN_TYPE
            empty_distance = float(TEST_EMPTY_DISTANCE)

        else:

            # Retrieve registered production sensor
            sensor = SENSOR_REGISTRY.get(sensor_id)

            if sensor is None:
                raise HTTPException(
                    status_code=404,
                    detail="Sensor is not registered"
                )

            # Retrieve station assignment and calibration
            bin_id = int(sensor["bin_id"])
            can_type = sensor["can_type"]
            empty_distance = sensor.get("empty_distance_mm")

        # Verify that the requested station matches
        # the configured sensor assignment
        if data.bin_id is not None and data.bin_id != bin_id:
            raise HTTPException(
                status_code=400,
                detail="Sensor does not belong to this station"
            )

        # Validate assigned waste stream
        if can_type not in ("compost", "recycle", "landfill"):
            raise HTTPException(
                status_code=400,
                detail="Invalid waste stream"
            )

        # ---------------------------------
        # VALIDATE SENSOR MEASUREMENT
        # ---------------------------------

        # Require exactly one measurement type
        if (
            (data.distance_mm is None)
            == (data.fill_percentage is None)
        ):
            raise HTTPException(
                status_code=400,
                detail="Provide either distance or fill percentage"
            )

        # Sensors that report fill percentage directly
        if data.fill_percentage is not None:

            if (
                not math.isfinite(data.fill_percentage)
                or not 0 <= data.fill_percentage <= 100
            ):
                raise HTTPException(
                    status_code=400,
                    detail="Invalid fill percentage"
                )

            sensor_fill = round(data.fill_percentage)

        # Sensors that report distance
        else:

            if (
                not math.isfinite(data.distance_mm)
                or data.distance_mm <= 0
            ):
                raise HTTPException(
                    status_code=400,
                    detail="Invalid distance reading"
                )

            # Validate sensor calibration
            if empty_distance is None:
                raise HTTPException(
                    status_code=500,
                    detail="Sensor calibration is missing"
                )

            empty_distance = float(empty_distance)

            if (
                not math.isfinite(empty_distance)
                or empty_distance <= 0
            ):
                raise HTTPException(
                    status_code=500,
                    detail="Invalid sensor calibration"
                )

            # Convert distance into fill percentage
            sensor_fill = round(
                max(0, min(100,
                    (empty_distance - data.distance_mm)
                    / empty_distance * 100
                ))
            )

        # Validate optional battery percentage
        if data.battery_level is not None:
            if not 0 <= data.battery_level <= 100:
                raise HTTPException(
                    status_code=400,
                    detail="Invalid battery percentage"
                )

        # ---------------------------------
        # RETRIEVE CURRENT STATION DATA
        # ---------------------------------

        response = (
            supabase.table("bins")
            .select("*")
            .eq("id", bin_id)
            .limit(1)
            .execute()
        )

        if not response.data:
            raise HTTPException(
                status_code=404,
                detail=f"Station {bin_id} not found"
            )

        current = response.data[0]

        # Preserve readings from other waste streams
        waste_streams = {
            "compost": current.get("compost") or 0,
            "recycle": current.get("recycle") or 0,
            "landfill": current.get("landfill") or 0
        }

        # Update only the can assigned to this sensor
        waste_streams[can_type] = sensor_fill

        # Overall station status uses the fullest can
        fill_level = max(waste_streams.values())

        # Preserve existing battery level if none provided
        battery = (
            data.battery_level
            if data.battery_level is not None
            else current.get("battery_level", 100)
        )

        # ---------------------------------
        # SAVE TELEMETRY HISTORY
        # ---------------------------------

        log = {
            "bin_id": bin_id,
            "compost": waste_streams["compost"],
            "recycle": waste_streams["recycle"],
            "landfill": waste_streams["landfill"],
            "fill_level": fill_level,
            "battery_level": battery,
            "time": datetime.now(timezone.utc).isoformat()
        }

        result = (
            supabase.table("telemetry_logs")
            .insert(log)
            .execute()
        )

        # ---------------------------------
        # TERMINAL OUTPUT
        # ---------------------------------

        print(f"Station: {bin_id}")
        print(f"Sensor: {sensor_id}")
        print(f"Can: {can_type}")
        print(f"Sensor fill: {sensor_fill}%")
        print(f"Compost: {waste_streams['compost']}%")
        print(f"Recycle: {waste_streams['recycle']}%")
        print(f"Landfill: {waste_streams['landfill']}%")
        print(f"Overall station fill: {fill_level}%")
        print(f"Test mode: {TEST_MODE}")

        # ---------------------------------
        # RETURN SENSOR RESPONSE
        # ---------------------------------

        return {
            "status": "saved",
            "test_mode": TEST_MODE,
            "bin_id": bin_id,
            "sensor_id": sensor_id,
            "can_type": can_type,
            "sensor_fill": sensor_fill,
            "distance_mm": data.distance_mm,
            "compost": waste_streams["compost"],
            "recycle": waste_streams["recycle"],
            "landfill": waste_streams["landfill"],
            "fill_level": fill_level,
            "data": result.data
        }

    except HTTPException:
        raise

    except Exception as error:
        print(f"Telemetry error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Unable to process telemetry"
        )

@app.get("/api/overserviced", dependencies=[Depends(require_admin)])
def get_overserviced_bins(
    days: int = Query(7, ge=1, le=30),               # how far back to look
    min_drop: int = Query(20, ge=1, le=100),         # smallest drop that counts as a pickup
    max_fill_before: int = Query(50, ge=1, le=100),  # pickup only counts if the bin was under this
    min_events: int = Query(4, ge=1, le=50),         # 4 = "more than 3 times"
):
    # Only look at readings from the last `days` days
    since = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")

    bins_response = supabase.table("bins").select("id, location").execute()
    locations = {b["id"]: b["location"] for b in bins_response.data}

    rows = []
    page_size = 1000
    start = 0
    while True:
        batch = (
            supabase.table("telemetry_logs")
            .select("id, bin_id, fill_level, time")
            .gte("time", since)
            .order("bin_id")
            .order("time")
            .order("id")
            .range(start, start + page_size - 1)
            .execute()
            .data
        )
        rows.extend(batch)
        if len(batch) < page_size:
            break
        start += page_size

    # Group readings by bin (rows are already in time order within each bin)
    readings_by_bin = defaultdict(list)
    for row in rows:
        readings_by_bin[row["bin_id"]].append(row)

    flagged = []
    for bin_id, readings in readings_by_bin.items():
        events = find_clearings(readings, min_drop, max_fill_before)
        if len(events) >= min_events:
            flagged.append({
                "bin_id": bin_id,
                "location": locations.get(bin_id, ""),
                "event_count": len(events),
                "events": events,
            })

    flagged.sort(key=lambda b: b["event_count"], reverse=True)

    return {
        "params": {
            "days": days,
            "min_drop": min_drop,
            "max_fill_before": max_fill_before,
            "min_events": min_events,
        },
        "bins": flagged,
    }


@app.post("/api/users", dependencies=[Depends(require_admin)])
def create_user(user_data: UserCreate):
    try:
        # Create the user in Supabase Auth
        # Requires the user to have atleast 6 characters in their password, otherwise it will throw an error.
        new_user = supabase.auth.admin.create_user({
            "email": user_data.email,
            "password": user_data.password,
            "email_confirm": True
        })
        
        # The trigger will auto-create the public.profiles row. 
        # We immediately update it with their real name and assigned role.
        supabase.table("profiles").update({
            "display_name": user_data.display_name,
            "role": user_data.role,
            "requested_access": False
        }).eq("id", new_user.user.id).execute()
        
        return {"status": "success", "user_id": new_user.user.id}
    except Exception as error:
        raise HTTPException(status_code=400, detail=str(error))

@app.delete("/api/users/{target_user_id}", dependencies=[Depends(require_admin)])
def delete_user(target_user_id: str, current_user=Depends(require_admin)):
    # Prevent the active admin from accidentally deleting themselves
    if current_user.id == target_user_id:
        raise HTTPException(status_code=400, detail="You cannot delete your own active account.")
    
    try:
        # Deleting from Auth automatically cascades and deletes the public.profiles row
        supabase.auth.admin.delete_user(target_user_id)
        return {"status": "success"}
    except Exception as error:
        raise HTTPException(status_code=400, detail=str(error))

@app.post("/api/bins/batch", dependencies=[Depends(require_admin)])
def create_bins_batch(bins_data: List[BinCreate]):
    try:
        # Convert Pydantic models to a list of dictionaries
        new_bins = [bin.model_dump(exclude_unset=True) for bin in bins_data]
        
        # Supabase handles bulk inserts automatically when passed a list
        response = supabase.table("bins").insert(new_bins).execute()
        
        return {"status": "success", "inserted": len(response.data)}
    except Exception as error:
        raise HTTPException(status_code=500, detail=str(error))