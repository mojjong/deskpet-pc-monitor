import json, hashlib, base64, sys, unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.x509.oid import NameOID
from urllib.parse import parse_qs, urlsplit
from deskpet_tray import app_pair_link
from deskpet_update import verify_manifest, payload, select_release, version, allowed_url

class UpdateTests(unittest.TestCase):
    def test_app_qr(self):
        url="http://100.80.10.2:8765/#pair=AB12CD34"
        link=urlsplit(app_pair_link(url))
        self.assertEqual((link.scheme,link.netloc),("deskpet","pair"))
        self.assertEqual(parse_qs(link.query),{"url":[url]})
        for web in ("http://pc:8765/","http://pc:8765/#token=legacy"):
            self.assertEqual(app_pair_link(web),web)

    def test_signature(self):
        key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
        name=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,"temporary test")])
        now=datetime.now(timezone.utc)
        cert=x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key()).serial_number(1).not_valid_before(now).not_valid_after(now+timedelta(days=1)).sign(key,hashes.SHA256())
        der=cert.public_bytes(serialization.Encoding.DER)
        pin=hashlib.sha256(der).hexdigest()
        m={"version":"v0.5.0-beta.7","name":"DeskPetAgent.exe","size":123,"sha256":"a"*64}
        e={"manifest":m,"certificate":base64.b64encode(der).decode(),"signature":base64.b64encode(key.sign(payload(m),padding.PKCS1v15(),hashes.SHA256())).decode()}
        self.assertEqual(verify_manifest(e,pin),m)
        with self.assertRaises(Exception): verify_manifest(e,"b"*64)
        m["sha256"]="c"*64
        with self.assertRaises(Exception): verify_manifest(e,pin)
    def test_version_and_asset_allowlist(self):
        self.assertGreater(version("v0.5.0-beta.10"),version("0.5.0-beta.9"))
        root="https://github.com/mojjong/deskpet-pc-monitor/releases/download/v0.5.0-beta.7/"
        r={"tag_name":"v0.5.0-beta.7","assets":[{"name":n,"state":"uploaded","browser_download_url":root+n} for n in ("DeskPetAgent.exe","DeskPetAgent.update.json")]}
        self.assertEqual(select_release([r],"0.5.0-beta.6")[1],"v0.5.0-beta.7")
        r["assets"][0]["browser_download_url"]="https://example.com/DeskPetAgent.exe"
        self.assertIsNone(select_release([r],"0.5.0-beta.6"))
        self.assertFalse(allowed_url("http://github.com/"))
        self.assertFalse(allowed_url("https://github.com.evil.test/"))
        self.assertTrue(allowed_url("https://release-assets.githubusercontent.com/"))
if __name__=="__main__": unittest.main()
