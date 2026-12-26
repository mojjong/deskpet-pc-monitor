"""No driver install on the test machine; exercise parser, eligibility, fallback and integrity."""
import sys
from pathlib import Path
import unittest
import tempfile
import os
import time
from unittest.mock import patch, MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import deskpet_sensors as s
import deskpet_sensor_bridge as bridge
import deskpet_agent as agent

class SensorTests(unittest.TestCase):
    def test_parsing(self):
        self.assertEqual(s.parse_reading('{"temp_c":62.5,"label":"CPU Package","status":"ok"}'), (62.5,"CPU Package","ok"))
        for val in ("null", "true", "0", "121", "NaN", '"50"'):
            self.assertIsNone(s.parse_reading('{"temp_c":'+val+',"status":"ok"}'))
        self.assertEqual(s.parse_reading('{"temp_c":null,"status":"driver_missing"}'),(None,None,"driver_missing"))
        self.assertIsNone(s.parse_reading('[]'))
    def test_driver_prompt(self):
        self.assertTrue(s.needs_driver("driver_missing","wmi",False))
        self.assertTrue(s.needs_driver("driver_missing","unavailable",False))
        for status, source, installed in [("driver_missing","lhm",False),("driver_missing","embedded_lhm",False),
            ("unavailable","unavailable",False),("waiting","unavailable",False),
            ("driver_missing","unavailable",True),("driver_missing","unavailable",None)]:
            self.assertFalse(s.needs_driver(status,source,installed))
    def test_fallback(self):
        import threading
        sampler=agent.Sampler(threading.Event())
        with patch.object(sampler.sensor_reader,"read",return_value=(67,"CPU Package","ok")), \
             patch.object(agent,"read_lhm_cpu_temp") as lhm:
            self.assertEqual(sampler.read_cpu_temp(),(67,"embedded_lhm","CPU Package"))
            lhm.assert_not_called()
        with patch.object(sampler.sensor_reader,"read",return_value=(None,None,"driver_missing")), \
             patch.object(agent,"read_lhm_cpu_temp",return_value=(None,None)), \
             patch.object(agent,"read_psutil_cpu_temp",return_value=(None,None)), \
             patch.object(sampler.wmi,"read",return_value=45):
            self.assertEqual(sampler.read_cpu_temp(),(45,"wmi","WMI ThermalZone"))
    def test_switch_runtime_after_unavailable(self):
        from unittest.mock import MagicMock
        with patch.object(s,"helper_paths",return_value=[Path("framework/DeskPetSensors.exe"),Path("DeskPetSensors.exe")]):
            runner=s.SensorReader()
            proc=MagicMock()
            proc.poll.return_value=None
            runner.proc=proc
            runner.started=s.time.monotonic()
            runner.latest=(None,None,"unavailable")
            runner.received=s.time.monotonic()
            runner.bad_samples=3
            with patch.object(s.subprocess,"Popen",side_effect=OSError):
                runner.read()
            self.assertEqual(runner.index,1)
            self.assertEqual(runner.path,Path("DeskPetSensors.exe"))
            proc.terminate.assert_called_once()
    def test_protected_reading(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            self.assertIsNone(bridge.bridge_read(root))
            p=root/"reading.json"
            p.write_text('{"temp_c":55,"label":"CPU Package","status":"ok"}')
            self.assertEqual(bridge.bridge_read(root), (55.0,"CPU Package","ok"))
            os.utime(p,(time.time()-30,time.time()-30))
            self.assertIsNone(bridge.bridge_read(root))
            p.write_text("x"*2049)
            self.assertIsNone(bridge.bridge_read(root))
    def test_permission_policy(self):
        runner=s.SensorReader(Path("DeskPetSensors.exe"))
        with patch.object(s.os,"name","nt"), patch.object(s,"bridge_read",return_value=None), \
             patch.object(s,"driver_installed",return_value=True), patch.object(s,"is_admin",return_value=False), \
             patch.object(s.subprocess,"Popen") as start:
            self.assertEqual(runner.read(), (None,None,"permission_required"))
            start.assert_not_called()
        with patch.object(s.os,"name","nt"), patch.object(s,"bridge_read",return_value=(54,"CPU Package","ok")), \
             patch.object(s.subprocess,"Popen") as start:
            self.assertEqual(runner.read(),(54,"CPU Package","ok"))
            start.assert_not_called()
    def test_install_not_repeated(self):
        with patch.object(s,"driver_installed",return_value=True), patch.object(s.urllib.request,"urlopen") as dl:
            with self.assertRaises(RuntimeError): s.install_driver()
            dl.assert_not_called()
    def test_reject_wrong_download(self):
        import io
        with patch.object(s,"driver_installed",return_value=False), \
             patch.object(s.urllib.request,"urlopen",return_value=io.BytesIO(b"wrong")), \
             patch.object(s.subprocess,"run") as run:
            with self.assertRaises(RuntimeError): s.install_driver()
            run.assert_not_called()

if __name__ == "__main__": unittest.main()

