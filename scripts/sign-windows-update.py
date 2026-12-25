"""Sign release-specific Windows metadata with the existing DeskPet owner RSA key."""
import argparse, base64, hashlib, json, os, re
from pathlib import Path
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.serialization import pkcs12

p=argparse.ArgumentParser()
p.add_argument("--exe",type=Path,required=True)
p.add_argument("--version",required=True)
p.add_argument("--output",type=Path,required=True)
a=p.parse_args()
if not re.fullmatch(r"v\d+\.\d+\.\d+(?:-beta\.\d+)?",a.version):
    raise SystemExit("Invalid release version")
pin=os.environ["DESKPET_CERT_SHA256"].lower()
raw=base64.b64decode("".join(os.environ["DESKPET_KEYSTORE_BASE64"].split()),validate=True)
password=os.environ["DESKPET_KEYSTORE_PASSWORD"].strip().encode()
key,cert,_=pkcs12.load_key_and_certificates(raw,password)
if not isinstance(key,rsa.RSAPrivateKey) or cert is None:
    raise SystemExit("Expected DeskPet RSA signing certificate")
der=cert.public_bytes(serialization.Encoding.DER)
if hashlib.sha256(der).hexdigest()!=pin:
    raise SystemExit("Signer certificate mismatch")
h=hashlib.sha256(a.exe.read_bytes()).hexdigest()
manifest={"version":a.version,"name":"DeskPetAgent.exe","size":a.exe.stat().st_size,"sha256":h}
payload=b"DeskPet Windows Update v1\x00"+json.dumps(manifest,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode("ascii")
sig=key.sign(payload,padding.PKCS1v15(),hashes.SHA256())
a.output.write_text(json.dumps({"manifest":manifest,"certificate":base64.b64encode(der).decode(),"signature":base64.b64encode(sig).decode()},separators=(",",":")),encoding="utf-8")
print("Windows update manifest signed and certificate verified.")
