"""Preview LibreOffice PO catalogs using a Windows or native Linux installation."""

import argparse
from collections import defaultdict
import os
from pathlib import Path
import re
from urllib.parse import quote
import subprocess
import sys
import tempfile


REVIEW_DIR = Path(__file__).resolve().parent.parent / "review"
PREVIEW_DIR = Path(__file__).resolve().parent / ".preview"
# MO domains whose names differ from the corresponding PO modules.
MODULES = {
    "chart": "chart2", "cnr": "connectivity", "dba": "dbaccess", "dkt": "desktop",
    "flt": "filter", "for": "formula", "fps": "fpicker", "frm": "forms",
    "fwk": "framework", "pcr": "extensions", "rpt": "reportdesign", "sb": "basic",
    "sca": "scaddins", "scc": "sc", "sfx": "sfx2", "sm": "starmath",
    "svt": "svtools", "wiz": "wizards", "wpt": "writerperfect", "xsc": "xmlsecurity",
}
REGISTRY_DIR = Path("share/registry")
OOR = "{http://openoffice.org/2001/registry}"
XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"


def find_source():
    """Locate a native installation, preferring the distribution's system package."""
    if sys.platform == "win32":
        return Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "LibreOffice"
    roots = [Path("/usr/lib/libreoffice"), Path("/usr/lib64/libreoffice")]
    roots.extend(sorted(Path("/opt").glob("libreoffice*")))
    for root in roots:
        if (root / "program/soffice").is_file():
            return root
    raise ValueError("Native LibreOffice not found. Pass --source with the installation directory.")


def launcher(source):
    """Return the console launcher for the selected installation."""
    return source / "program" / ("soffice" if sys.platform == "linux" else "soffice.com")


def release_version(source):
    """Read the full release number from the selected LibreOffice executable."""
    output = subprocess.check_output([str(launcher(source)), "--version"], timeout=20)
    match = re.search(rb"\b\d+(?:\.\d+){1,3}(?:[A-Za-z][A-Za-z0-9-]*)?\b", output)
    if not match:
        raise ValueError(f"Cannot determine the LibreOffice version in {source}")
    return match.group().decode("ascii")


def resource_options(source, preview):
    """Redirect gettext and the localized registry layer for this process only."""
    config = source / "program" / ("fundamentalrc" if sys.platform == "linux" else "fundamental.ini")
    lines = config.read_text(encoding="utf-8-sig").splitlines()
    layers = next((line for line in lines if line.startswith("CONFIGURATION_LAYERS=")), "")
    layers, count = re.subn(r"(?<!\S)res:\S+", lambda _: "res:" + (preview / "registry").as_uri(), layers)
    if count != 1:
        raise ValueError(f"Expected one localized registry layer in {config}")
    try:
        relative = os.path.relpath(preview / "resource", source)
    except ValueError as error:
        raise ValueError("Choose --preview-dir on the same drive as LibreOffice.") from error
    return [
        "-env:BRAND_SHARE_RESOURCE_SUBDIR=" + quote(Path(relative).as_posix()),
        "-env:" + layers,
    ]


def write_file(destination, content):
    """Replace a preview file atomically after writing its complete contents."""
    with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as temporary:
        temporary.write(content)
    try:
        os.replace(temporary.name, destination)
    finally:
        Path(temporary.name).unlink(missing_ok=True)


def set_ui_language(profile, language):
    """Save the preview's UI selection separately from document and regional settings."""
    from lxml import etree

    if (profile / ".lock").exists():
        raise ValueError("Close the running preview before reusing its profile.")
    settings = profile / "user/registrymodifications.xcu"
    if settings.exists():
        root = etree.parse(str(settings)).getroot()
    else:
        settings.parent.mkdir(parents=True, exist_ok=True)
        root = etree.Element(OOR + "items", nsmap={"oor": OOR[1:-1]})

    path = "/org.openoffice.Office.Linguistic/General"
    prop = root.find(f"item[@{OOR}path='{path}']/prop[@{OOR}name='UILocale']")
    if prop is None:
        item = etree.SubElement(root, "item", {OOR + "path": path})
        prop = etree.SubElement(item, "prop", {OOR + "name": "UILocale"})
    prop.set(OOR + "op", "fuse")
    value = prop.find("value")
    if value is None:
        value = etree.SubElement(prop, "value")
    value.text = language
    write_file(settings, etree.tostring(root, encoding="UTF-8", xml_declaration=True))


