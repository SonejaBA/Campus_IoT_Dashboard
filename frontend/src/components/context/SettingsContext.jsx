import { createContext, useContext, useEffect, useState, useRef } from "react";
import { supabase } from "../../services/supabaseClient";
import { useAuth } from "./AuthContext";

const SettingsContext = createContext();

const STORAGE_KEY = "garbageBinSettings";

const defaultSettings = {
  fillWarning: 50,
  fillCritical: 80,
  batteryWarning: 20,
  emailNotifications: false,
  browserNotifications: false,
  theme: "dark",
  selectedZone: "all",
  enabledGreeting: false,
  enabledMarkEmpty: false,
  enabledWasteStreamFilter: false,
  enabledLocationSearch: true,
};

const getSavedSettings = () => {
  const saved = localStorage.getItem(STORAGE_KEY);
  if (!saved) return defaultSettings;
  try {
    return { ...defaultSettings, ...JSON.parse(saved) };
  } catch {
    return defaultSettings;
  }
};

export default function SettingsProvider({ children }) {
  const { user, loading: authLoading } = useAuth();
  const [settings, setSettings] = useState(getSavedSettings);
  const settingsRef = useRef(settings);
  const saveTimerRef = useRef(null);
  const userIdRef = useRef(user?.id ?? null);

  useEffect(() => {
    settingsRef.current = settings;
  }, [settings]);

  useEffect(() => {
    userIdRef.current = user?.id ?? null;
  }, [user]);

  useEffect(() => {
    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange((event) => {
      if (event === "SIGNED_OUT") {
        if (saveTimerRef.current) {
          clearTimeout(saveTimerRef.current);
          saveTimerRef.current = null;
        }
        settingsRef.current = defaultSettings;
        setSettings(defaultSettings);
        localStorage.removeItem(STORAGE_KEY);
      }
    });

    return () => subscription.unsubscribe();
  }, []);

  useEffect(() => {
    if (authLoading || !user?.id) return;

    let ignore = false;

    async function fetchDbSettings() {
      const { data, error } = await supabase
        .from("profiles")
        .select("settings")
        .eq("id", user.id)
        .maybeSingle();

      if (ignore) return;

      if (error) {
        console.error("Error loading settings from database:", error.message);
        return;
      }

      const merged = { ...defaultSettings, ...(data?.settings ?? {}) };
      settingsRef.current = merged;
      setSettings(merged);
      localStorage.setItem(STORAGE_KEY, JSON.stringify(merged));
    }

    fetchDbSettings();

    return () => {
      ignore = true;
    };
  }, [user?.id, authLoading]);

  useEffect(() => {
    return () => {
      if (saveTimerRef.current) clearTimeout(saveTimerRef.current);
    };
  }, []);

  const persistToSupabase = async (nextSettings, targetUserId) => {
    if (!targetUserId) return;

    const { error } = await supabase
      .from("profiles")
      .update({ settings: nextSettings })
      .eq("id", targetUserId);

    if (error) {
      console.error("Error saving settings to database:", error.message);
    }
  };

  const updateSetting = (name, value) => {
    const nextSettings = {
      ...settingsRef.current,
      [name]: value,
    };

    settingsRef.current = nextSettings;
    setSettings(nextSettings);
    localStorage.setItem(STORAGE_KEY, JSON.stringify(nextSettings));

    const currentUserId = userIdRef.current;
    if (currentUserId) {
      if (saveTimerRef.current) clearTimeout(saveTimerRef.current);
      saveTimerRef.current = setTimeout(() => {
        persistToSupabase(nextSettings, currentUserId);
        saveTimerRef.current = null;
      }, 400);
    }
  };

  const resetSettings = async () => {
    if (saveTimerRef.current) {
      clearTimeout(saveTimerRef.current);
      saveTimerRef.current = null;
    }

    settingsRef.current = defaultSettings;
    setSettings(defaultSettings);
    localStorage.setItem(STORAGE_KEY, JSON.stringify(defaultSettings));

    await persistToSupabase(defaultSettings, userIdRef.current);
  };

  const value = {
    settings,
    updateSetting,
    resetSettings,
  };

  return (
    <SettingsContext.Provider value={value}>
      {children}
    </SettingsContext.Provider>
  );
}

export const useSettings = () => {
  return useContext(SettingsContext);
};
