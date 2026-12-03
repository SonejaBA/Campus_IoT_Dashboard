import Sidebar from "../components/Sidebar";
import Header from "../components/Header";
import { Outlet } from "react-router-dom";
import { useSettings } from "../components/context/SettingsContext";

function AppLayout({ bins }) {
  const { settings } = useSettings();

  return (
    <div 
      className={`theme-${settings.theme} h-dvh w-screen flex flex-row font-sans overflow-clip text-[var(--text-primary)]`}
      style={{ background: "var(--bg-page)" }}
    >
      <div className="ios-blur-fix" aria-hidden="true" />
      <Sidebar />
      <div className="flex-1 flex flex-col h-full w-full overflow-hidden">
        <Header bins={bins} />
        <main className="flex-1 flex flex-col overflow-y-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}

export default AppLayout;