def launch(source, preview, language, log=print):
    """Run Writer with the saved preview profile and session-specific temporary files."""
    executable = launcher(source)

    options = resource_options(source, preview)
    with tempfile.TemporaryDirectory(dir=preview, prefix="session-") as directory:
        profile = preview / "profile"
        if not (profile / "user/registrymodifications.xcu").exists():
            set_ui_language(profile, language)
        # Keep LibreOffice's temporary files with this session, including on restart.
        environment = dict(os.environ, TEMP=directory, TMP=directory, TMPDIR=directory)
        log(f"Preview profile: {profile}")
        log("Opening Writer. Close all preview windows to finish.")
        subprocess.run(
            [str(executable), *options, f"-env:UserInstallation={profile.as_uri()}",
             f"--language={language}", "--nologo", "--norestore", "--writer"],
            cwd=executable.parent, env=environment, check=True,
        )


def read_review(polib, review, language, include_fuzzy):
    """Compile module PO files and index matching registry translations."""
    messages = {}
    config = defaultdict(set)
    catalogs = sorted(review.rglob("*.po"))
    if not catalogs:
        raise ValueError(f"No review catalogs found in {review}")
    for path in catalogs:
        catalog = polib.pofile(str(path))
        declared = catalog.metadata.get("Language", "").replace("_", "-")
        if declared and declared.lower() != language.lower():
            raise ValueError(f"{path} declares {declared}. Select a single {language} PO tree with --po-dir.")
        if path.name == "messages.po":
            module = path.parent.name
            if module in messages:
                raise ValueError(f"Multiple messages.po catalogs for {module} in {review}")
            if include_fuzzy:
                for entry in catalog:
                    if entry.fuzzy:
                        entry.flags.remove("fuzzy")
            messages[module] = catalog.to_binary()
            continue
        for entry in catalog:
            if entry.obsolete or (not include_fuzzy and entry.fuzzy):
                continue
            context = (entry.msgctxt or "").split("\n")
            if len(context) == 4 and context[0].endswith(".xcu") and context[3] == "value.text":
                if entry.msgstr:
                    _, group, prop, _ = context
                    if path.parent.name == "fragments":
                        section = "Types" if path.stem == "types" else "Filters"
                        group = f"{section}.{group}"
                    config[group.lstrip("."), prop, entry.msgid].add(entry.msgstr)
    return messages, config


def xcd_values(tree, languages):
    """Yield each localized XML value with its package, node path and property."""
    for element in tree.iter("value"):
        if element.get(XML_LANG) not in languages or len(element):
            continue
        prop = element.getparent()
        if prop.tag != "prop":
            continue
        ancestors = list(prop.iterancestors(OOR + "component-data"))
        if not ancestors:
            continue
        component = ancestors[0]
        group = [component.get(OOR + "name")]
        group.extend(
            node.get(OOR + "name")
            for node in reversed(list(prop.iterancestors("node")))
        )
        yield (component.get(OOR + "package"), tuple(group), prop.get(OOR + "name")), element


