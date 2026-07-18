#!/usr/bin/env python3
from __future__ import annotations

import collections
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
SOURCE = PROJECT / "source-mods" / "3591464323"
FRENCH = PROJECT / "Languages" / "French"
PLACEHOLDER = re.compile(r"\{\d+\}")
VISIBLE_FIELDS = {
    "label",
    "description",
    "generalTitle",
    "generalDescription",
    "verb",
    "gerund",
    "reportString",
    "name",
    "gizmoDescription",
}
EXPECTED_PACKAGE = "kiezys.genepackmanipulation.fr"
EXPECTED_DEPENDENCY = "SamV522.GenepackManipulation"


def xml_files(root: Path) -> list[Path]:
    return sorted(root.rglob("*.xml"))


def language_entries(root: Path) -> dict[str, str]:
    entries: dict[str, str] = {}
    for path in xml_files(root):
        parsed = ET.parse(path).getroot()
        if parsed.tag != "LanguageData":
            raise ValueError(f"Racine inattendue dans {path}: {parsed.tag}")
        for node in list(parsed):
            if node.tag in entries:
                raise ValueError(f"Clé dupliquée : {node.tag}")
            value = node.text or ""
            if not value.strip():
                raise ValueError(f"Valeur vide : {node.tag}")
            entries[node.tag] = value
    return entries


def source_keyed() -> dict[str, str]:
    return language_entries(SOURCE / "Languages" / "English" / "Keyed")


def source_defs() -> dict[tuple[str, str], str]:
    entries: dict[tuple[str, str], str] = {}
    for path in xml_files(SOURCE / "Defs"):
        root = ET.parse(path).getroot()
        for definition in list(root):
            def_name = definition.findtext("defName")
            if not def_name:
                continue
            def_type = definition.tag
            for child in list(definition):
                if child.tag in VISIBLE_FIELDS and child.text and child.text.strip():
                    entries[(def_type, f"{def_name}.{child.tag}")] = child.text
            rules = definition.find("./generalRules/rulesStrings")
            if rules is not None:
                for index, node in enumerate(list(rules)):
                    if node.text and node.text.strip():
                        entries[(def_type, f"{def_name}.generalRules.rulesStrings.{index}")] = node.text
    return entries


def french_defs() -> dict[tuple[str, str], str]:
    entries: dict[tuple[str, str], str] = {}
    root = FRENCH / "DefInjected"
    for path in xml_files(root):
        def_type = path.relative_to(root).parts[0]
        parsed = ET.parse(path).getroot()
        if parsed.tag != "LanguageData":
            raise ValueError(f"Racine inattendue dans {path}: {parsed.tag}")
        for node in list(parsed):
            key = (def_type, node.tag)
            if key in entries:
                raise ValueError(f"Clé DefInjected dupliquée : {key}")
            value = node.text or ""
            if not value.strip():
                raise ValueError(f"Valeur DefInjected vide : {key}")
            entries[key] = value
    return entries


def compare_invariants(source: dict, french: dict, failures: list[str]) -> None:
    unchanged = []
    placeholder_errors = []
    grammar_errors = []
    for key in sorted(set(source) & set(french), key=str):
        original = source[key]
        translated = french[key]
        if original.strip() == translated.strip() and re.search(r"[A-Za-z]{3}", original):
            unchanged.append(key)
        if collections.Counter(PLACEHOLDER.findall(original)) != collections.Counter(PLACEHOLDER.findall(translated)):
            placeholder_errors.append(key)
        if "->" in original:
            source_prefix = original.split("->", 1)[0] + "->"
            translated_prefix = translated.split("->", 1)[0] + "->" if "->" in translated else ""
            if source_prefix != translated_prefix:
                grammar_errors.append(key)
    if unchanged:
        failures.append(f"Textes anglais inchangés : {unchanged}")
    if placeholder_errors:
        failures.append(f"Placeholders modifiés : {placeholder_errors}")
    if grammar_errors:
        failures.append(f"Préfixes grammaticaux modifiés : {grammar_errors}")


def main() -> int:
    failures: list[str] = []
    try:
        for path in xml_files(PROJECT):
            ET.parse(path)
        english_keyed = source_keyed()
        translated_keyed = language_entries(FRENCH / "Keyed")
        english_defs = source_defs()
        translated_defs = french_defs()
    except (ET.ParseError, ValueError) as exc:
        print(f"ÉCHEC\n- {exc}")
        return 1

    if set(english_keyed) != set(translated_keyed):
        failures.append(
            f"Couverture Keyed incorrecte : manquantes={sorted(set(english_keyed) - set(translated_keyed))}, "
            f"en trop={sorted(set(translated_keyed) - set(english_keyed))}"
        )
    if set(english_defs) != set(translated_defs):
        failures.append(
            f"Couverture DefInjected incorrecte : manquantes={sorted(set(english_defs) - set(translated_defs))}, "
            f"en trop={sorted(set(translated_defs) - set(english_defs))}"
        )

    compare_invariants(english_keyed, translated_keyed, failures)
    compare_invariants(english_defs, translated_defs, failures)

    about = ET.parse(PROJECT / "About" / "About.xml").getroot()
    if about.findtext("packageId") != EXPECTED_PACKAGE:
        failures.append("packageId incorrect")
    if about.findtext("./modDependencies/li/packageId") != EXPECTED_DEPENDENCY:
        failures.append("Dépendance source incorrecte")
    if about.findtext("./loadAfter/li") != EXPECTED_DEPENDENCY:
        failures.append("loadAfter incorrect")

    print(f"XML vérifiés : {len(xml_files(PROJECT))}")
    print(f"Keyed français : {len(translated_keyed)}/{len(english_keyed)}")
    print(f"DefInjected français : {len(translated_defs)}/{len(english_defs)}")
    print(f"Couverture totale : {len(translated_keyed) + len(translated_defs)}/{len(english_keyed) + len(english_defs)}")
    if failures:
        print("\nÉCHEC")
        for failure in failures:
            print(f"- {failure}")
        return 1
    print("\nVALIDATION RÉUSSIE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
