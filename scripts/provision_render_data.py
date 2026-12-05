"""Fetch and verify only the scientific files used by the public demo."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from urllib.request import urlopen

from terrawindow_data.fetch import fetch_dataset
from terrawindow_data.prepare import prepare_region

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.environ["TERRAWINDOW_DATA_DIR"])
KERNELS = Path(os.environ["TWGEO_KERNEL_DIR"])
MOLA = Path(os.environ["TWGEO_MARS_MEGDR32_DIR"])

RASTERS = [
    ("lunar/lola-5mpp-site01/Site01_final_adj_5mpp_surf.tif", "3ba7b97cb00a2bcf21189c3aeb535f65afc21207154ab9f0d43c5bdc1f7e747e"),
    "earth/regions/imperial-valley_copernicus-glo30.tif",
    "earth/regions/sf-volcanic-field_copernicus-glo30.tif",
    "earth/regions/sp-crater_copernicus-glo30.tif",
    "mars/regions/jezero_mola-megdr128.tif",
]

KERNEL_URLS = {
    "de440s.bsp": "https://naif.jpl.nasa.gov/pub/naif/generic_kernels/spk/planets/de440s.bsp",
    "earth_000101_270208_261113.bpc": "https://naif.jpl.nasa.gov/pub/naif/JUICE/kernels/pck/earth_000101_270208_261113.bpc",
    "mar099s.bsp": "https://naif.jpl.nasa.gov/pub/naif/generic_kernels/spk/satellites/mar099s.bsp",
    "mars_iau2000_v1.tpc": "https://naif.jpl.nasa.gov/pub/naif/generic_kernels/pck/mars_iau2000_v1.tpc",
    "moon_de440_250416.tf": "https://naif.jpl.nasa.gov/pub/naif/generic_kernels/fk/satellites/moon_de440_250416.tf",
    "moon_pa_de440_200625.bpc": "https://naif.jpl.nasa.gov/pub/naif/generic_kernels/pck/moon_pa_de440_200625.bpc",
    "naif0012.tls": "https://naif.jpl.nasa.gov/pub/naif/generic_kernels/lsk/naif0012.tls",
    "pck00011.tpc": "https://naif.jpl.nasa.gov/pub/naif/generic_kernels/pck/pck00011.tpc",
}

KERNEL_SHA256 = {
    "de440s.bsp": "c1c7feeab882263fc493a9d5a5b2ddd71b54826cdf65d8d17a76126b260a49f2",
    "earth_000101_270208_261113.bpc": "6e77690ba455a644e509b0b9cb308b0dec1a7154ceecf3355659b917b21ca45e",
    "mar099s.bsp": "997dc93ba640e476da7a494d2237dcdeb145e528db37be8ccee588c615e4e1ff",
    "mars_iau2000_v1.tpc": "07ba38b939ae92c085882752a523addd749fde0abb7a3468423099ed02bb3949",
    "moon_de440_250416.tf": "a47c71e9c9f33796bdafb2c9d69a7ee447b6016ecad80f71cd6f3e479f9cf768",
    "moon_pa_de440_200625.bpc": "60cd55aa401ea2ea97360636f567554bfe4e37bb829f901b4460a455dfaf783f",
    "naif0012.tls": "678e32bdb5a744117a467cd9601cd6b373f0e9bc9bbde1371d5eee39600a039b",
    "pck00011.tpc": "3dff7b1dbeceaa01f25467767d3fa25816051c85d162d1edf04acb310ee28bb1",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def download(url: str, path: Path, expected: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".partial")
    with urlopen(url, timeout=60) as response, temporary.open("wb") as output:
        while block := response.read(1024 * 1024):
            output.write(block)
    observed = sha256(temporary)
    if observed != expected:
        temporary.unlink(missing_ok=True)
        raise RuntimeError(f"SHA-256 mismatch for {path.name}: expected {expected}, got {observed}")
    temporary.replace(path)


def ensure_asset(path: Path, url: str, expected: str) -> None:
    if not path.is_file() or sha256(path) != expected:
        print(f"Fetching and verifying {path.name} from its recorded source.", flush=True)
        download(url, path, expected)


def provision_rasters() -> None:
    print("Fetching LOLA Site01 surface.", flush=True)
    fetch_dataset("lola-5mpp-site01", ["surface"])
    print("Preparing Imperial Valley Copernicus region.", flush=True)
    prepare_region("copernicus-glo30", "imperial-valley", -115.6, 32.86, -115.43, 33.005)
    print("Preparing SF volcanic field Copernicus region.", flush=True)
    prepare_region("copernicus-glo30", "sf-volcanic-field", -112.0, 35.25, -111.35, 35.75)
    print("Preparing SP Crater Copernicus region.", flush=True)
    prepare_region("copernicus-glo30", "sp-crater", -111.72, 35.51, -111.54, 35.655)
    print("Preparing Jezero PDS MOLA region.", flush=True)
    prepare_region("mola-megdr128", "jezero", 76.4, 17.4, 78.6, 19.4)
    manifest = json.loads((DATA / "local/manifest.json").read_text(encoding="utf-8"))["datasets"]
    for item in RASTERS:
        relative, expected = item if isinstance(item, tuple) else (item, None)
        path = DATA / relative
        if not path.is_file():
            raise RuntimeError(f"Raster was not provisioned: {relative}")
        record = next((value for value in manifest.values() if value.get("path") == relative), None)
        if not record or not record.get("ready"):
            raise RuntimeError(f"Raster did not pass dataset validation: {relative}")
        provenance = DATA / "local/provenance" / f"{relative}.provenance.json"
        recorded = json.loads(provenance.read_text(encoding="utf-8"))
        if recorded.get("sha256") != sha256(path) or recorded.get("bytes") != path.stat().st_size:
            raise RuntimeError(f"Raster provenance checksum/size mismatch: {relative}")
        if expected and sha256(path) != expected:
            raise RuntimeError(f"LOLA source does not match the validated source checksum: {relative}")


def provision_mola_and_kernels() -> None:
    source = ROOT / "solar_geometry_engine/data/mars/mola_megdr/PROVENANCE.json"
    lock = json.loads(source.read_text(encoding="utf-8"))
    for record in lock["files"]:
        if record["filename"].endswith(".img"):
            ensure_asset(MOLA / record["filename"], record["source_url"], record["sha256"])

    references = (ROOT / "docs/SCIENTIFIC_REFERENCES.md").read_text(encoding="utf-8").lower()
    if any(digest not in references for digest in KERNEL_SHA256.values()):
        raise RuntimeError("A pinned SPICE hash no longer matches the scientific reference record")
    for filename, url in KERNEL_URLS.items():
        ensure_asset(KERNELS / filename, url, KERNEL_SHA256[filename])
    print("Verified PDS MOLA inputs and NAIF kernels.", flush=True)


if __name__ == "__main__":
    provision_rasters()
    provision_mola_and_kernels()
    print("Verified deployment datasets and SPICE kernels.")
