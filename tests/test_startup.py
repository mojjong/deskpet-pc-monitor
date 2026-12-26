import os
from pathlib import Path
import sys
import unittest
import uuid
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from deskpet_startup import get_startup,set_startup,startup_command

class StartupTest(unittest.TestCase):
    def test_quoted_path(self):
        path=Path("Folder With Spaces")/"DeskPetAgent.exe"
        self.assertEqual(startup_command(path),'"'+str(path.resolve())+'" --hidden')

    @unittest.skipUnless(os.name=="nt","Windows registry only")
    def test_registry_roundtrip_isolated(self):
        import winreg
        key=r"Software\DeskPetStartupTest-"+uuid.uuid4().hex
        value="Test"
        try:
            self.assertIsNone(get_startup(key,value))
            set_startup(True,sys.executable,key,value)
            self.assertEqual(get_startup(key,value),startup_command(sys.executable))
            set_startup(False,sys.executable,key,value)
            self.assertIsNone(get_startup(key,value))
        finally:
            try: winreg.DeleteKey(winreg.HKEY_CURRENT_USER,key)
            except FileNotFoundError: pass

if __name__=="__main__": unittest.main()

