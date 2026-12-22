import platform
import socket
import subprocess
from core.config_loader import setup_logger


class SystemInfo:
    def __init__(self) -> None:
        self.logger = setup_logger("SYSINFO")

    def _run_ps(self, command: str) -> str:
        try:
            res = subprocess.run(
                ["powershell", "-NoProfile", "-Command", command],
                capture_output=True,
                text=True,
                timeout=10,
                check=True,
            )
            return (res.stdout or "").strip()
        except Exception as exc:
            self.logger.error("Error ejecutando PowerShell: %s", exc)
            return ""

    def get_summary(self) -> str:
        host = socket.gethostname()
        try:
            ip = socket.gethostbyname(host)
        except OSError:
            ip = "No disponible"

        os_name = f"{platform.system()} {platform.release()}"

        # CPU
        cpu_out = self._run_ps(
            "(Get-CimInstance Win32_Processor | Measure-Object -Property LoadPercentage -Average).Average"
        )
        cpu = f"{cpu_out}%" if cpu_out else "No disponible"

        # RAM
        ram_out = self._run_ps(
            "$os = Get-CimInstance Win32_OperatingSystem; "
            "$total = [math]::Round($os.TotalVisibleMemorySize / 1MB, 1); "
            "$free = [math]::Round($os.FreePhysicalMemory / 1MB, 1); "
            "$used = [math]::Round($total - $free, 1); "
            "$pct = [math]::Round(($used / $total) * 100, 1); "
            "\"$used / $total GB ($pct%)\""
        )
        ram = ram_out if ram_out else "No disponible"

        # Disco C:
        disk_out = self._run_ps(
            "$d = Get-PSDrive C; "
            "$used = [math]::Round($d.Used / 1GB, 1); "
            "$free = [math]::Round($d.Free / 1GB, 1); "
            "$total = [math]::Round($used + $free, 1); "
            "\"$free GB libres de $total GB\""
        )
        disk = disk_out if disk_out else "No disponible"

        # Batería
        bat_out = self._run_ps(
            "$b = Get-CimInstance Win32_Battery -ErrorAction SilentlyContinue; "
            "if ($b) { $st = if ($b.BatteryStatus -eq 2) {'Cargando / Conectada'} else {'Usando batería'}; "
            "\"$($b.EstimatedChargeRemaining)% ($st)\" } else { 'No detectada' }"
        )
        battery = bat_out if bat_out else "No disponible"

        return (
            f"Estado actual de tu PC ({host}):\n"
            f"- Sistema: {os_name}\n"
            f"- CPU: {cpu}\n"
            f"- RAM: {ram}\n"
            f"- Disco C: {disk}\n"
            f"- Batería: {battery}\n"
            f"- IP local: {ip}"
        )

    def get_top_processes(self, limit: int = 5) -> str:
        cmd = (
            f"Get-Process | Sort-Object WorkingSet64 -Descending | Select-Object -First {limit} | "
            "ForEach-Object { \"$($_.ProcessName): $([math]::Round($_.WorkingSet64 / 1MB, 1)) MB\" }"
        )
        out = self._run_ps(cmd)
        if not out:
            return "No pude obtener la lista de procesos."
        lines = [f"- {line}" for line in out.splitlines() if line.strip()]
        return "Procesos que más RAM están usando:\n" + "\n".join(lines)
