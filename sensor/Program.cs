using System.Diagnostics;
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
    var best = readings.Where(x => x.value.HasValue && float.IsFinite(x.value.Value)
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
    var y = Pick(new (string, float?)[] { ("CPU Package", 0), ("Core", null) });
    var z = Pick(new (string, float?)[] { ("Core (Tctl/Tdie)", 71), ("CCD1", 76) });
    if (x.temp != 63 || y.temp != null || z.temp != 71) return 1;
    Console.WriteLine("PASS sensor selection");
    return 0;
}
bool once = args.Contains("--once");
Process? parent = null;
if (!once) {
    if (args.Length != 2 || args[0] != "--parent" || !int.TryParse(args[1], out var pid)) return 2;
    try { parent = Process.GetProcessById(pid); } catch { return 2; }
}
Computer? computer = null;
bool driverInstalled;
try { driverInstalled = PawnIo.IsInstalled; }
catch { Emit(null, null, "unavailable"); return 0; }
try {
    computer = new Computer { IsCpuEnabled = true };
    computer.Open();
    do {
        try {
            var readings = computer.Hardware.Where(h => h.HardwareType == HardwareType.Cpu)
                .Select(h => Pick(Collect(h))).Where(x => x.temp.HasValue)
                .OrderByDescending(x => x.temp).FirstOrDefault();
            Emit(readings.temp, readings.label,
                readings.temp.HasValue ? "ok" : (driverInstalled ? "unavailable" : "driver_missing"));
        } catch {
            Emit(null, null, driverInstalled ? "unavailable" : "driver_missing");
        }
        if (once || parent!.HasExited) break;
        Thread.Sleep(2000);
    } while (!parent!.HasExited);
} catch {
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
