import { useEffect } from "react";
import { useMap } from "react-leaflet";
import { useSearchParams } from "react-router-dom";

export function MapFlyController({ bins }) {
  const map = useMap();
  const [searchParams] = useSearchParams();
  const targetBinId = searchParams.get("binId");

  const targetBin =
    targetBinId &&
    bins?.find((b) => {
      if (b.is_deactivated === true) return false;

      const rawId = String(b.id);
      const paddedId = `BIN-${rawId.padStart(3, "0")}`;
      const search = String(targetBinId).toLowerCase();

      return (
        rawId === String(targetBinId) ||
        paddedId.toLowerCase() === search ||
        String(b.bin_id) === String(targetBinId)
      );
    });

  const lat = Number(targetBin?.lat ?? NaN);
  const lng = Number(targetBin?.long ?? targetBin?.lng ?? NaN);

  useEffect(() => {
    if (!targetBinId || !Number.isFinite(lat) || !Number.isFinite(lng)) return;

    map.flyTo([lat, lng], 18, {
      animate: true,
      duration: 2,
    });

    const timer = setTimeout(() => {
      map.eachLayer((layer) => {
        if (layer.getLatLng && layer.getPopup) {
          const pos = layer.getLatLng();

          if (
            Math.abs(pos.lat - lat) < 0.00001 &&
            Math.abs(pos.lng - lng) < 0.00001
          ) {
            layer.openPopup();
          }
        }
      });
    }, 1200);

    return () => clearTimeout(timer);
  }, [targetBinId, lat, lng, map]);

  return null;
}