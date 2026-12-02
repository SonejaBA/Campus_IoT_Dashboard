# Campus IoT Bin Dashboard

A real-time web dashboard for monitoring campus waste bin fill levels, battery statuses, and sensor health. Built for the Sacramento State Office of Sustainability using React, FastAPI, Supabase, and simulated IoT telemetry pipelines.

## Overview & Architecture

The application processes time-series telemetry data through a FastAPI middleware layer and a Supabase (PostgreSQL + Auth + Realtime) backend, surfacing live operational insights to campus staff.

- **Frontend:** React 19, Vite, Tailwind CSS, React-Leaflet, Recharts, React Router
- **Backend API:** Python, FastAPI, Uvicorn, Pydantic
- **Database & Auth:** Supabase (PostgreSQL, Row-Level Security, Realtime WebSockets)
- **IoT Simulators:** Python (`backend/scripts/simulator.py`, `backend/scripts/logical_telemetry.py`)

## Key Features

- **Interactive Campus Map (`/`):** Real-time bin markers color-coded by fill level, with location/ID search, zone filtering (`Zone A`, `Zone B`), waste-stream filtering (`Compost`, `Recycle`, `Landfill`, or highest), linear-regression time-to-full predictions, and optional admin "Mark Emptied" resets.
- **Analytics (`/analytics` — Admin):** Campus-wide KPI summary cards, historical multi-stream area charts (`24h`, `7d`, `30d`), current bin capacity breakdown, overserviced bin detection, and CSV telemetry exports (all bins or single bin).
- **Maintenance (`/maintenance` — Admin):** Full bin lifecycle management (add, edit, deactivate/reactivate, delete), bulk CSV import, and automated stuck-sensor health checks.
- **Users & Access Management (`/users` — Admin):** Admin-only account provisioning, role management (`admin` / `viewer`), user deletion, and pending admin access request approvals.
- **Synced Settings (`/settings`):** Account-synced preferences for fill/battery alert thresholds, visible zones, dashboard tools, browser notifications, and visual themes.

## Database Schema

| Table | Purpose | Key Columns |
| --- | --- | --- |
| `bins` | Current bin state rendered on the map and maintenance directory | `id`, `lat`, `long`, `fill_level`, `battery_level`, `time`, `location`, `compost`, `recycle`, `landfill`, `zone`, `is_deactivated` |
| `telemetry_logs` | Time-series historical sensor readings | `id`, `bin_id`, `fill_level`, `battery_level`, `time`, `compost`, `recycle`, `landfill`, `is_manual` |
| `profiles` | User roles, display names, access requests, and synced preferences | `id`, `email`, `role`, `created_at`, `display_name`, `requested_access`, `settings` |

> **Database Automations:**
> - An `AFTER INSERT` trigger on `telemetry_logs` automatically updates `fill_level`, `battery_level`, `compost`, `recycle`, `landfill`, and `time` on the matching row in `bins`.
> - New user accounts are automatically assigned a `profiles` row with a default `viewer` (non-admin) role.
> - Default values on `bins` initialize new sensor columns (`fill_level`, `compost`, `recycle`, `landfill` to `0`, and `battery_level` to `100`).

## Prerequisites

- **Node.js** (v18+ recommended)
- **Python** (v3.10+ recommended)

## Environment Setup

Create two `.env` files locally before running the services (both are gitignored):

### 1. Frontend (`frontend/.env`)

```env
VITE_SUPABASE_CLIENT=your_supabase_project_url
VITE_SUPABASE_ANON_KEY=your_supabase_anon_key
VITE_API_URL=http://127.0.0.1:8000
```

### 2. Backend (`backend/.env`)

```env
SUPABASE_CLIENT=your_supabase_project_url
SUPABASE_KEY=your_supabase_service_role_key
# Optional: comma-separated list of allowed CORS origins (defaults to local Vite ports if omitted)
ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

---

## Setup & Running the Project

### 1. Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

The frontend dev server will run at `http://localhost:5173`.

### 2. Backend Setup

Navigate to the `backend` directory and create a virtual environment:

```bash
cd backend
```

- **macOS / Linux:**
  ```bash
  python3 -m venv venv
  source venv/bin/activate
  ```
- **Windows (Command Prompt / PowerShell):**
  ```bash
  python -m venv venv
  .\venv\Scripts\activate
  ```

> **Note:** Confirm `(venv)` appears at the start of your terminal prompt before installing packages.

Install Python dependencies and start the FastAPI server:

```bash
pip install fastapi uvicorn supabase python-dotenv
uvicorn main:app --reload
```

The API server will run at `http://127.0.0.1:8000`.

### 3. Running Backend Tests

```bash
cd backend
python test_overserviced.py
```

---

## Bulk CSV Bin Import Format

Admins can bulk-import bins from the **Maintenance** page using a `.csv` file with the following 5-column structure (the header row is skipped automatically):

```csv
id,location,lat,long,zone
101,Library Entrance,38.5598,-121.4235,A
102,University Union,38.5592,-121.4229,B
103,Science Hall,38.5605,-121.4241,
```

- `zone` accepts `A`, `B`, or a blank value (stored as `Unassigned`).