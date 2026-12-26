using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.Security.Principal;
using System.Text.Json;
using LibreHardwareMonitor.Hardware;
using LibreHardwareMonitor.PawnIo;

static int Rank(string label) {
    string n = label.ToLowerInvariant();
    if (n.Contains("package") || n.Contains("tctl") || n.Contains("tdie")) return 0;
    if (n.Contains("core max") || n.Contains("core average")) return 1;
    if (n.Contains("core")) return 2;
    if (n.Contains("ccd")) return 3;
    return 4;
}
static (double? temp, string? label) Pick(IEnumerable<(string name, float? value)> readings) {
    var best = readings.Where(x => x.value.HasValue && !float.IsNaN(x.value.Value) && !float.IsInfinity(x.value.Value)
                                && !x.name.ToLowerInvariant().Contains("distance to")
                                && x.value.Value >= 5 && x.value.Value <= 120)
                       .OrderBy(x => Rank(x.name)).ThenByDescending(x => x.value).FirstOrDefault();
    return best.value.HasValue ? (best.value.Value, best.name) : (null, null);
}
static IEnumerable<(string name, float? value)> Collect(IHardware item) {
    item.Update();
    foreach (var sensor in item.Sensors)
        if (sensor.SensorType == SensorType.Temperature)
            yield return (sensor.Name, sensor.Value);
    foreach (var child in item.SubHardware)
        foreach (var sensor in Collect(child)) yield return sensor;
}
static void Emit(double? temp, string? label, string status) {
    Console.WriteLine(JsonSerializer.Serialize(new { temp_c = temp, label, status }));
    Console.Out.Flush();
}
if (args.Contains("--self-test")) {
    var x = Pick(new (string, float?)[] { ("Core #1", 85), ("CPU Package", 63), ("Core #2", null), ("broken", float.NaN) });
    var y = Pick(new (string, float?)[] { ("CPU Package", 0), ("Core", null), ("CPU Core #1 Distance to TjMax", 50) });
    var z = Pick(new (string, float?)[] { ("Core (Tctl/Tdie)", 71), ("CCD1", 76) });
    if (x.temp != 63 || y.temp != null || z.temp != 71) return 1;
    Console.WriteLine("PASS sensor selection");
    return 0;
}
// The scheduled task runs only the CPU reader; no HTTP, command input, or user-writable DLL path.
if (args.Length == 1 && args[0] == "--bridge") {
    if (!new WindowsPrincipal(WindowsIdentity.GetCurrent()).IsInRole(WindowsBuiltInRole.Administrator)) return 3;
    Native.HideConsole();
    string root = AppDomain.CurrentDomain.BaseDirectory;
    string readingPath = Path.Combine(root, "reading.json");
    string pendingPath = Path.Combine(root, "reading.tmp");
    Computer? bridgeComputer = null;
    while (true) {
        try {
            bool active = false;
            try {
                using (var activeEvent = EventWaitHandle.OpenExisting(@"Local\DeskPetSensorActive-v1"))
                    active = activeEvent.WaitOne(0);
            } catch (WaitHandleCannotBeOpenedException) { }
            catch (UnauthorizedAccessException) { }
            if (!active) {
                if (bridgeComputer != null) { bridgeComputer.Close(); bridgeComputer = null; }
                if (File.Exists(readingPath)) File.Delete(readingPath);
                Thread.Sleep(5000);
                continue;
            }
            bool installed = PawnIo.IsInstalled;
            if (bridgeComputer == null) {
                bridgeComputer = new Computer();
                bridgeComputer.Open();
                bridgeComputer.IsCpuEnabled = true;
                Thread.Sleep(500);
            }
            var best = bridgeComputer.Hardware.Where(h => h.HardwareType == HardwareType.Cpu)
                .Select(h => Pick(Collect(h))).Where(x => x.temp.HasValue)
                .OrderByDescending(x => x.temp).FirstOrDefault();
            var status = best.temp.HasValue ? "ok" : installed ? "unavailable" : "driver_missing";
            File.WriteAllText(pendingPath, JsonSerializer.Serialize(new { temp_c = best.temp, label = best.label, status }));
            // A short read by the unprivileged agent can hold the old file open.
            for (int retry = 0; retry < 3; retry++) {
                try {
                    if (File.Exists(readingPath)) File.Replace(pendingPath, readingPath, null);
                    else File.Move(pendingPath, readingPath);
                    break;
                } catch (IOException) { Thread.Sleep(50); }
            }
        } catch {
            try { bridgeComputer?.Close(); } catch { }
            bridgeComputer = null;
            try { File.Delete(readingPath); } catch { }
            Thread.Sleep(10000);
        }
        Thread.Sleep(3000);
    }
}
bool diagnostic = args.Contains("--diagnose");
bool once = args.Contains("--once") || diagnostic;
Process? parent = null;
if (!once) {
    if (args.Length != 2 || args[0] != "--parent" || !int.TryParse(args[1], out var pid)) return 2;
    try { parent = Process.GetProcessById(pid); } catch { return 2; }
}
Computer? computer = null;
bool driverInstalled;
try { driverInstalled = PawnIo.IsInstalled; }
catch (Exception e) { if (diagnostic) Console.WriteLine(JsonSerializer.Serialize(new { stage = "driver_detection", error = e.GetType().Name })); Emit(null, null, "unavailable"); return 0; }
if (diagnostic) Console.WriteLine(JsonSerializer.Serialize(new { stage = "runtime", runtime = Environment.Version.ToString(), driverInstalled, driverVersion = PawnIo.Version?.ToString(), library = typeof(Computer).Assembly.GetName().Version?.ToString() }));
try {
    computer = new Computer();
    computer.Open();
    computer.IsCpuEnabled = true;
    // Match the official GUI's initialization order and allow an initial sampling interval.
    Thread.Sleep(500);
    do {
        try {
            var cpus = computer.Hardware.Where(h => h.HardwareType == HardwareType.Cpu).ToArray();
            var readings = cpus.Select(h => Pick(Collect(h))).Where(x => x.temp.HasValue)
                .OrderByDescending(x => x.temp).FirstOrDefault();
            if (diagnostic) {
                foreach (var h in cpus) {
                    var architecture = h.GetReport()?.Split('\n').FirstOrDefault(line => line.StartsWith("MicroArchitecture:"));
                    var temperatures = h.Sensors.Where(s => s.SensorType == SensorType.Temperature)
                        .Select(s => new { name = s.Name, value = s.Value.HasValue && !float.IsNaN(s.Value.Value) && !float.IsInfinity(s.Value.Value) ? s.Value : null,
                            tjMax = s.Parameters.FirstOrDefault(t => t.Name.Contains("TjMax"))?.Value }).ToArray();
                    Console.WriteLine(JsonSerializer.Serialize(new { stage = "cpu", name = h.Name, architecture, temperatures }));
                }
                if (cpus.Length == 0) Console.WriteLine("{\"stage\":\"cpu\",\"count\":0}");
            }
            Emit(readings.temp, readings.label,
                readings.temp.HasValue ? "ok" : (driverInstalled ? "unavailable" : "driver_missing"));
        } catch (Exception e) {
            if (diagnostic) Console.WriteLine(JsonSerializer.Serialize(new { stage = "update", error = e.GetType().Name }));
            Emit(null, null, driverInstalled ? "unavailable" : "driver_missing");
        }
        if (once || parent!.HasExited) break;
        Thread.Sleep(2000);
    } while (!parent!.HasExited);
} catch (Exception e) {
    if (diagnostic) Console.WriteLine(JsonSerializer.Serialize(new { stage = "open", error = e.GetType().Name }));
    do {
        Emit(null, null, driverInstalled ? "unavailable" : "driver_missing");
        if (once || parent!.HasExited) break;
        Thread.Sleep(2000);
    } while (!parent!.HasExited);
} finally {
    try { computer?.Close(); } catch { }
    parent?.Dispose();
}
return 0;


internal static class Native {
    [DllImport("kernel32.dll")] private static extern IntPtr GetConsoleWindow();
    [DllImport("user32.dll")] private static extern bool ShowWindow(IntPtr hWnd, int nCmdShow);
    internal static void HideConsole() { var h = GetConsoleWindow(); if (h != IntPtr.Zero) ShowWindow(h, 0); }
}