def prepare_resources(source, preview, review, language, include_fuzzy, log=print):
    """Compile MO catalogs and merge matching XCD values in the preview directory."""
    try:
        import polib
        from lxml import etree
    except ImportError as error:
        raise ValueError("Install polib and lxml in the Python environment running this script.") from error

    mo_dir = source / "program/resource" / language.replace("-", "_") / "LC_MESSAGES"
    mo_files = sorted(mo_dir.glob("*.mo"))
    registry = source / REGISTRY_DIR
    xcd_files = [registry / "res" / f"{name}_{language}.xcd" for name in ("registry", "fcfg_langpack")]
    if not mo_files or not all(path.is_file() for path in xcd_files):
        raise ValueError(f"Missing UI resources for {language} in {source}. Check the installed language pack.")
    log(f"Compiling PO files in {review} (fuzzy entries {'included' if include_fuzzy else 'excluded'})")
    messages, config = read_review(polib, review, language, include_fuzzy)

    resources = {}
    mo_count = xcd_count = 0
    for path in mo_files:
        module = MODULES.get(path.stem, path.stem)
        content = messages.get(module)
        if content is None:
            content = path.read_bytes()
        else:
            mo_count += 1
        resources[path.relative_to(source / "program")] = content

    log("Updating menu, toolbar and file filter labels...")
    english = defaultdict(set)
    for path in sorted(registry.glob("*.xcd")) + sorted((registry / "res").glob("*_en-US.xcd")):
        for key, value in xcd_values(etree.parse(str(path)), (None, "en-US")):
            if value.text is not None:
                english[key].add(value.text)
    for path in xcd_files:
        tree = etree.parse(str(path))
        before = xcd_count
        for key, value in xcd_values(tree, (language,)):
            _, group, prop = key
            names = (".".join(group), ".".join(group[1:])) if path == xcd_files[1] else (".".join(group),)
            matches = set()
            for name in names:
                for text in english.get(key, ()):
                    matches.update(config.get((name, prop, text), ()))
            if len(matches) == 1:
                translation = matches.pop()
                if value.text != translation:
                    value.text = translation
                    xcd_count += 1
        resources[Path("registry/res") / path.name] = (
            etree.tostring(tree, encoding="UTF-8", xml_declaration=True)
            if xcd_count != before else path.read_bytes()
        )

    for relative, content in resources.items():
        destination = preview / relative
        if not destination.parent.resolve().is_relative_to(preview):
            raise ValueError(f"Resource resolves outside the preview: {destination}")
        if not destination.is_symlink() and destination.is_file() and destination.read_bytes() == content:
            continue
        destination.parent.mkdir(parents=True, exist_ok=True)
        write_file(destination, content)
    log(f"{mo_count:,} MO catalogs compiled, {xcd_count:,} XCD values changed in {preview}")


def run_preview(review, language, include_fuzzy, source=None, preview_dir=PREVIEW_DIR, log=print):
    """Run the same preview workflow from the command line and Tk."""
    language = language.replace("_", "-")
    if not re.fullmatch(r"[A-Za-z]{2,8}(?:-[A-Za-z0-9]{1,8})*", language):
        raise ValueError("Use a language tag such as kk or en-GB.")
    if sys.platform not in ("win32", "linux"):
        raise ValueError("This preview supports Windows and native Linux installations.")
    if not review.is_dir():
        raise ValueError(f"PO folder not found: {review}")
    source = (source or find_source()).resolve()
    log(f"Checking LibreOffice in {source}")
    version = release_version(source)
    log(f"LibreOffice {version} ({language})")
    preview = (preview_dir / version / language).resolve()
    if preview == source or source in preview.parents or preview in source.parents:
        raise ValueError("Choose a preview directory separate from LibreOffice.")
    prepare_resources(source, preview, review, language, include_fuzzy, log)
    launch(source, preview, language, log)


def main():
    """Generate preview resources and open Writer with the preview profile."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="Native LibreOffice installation directory")
    parser.add_argument("--preview-dir", "--install", type=Path, default=PREVIEW_DIR, help="Preview data root (default: .preview)")
    parser.add_argument("--lang", default="kk", help="Installed UI language tag, e.g. kk or en-GB (default: kk)")
    parser.add_argument("--po-dir", type=Path, default=REVIEW_DIR, help="One locale's PO tree (default: ../review)")
    parser.add_argument("--no-fuzzy", action="store_true", help="Exclude fuzzy PO translations")
    args = parser.parse_args()
    try:
        run_preview(args.po_dir, args.lang, not args.no_fuzzy, args.source, args.preview_dir,
                    log=lambda message: print(message, flush=True))
    except (ImportError, OSError, ValueError, SyntaxError, subprocess.SubprocessError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")


if __name__ == "__main__":
    main()
