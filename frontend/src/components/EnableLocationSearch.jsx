import { useSettings } from "./context/SettingsContext";
import { Search } from "lucide-react";

function EnableLocationSearch() {
  const { settings, updateSetting } = useSettings();

  return (
    <label className="flex items-center justify-between gap-4 rounded-xl bg-[var(--bg-card-strong)] [border:var(--border-subtle)] p-4">
      <div className="flex flex-row items-center gap-3">
        <Search size={21} className="shrink-0" />
        <div>
          <h3 className="font-semibold text-[var(--text-primary)]">
            Enable Location Search
          </h3>
          <p className="text-sm text-[var(--text-secondary)]">
            Show a search bar on the dashboard to filter bins by location or ID.
          </p>
        </div>
      </div>

      <input
        type="checkbox"
        checked={settings.enabledLocationSearch}
        onChange={(event) =>
          updateSetting("enabledLocationSearch", event.target.checked)
        }
        className="h-5 w-5 cursor-pointer accent-emerald-400"
      />
    </label>
  );
}

export default EnableLocationSearch;