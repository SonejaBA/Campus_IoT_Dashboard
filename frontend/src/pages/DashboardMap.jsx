import { useState, useRef } from "react";
import { MapContainer, TileLayer, Marker, Popup } from "react-leaflet";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { Filter, ChevronDown, Layers, Search, X } from "lucide-react";
import CurrentCapacityChart from "../components/charts/CurrentCapacityChart";
import { useSettings } from "../components/context/SettingsContext";
import FillLevelPredictor from "../components/FillLevelPredictor";
import { MapFlyController } from "../components/MapFlyController";
import { authFetch } from "../services/supabaseClient";
import { useAuth } from "../components/context/AuthContext";

const fullColor = "bg-red-500";
const mediumColor = "bg-amber-500";
const lowColor = "bg-emerald-500";

const defaultCenter = [38.5597502210662, -121.42347776852866];
const mapBounds = [
  [38.58174508566836, -121.39246728514956], //south west
  [38.53925609277763, -121.44668666987675], //north east
];

// Returns the fill level the map should use for a bin, based on the
// selected waste stream. "highest" uses the bin's overall fill_level.
const getStreamFill = (bin, wasteStream) => {
  const value = wasteStream === "highest" ? bin.fill_level : bin[wasteStream];
  return Number(value ?? 0);
};

const createBinIcon = (fillLevel) => {
  const colorClass =
    fillLevel >= 80 ? fullColor : fillLevel >= 50 ? mediumColor : lowColor;

  return L.divIcon({
    className: "bg-transparent",
    html: `<div
                class= "h-4 w-4 ${colorClass} rounded-full border-2 border-slate-700 shadow-md transition-transform  hover:scale-250"
                >
               </div>`,
    iconSize: [16, 16],
    iconAnchor: [8, 8],
  });
};

const getRelativeTime = (timeString) => {
  if (!timeString) return "No data";

  const then = new Date(timeString);
  const now = new Date();
  const secondsAgo = Math.floor((now - then) / 1000);

  if (secondsAgo < 60) return `${secondsAgo}s ago`;

  const minutesAgo = Math.floor(secondsAgo / 60);
  if (minutesAgo < 60) return `${minutesAgo}m ago`;

  const hoursAgo = Math.floor(minutesAgo / 60);
  if (hoursAgo < 24) return `${hoursAgo}h ago`;

  const daysAgo = Math.floor(hoursAgo / 24);
  return `${daysAgo}d ago`;
};

const filterOptions = [
  { value: "all", label: "All bins" },
  { value: "green", label: "Green (0–49%)" },
  { value: "yellow", label: "Yellow (50–79%)" },
  { value: "red", label: "Red (80–100%)" },
];

const wasteStreamOptions = [
  { value: "highest", label: "Highest fill level" },
  { value: "landfill", label: "Landfill" },
  { value: "compost", label: "Compost" },
  { value: "recycle", label: "Recycle" },
];

