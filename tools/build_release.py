#!/usr/bin/env python3
from __future__ import annotations

import argparse
import os
import re
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION_RE = re.compile(r"v?\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?")
EXPECTED_PACKAGE = "kiezys.genepackmanipulation.fr"
EXPECTED_DEPENDENCY = "SamV522.GenepackManipulation"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Créer l’archive de Genepack Manipulation - Traduction française.")
    parser.add_argument("--version", required=True)
    return parser.parse_args()


def manifest() -> list[Path]:
    files = [ROOT / "About" / "About.xml", ROOT / "About" / "Preview.png"]
    files.extend(sorted((ROOT / "Languages" / "French").rglob("*.xml")))
    return files


def validate(files: list[Path]) -> None:
    if len(files) != 10:
        raise ValueError(f"10 fichiers attendus, {len(files)} trouvés")
    for path in files:
        if path.is_symlink() or not path.is_file() or ROOT not in path.resolve().parents:
            raise ValueError(f"Chemin non sûr : {path}")
        if path.suffix == ".xml":
            ET.parse(path)
    about = ET.parse(ROOT / "About" / "About.xml").getroot()
    if about.findtext("packageId") != EXPECTED_PACKAGE:
        raise ValueError("packageId inattendu")
    if about.findtext("./modDependencies/li/packageId") != EXPECTED_DEPENDENCY:
        raise ValueError("Dépendance source inattendue")


def build(version: str) -> Path:
    if not VERSION_RE.fullmatch(version):
        raise ValueError(f"Version invalide : {version}")
    files = manifest()
    validate(files)
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    destination = dist / f"GenepackManipulation-French-{version}.zip"
    with tempfile.NamedTemporaryFile(dir=dist, suffix=".tmp", delete=False) as handle:
        temporary = Path(handle.name)
    try:
        with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for source in files:
                member = Path("GenepackManipulation-French") / source.relative_to(ROOT)
                info = zipfile.ZipInfo(member.as_posix(), date_time=(1980, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o100644 << 16
                archive.writestr(info, source.read_bytes(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
        with zipfile.ZipFile(temporary) as archive:
            if archive.testzip() is not None:
                raise ValueError("Échec de validation CRC")
            if archive.namelist() != [f"GenepackManipulation-French/{p.relative_to(ROOT).as_posix()}" for p in files]:
                raise ValueError("Manifeste de l’archive incorrect")
        os.replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)
    return destination


if __name__ == "__main__":
    print(build(parse_args().version))
