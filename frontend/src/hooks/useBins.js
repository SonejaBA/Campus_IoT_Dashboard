import { useState, useEffect } from "react";
//services
import { supabase } from "../services/supabaseClient.js";
import { authFetch } from "../services/supabaseClient.js";

function useBins(user) {
  const [bins, setBins] = useState([]);

  useEffect(() => {
    if (!user) {
      setBins([]);
      return;
    }
    authFetch(`${import.meta.env.VITE_API_URL}/api/bins`)
      .then((response) => (response.ok ? response.json() : []))
      .then((data) => setBins(Array.isArray(data) ? data : []))
      .catch(() => setBins([]));

    const channel = supabase
      .channel("realtime_bins")
      .on(
        "postgres_changes",
        { event: "*", schema: "public", table: "bins" },
        (payload) => {
          if (payload.eventType === "INSERT") {
            setBins((prevBins) => {
              if (
                prevBins.some(
                  (bin) => String(bin.id) === String(payload.new.id),
                )
              ) {
                return prevBins;
              }
              return [...prevBins, payload.new].sort((a, b) => a.id - b.id);
            });
          } else if (payload.eventType === "UPDATE") {
            setBins((prevBins) =>
              prevBins.map((bin) =>
                String(bin.id) === String(payload.new.id)
                  ? { ...bin, ...payload.new }
                  : bin,
              ),
            );
          } else if (payload.eventType === "DELETE") {
            setBins((prevBins) =>
              prevBins.filter(
                (bin) => String(bin.id) !== String(payload.old.id),
              ),
            );
          }
        },
      )
      .subscribe();

    return () => {
      supabase.removeChannel(channel);
    };
  }, [user]);

  return bins;
}

export { useBins };