// Reusable dropdown used by both the waste stream and color filters.
function DropdownFilter({ options, activeValue, onSelect, icon: Icon, title }) {
  const [isOpen, setIsOpen] = useState(false);
  const activeLabel = options.find((o) => o.value === activeValue).label;

  return (
    <div className="relative">
      <button
        onClick={() => setIsOpen(!isOpen)}
        title={title}
        className="flex
        h-10
        items-center
        gap-2
        whitespace-nowrap
        bg-[var(--bg-card)]
        text-sm
        text-[var(--text-primary)]
        px-4
        rounded-lg
        cursor-pointer
        shadow-[var(--shadow-card)]
        backdrop-blur-[var(--backdrop-blur-light)]"
      >
        <Icon size={16} className="shrink-0" />
        {activeLabel}
        <ChevronDown
          size={14}
          className={
            isOpen
              ? "shrink-0 rotate-180 transition-transform"
              : "shrink-0 transition-transform"
          }
        />
      </button>

      {isOpen && (
        <div
          className="absolute
        right-0
        top-full
        mt-2
        min-w-full
        bg-[var(--bg-card)]
        text-sm
        text-[var(--text-primary)]
        rounded-lg
        shadow-[var(--shadow-card)]
        backdrop-blur-[var(--backdrop-blur-light)]
        overflow-hidden
        p-2
        whitespace-nowrap"
        >
          {options.map((option) => (
            <button
              key={option.value}
              onClick={() => {
                onSelect(option.value);
                setIsOpen(false);
              }}
              className="
                block
                w-full
                text-left
                px-4
                py-2
                rounded-lg
                hover:bg-[var(--bg-hover)]
                hover:[border:var(--border-hover)]
              "
            >
              {option.label}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

function DashboardMap({ bins }) {
  const [activeFilter, setActiveFilter] = useState("all");
  const [wasteStream, setWasteStream] = useState("highest");
  const [isResetting, setIsResetting] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const { settings } = useSettings();
  const mapRef = useRef(null);
  const { isAdmin } = useAuth();

  const activeStream = settings.enabledWasteStreamFilter
    ? wasteStream
    : "highest";
  const activeSearch = settings.enabledLocationSearch
    ? searchQuery.trim().toLowerCase()
    : "";

  // Function to reset a bin from the map view
  const handleResetFromMap = async (binId) => {
    if (isResetting) return;
    setIsResetting(true);
    try {
      // Change http://localhost:8000 to match your actual backend port if it's different
      const backendUrl =
        import.meta.env.VITE_API_URL || "http://localhost:8000";

      const response = await authFetch(
        `${backendUrl}/api/bins/${binId}/reset`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
        },
      );

      if (!response.ok) {
        const errData = await response.json();
        throw new Error(errData.detail || "Failed to reset bin.");
      }
      mapRef.current?.closePopup();
    } catch (error) {
      console.error("Error resetting bin from map:", error);
      alert(error.message || "Failed to reset bin.");
    } finally {
      setIsResetting(false);
    }
  };

  const zoneFilteredBins = (bins ?? []).filter((bin) => {
    if (bin.is_deactivated === true) return false;
    if (
      bin.lat == null ||
      bin.long == null ||
      Number.isNaN(Number(bin.lat)) ||
      Number.isNaN(Number(bin.long))
    ) {
      return false;
    }

    if (activeSearch) {
      const rawId = String(bin.id);
      const paddedNum = rawId.padStart(3, "0");
      const normalizedIdQuery = activeSearch.replace(/^bin[\s-]*/i, "");
      const isNumericQuery = /^\d+$/.test(normalizedIdQuery);

      const matchesId =
        rawId.includes(activeSearch) ||
        `bin-${paddedNum}`.includes(activeSearch) ||
        `bin ${paddedNum}`.includes(activeSearch) ||
        `bin-${rawId}`.includes(activeSearch) ||
        `bin ${rawId}`.includes(activeSearch) ||
        (isNumericQuery &&
          (paddedNum.includes(normalizedIdQuery) ||
            (!normalizedIdQuery.startsWith("0") &&
              rawId.includes(normalizedIdQuery))));

      const matchesLocation = String(bin.location ?? "")
        .toLowerCase()
        .includes(activeSearch);

      if (!matchesId && !matchesLocation) return false;
    }

    if (!settings.selectedZone || settings.selectedZone === "all") return true;

    return bin.zone === settings.selectedZone;
  });

  // The color filter applies to whichever waste stream is selected.
  const filteredBins = zoneFilteredBins.filter((bin) => {
    const fill = getStreamFill(bin, activeStream);

    if (activeFilter === "all") return true;
    if (activeFilter === "green") return fill <= 49;
    if (activeFilter === "yellow") return fill >= 50 && fill <= 79;
    if (activeFilter === "red") return fill >= 80;
    return true;
  });

  return (
    <div className="flex-1 relative">
      <div className="absolute top-4 right-4 z-[1000] flex max-w-[calc(100%-2rem)] flex-wrap items-center justify-end gap-2">
        {settings.enabledLocationSearch && (
          <div className="flex h-10 w-56 items-center gap-2 rounded-lg bg-[var(--bg-card)] px-3 text-sm text-[var(--text-primary)] shadow-[var(--shadow-card)] backdrop-blur-[var(--backdrop-blur-light)] sm:w-64">
            <Search
              size={16}
              className="shrink-0 text-[var(--text-secondary)]"
            />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search location or ID..."
              aria-label="Search bins by location or ID"
              className="h-full w-full min-w-0 bg-transparent text-sm text-[var(--text-primary)] placeholder:text-[var(--text-secondary)] focus:outline-none"
            />
            {activeSearch && (
              <span className="shrink-0 text-xs text-[var(--text-secondary)]">
                {filteredBins.length}
              </span>
            )}
            {searchQuery && (
              <button
                type="button"
                onClick={() => setSearchQuery("")}
                aria-label="Clear search"
                className="shrink-0 cursor-pointer text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
              >
                <X size={14} />
              </button>
            )}
          </div>
        )}
        {settings.enabledWasteStreamFilter && (
          <DropdownFilter
            options={wasteStreamOptions}
            activeValue={wasteStream}
            onSelect={setWasteStream}
            icon={Layers}
            title="Waste stream"
          />
        )}
        <DropdownFilter
          options={filterOptions}
          activeValue={activeFilter}
          onSelect={setActiveFilter}
          icon={Filter}
          title="Filters"
        />
      </div>
      <MapContainer
        ref={mapRef}
        center={defaultCenter}
        zoom={17}
        minZoom={16}
        maxBounds={mapBounds}
        maxBoundsViscosity={0.6}
        className="h-full w-full"
        zoomControl={false}
        attributionControl={false}
      >
        <MapFlyController bins={filteredBins} />
        <TileLayer
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
          className="map-tiles"
        />

        {filteredBins.map((bin) => (
          <Marker
            key={bin.id}
            position={[bin.lat, bin.long]}
            icon={createBinIcon(getStreamFill(bin, activeStream))}
          >
            <Popup className="dark-popup">
              <div className="flex items-center justify-between mt-2">
                <span className="font-bold text-xl">
                  BIN-{String(bin["id"]).padStart(3, "0")}
                </span>
              </div>
              <span className="text-xs text-gray-400">{bin.location}</span>
              <div className="mt-2 flex flex-row w-95 items-center justify-end gap-4">
                <div className="h-50 w-70 flex flex-col">
                  <CurrentCapacityChart bin={bin} isPopup={true} />
                </div>
                {/* Calculate and display the predicted time until full */}
                <FillLevelPredictor binId={bin.id} />
              </div>

              <div className="flex flex-row items-center justify-between w-95">
                <span className="text-xs text-gray-400">
                  Last ping: {getRelativeTime(bin.time)}
                </span>
                {isAdmin && settings.enabledMarkEmpty && (
                  <div className="pt-2 flex justify-start">
                    <button
                      type="button"
                      onClick={() => handleResetFromMap(bin.id)}
                      className="
                          px-2.5 
                          py-1 
                          text-xs 
                          -mt-2
                          font-[550]
                          text-[var(--text-secondary)]
                          bg-[var(--bg-card)]
                          [border:var(--border-card)]
                          rounded-md
                          hover:bg-[var(--bg-card-strong)]
                          transition 
                          shadow-sm 
                          cursor-pointer"
                    >
                      Mark Emptied
                    </button>
                  </div>
                )}
              </div>
            </Popup>
          </Marker>
        ))}
      </MapContainer>
    </div>
  );
}
export default DashboardMap;
