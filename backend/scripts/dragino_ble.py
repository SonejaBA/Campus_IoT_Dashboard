import asyncio
import re
import getpass
import requests

from bleak import BleakScanner, BleakClient

# ---------------------------------
# CONFIGURATION
# ---------------------------------

DRAGINO_ID = "A84041131F5DD3A8"

NOTIFY_UUID = "0000ffe1-0000-1000-8000-00805f9b34fb"
WRITE_UUID = "0000ffe1-0000-1000-8000-00805f9b34fb"
API_URL = "http://127.0.0.1:8000/api/telemetry"

BIN_ID = 128
SENSOR_ID = 2

DEMO_MODE = True #False for original, True for demo mode

WARNING_THRESHOLD = 60
CRITICAL_THRESHOLD = 80

NORMAL_INTERVAL = 4 * 60 * 60 # 4 HOURS
WARNING_INTERVAL = 60 * 60    # 1  hours
CRITICAL_INTERVAL = 10 * 60   # 10 minutes

if DEMO_MODE:
    NORMAL_INTERVAL = 10        # 30 SEC
    WARNING_INTERVAL = 10       # 15 seconds
    CRITICAL_INTERVAL = 5       # 5 seconds
SEND_TO_API = True

# ---------------------------------
# BLUETOOTH CONNECTION
# ---------------------------------

async def find_dragino():
    print("Searching for Dragino DDS04 (press the button on the Dragino now)...")

    device = await BleakScanner.find_device_by_filter(
        lambda d, ad: bool(d.name and DRAGINO_ID.lower() in d.name.lower()),
        timeout=30.0
    )

    if device:
        print(f"Found Dragino: {device.name} ({device.address})")

    return device


# ---------------------------------
# PARSE SENSOR READING
# ---------------------------------

def extract_distance(message):
    pattern = rf"(?:^|,)\s*{SENSOR_ID}:(\d+)\s*mm"

    match = re.search(pattern, message)

    if not match:
        return None

    distance = int(match.group(1))

    if distance == 0 or distance == 65535:
        print("Invalid sensor reading ignored")
        return None

    return distance

# ---------------------------------
# ADAPTIVE SENSOR SAMPLING
# ---------------------------------

def get_read_interval(fill_level):

    # Critical: increase sampling frequency
    if fill_level >= CRITICAL_THRESHOLD:
        print("CRITICAL MODE ACTIVATED")
        return CRITICAL_INTERVAL

    # Warning: maintain normal sampling frequency
    elif fill_level >= WARNING_THRESHOLD:
        print("WARNING MODE ACTIVATED")
        return NORMAL_INTERVAL

    # Normal: maintain normal sampling frequency
    else:
        print("NORMAL MODE ACTIVATED")
        return NORMAL_INTERVAL

# ---------------------------------
# SEND TO FASTAPI
# ---------------------------------

def send_to_api(distance):
    payload = {
        "bin_id": BIN_ID,
        "sensor_id": SENSOR_ID,
        "distance_mm": distance
    }

    try:
        response = requests.post(
            API_URL,
            json=payload,
            timeout=5
        )

        response.raise_for_status()

        result = response.json()

        fill_level = result.get("sensor_fill")

        print("Sent to FastAPI successfully!")
        print("Sensor fill:", fill_level, "%")

        return fill_level

    except requests.RequestException as error:
        print("FastAPI error:", error)
        if error.response is not None:
            print("FastAPI detail:", error.response.text)
        return None


# ---------------------------------
# MAIN PROGRAM
# ---------------------------------

async def main():
    pin = getpass.getpass("Enter Dragino AT PIN: ")
    
    device = await find_dragino()

    if device is None:
        print("Dragino not found.")
        print("Activate Bluetooth and disconnect DeviceTool.")
        return

    

    print("Connecting to Dragino...")

    async with BleakClient(device, timeout=20) as client:

        print("Connected:", client.is_connected)

        buffer = ""
        authenticated = False
        reading_event = asyncio.Event()
        auth_event = asyncio.Event()

        def notification_handler(sender, data):
            nonlocal buffer, authenticated

            message = data.decode(
                "utf-8",
                errors="replace"
            )

            print("Dragino:", message.strip())

            buffer += message

            if "Correct Password" in buffer:
                authenticated = True
                auth_event.set()

            if "Incorrect Password" in buffer:
                auth_event.set()

            if extract_distance(buffer) is not None:
                reading_event.set()

        await client.start_notify(
            NOTIFY_UUID,
            notification_handler
        )

        # Authenticate
        await client.write_gatt_char(
            WRITE_UUID,
            (pin + "\r\n").encode("utf-8"),
            response=False
        )

        try:
            await asyncio.wait_for(
                auth_event.wait(),
                timeout=10
            )
        except asyncio.TimeoutError:
            print("No password confirmation received.")

        if not authenticated:
            print("Authentication not confirmed.")
            return

        print("Authentication successful!")

        # Repeated sensor readings
        
        read_interval = NORMAL_INTERVAL

        while client.is_connected:

            buffer = ""
            reading_event.clear()

            print("\nRequesting Sensor 2 reading...")

            await client.write_gatt_char(
                WRITE_UUID,
                b"AT+GETSENSORVALUE=0\r\n",
                response=False
            )

            try:
                await asyncio.wait_for(
                    reading_event.wait(),
                    timeout=15
                )

                distance = extract_distance(buffer)

                if distance is not None:
                    print(f"Sensor 2 distance: {distance} mm")

                    if SEND_TO_API:
                        fill_level = await asyncio.to_thread(
                            send_to_api,
                            distance
                        )

                        if isinstance(fill_level, (int, float)):
                            if 0 <= fill_level <= 100:
                                read_interval = get_read_interval(fill_level)

            except asyncio.TimeoutError:
                print("No valid distance received.")

            print(f"Next reading in {read_interval} seconds")

            await asyncio.sleep(read_interval)

        await client.stop_notify(NOTIFY_UUID)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nStopped by user.")
