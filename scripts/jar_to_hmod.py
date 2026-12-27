#!/usr/bin/env python3
"""Best-effort Java mod asset/data carry into a Horizon content .hmod.
Java bytecode is never executed or translated; code behavior needs a Rust port.
"""
from __future__ import annotations
import json, re, shutil, subprocess, sys, zipfile, tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INPUT, OUTPUT, WORK = ROOT / "hmod-input", ROOT / "hmod-output", ROOT / "hmod-work"
PORTER = ROOT / "horizon-src" / "target" / "release" / "horizon-port-pack"

def run(args, cwd=None):
    print("+", " ".join(map(str, args)), flush=True)
    subprocess.run(list(map(str, args)), cwd=cwd, check=True)

def metadata(jar: Path):
    with zipfile.ZipFile(jar) as z:
        names = set(z.namelist())
        if "fabric.mod.json" in names:
            d = json.loads(z.read("fabric.mod.json"))
            return d.get("id"), str(d.get("version", "0.1.0")), d.get("name", d.get("id", jar.stem))
        for p in ("META-INF/neoforge.mods.toml", "META-INF/mods.toml"):
            if p in names:
                doc = tomllib.loads(z.read(p).decode("utf-8"))
                mods = doc.get("mods", [])
                if mods:
                    m = mods[0]
                    ver = str(m.get("version", "0.1.0")).replace("$" + "{file.jarVersion}", "0.1.0")
                    return m.get("modId") or m.get("mod_id"), ver, m.get("displayName") or m.get("modId") or jar.stem
        if "plugin.yml" in names or "paper-plugin.yml" in names:
            raise RuntimeError("Bukkit/Paper plugin JAR detected. Horizon's Java mod porter does not convert Paper plugins.")
    raise RuntimeError("No supported Fabric or Forge/NeoForge mod metadata found.")

def safe_id(value):
    value = re.sub(r"[^a-z0-9_]", "_", str(value or "").lower())
    value = re.sub(r"_+", "_", value).strip("_")
    if not re.fullmatch(r"[a-z0-9_]{1,64}", value):
        raise RuntimeError(f"Invalid mod id: {value!r}")
    return value


def horizon_version(value):
    """Normalize common mod versions to the three-component SemVer Horizon expects."""
    value = str(value or "0.1.0").strip()
    four_part = re.fullmatch(r"(0|[1-9][0-9]*)\\.(0|[1-9][0-9]*)\\.(0|[1-9][0-9]*)\\.([0-9]+)", value)
    if four_part:
        major, minor, patch, build = four_part.groups()
        return f"{major}.{minor}.{patch}+build.{build}"
    semver = re.fullmatch(
        r"(0|[1-9][0-9]*)\\.(0|[1-9][0-9]*)\\.(0|[1-9][0-9]*)(?:-([0-9A-Za-z.-]+))?(?:\\+([0-9A-Za-z.-]+))?",
        value,
    )
    if semver:
        return value
    raise RuntimeError(
        f"Source mod version {value!r} is not valid SemVer and cannot be safely written to horizon-mod.toml."
    )

def main(jar: Path):
    jar = jar.resolve()
    if not jar.is_file() or jar.suffix.lower() != ".jar":
        raise RuntimeError(f"Not a JAR: {jar}")
    modid, version, name = metadata(jar)
    modid = safe_id(modid)
    manifest_version = horizon_version(version)
    slug = re.sub(r"[^a-zA-Z0-9_.-]+", "-", jar.stem).strip(".-") or modid
    work, project = WORK / slug, OUTPUT / slug
    shutil.rmtree(work, ignore_errors=True)
    shutil.rmtree(project, ignore_errors=True)
    work.mkdir(parents=True, exist_ok=True)
    run([PORTER, "check", jar, work])
    carries = list(work.rglob("carry"))
    if not carries:
        raise RuntimeError("No portable assets/data were found; no .hmod created.")
    carry = carries[0]
    if not (carry / "assets").is_dir() and not (carry / "data").is_dir():
        raise RuntimeError("Code-only JAR: assets/data are absent; behavior needs a Rust rewrite.")
    project.mkdir(parents=True)
    for folder in ("assets", "data"):
        src = carry / folder
        if src.is_dir():
            shutil.copytree(src, project / folder, dirs_exist_ok=True)
    manifest = (
        f'id = "{modid}"\n'
        f'name = {json.dumps(str(name or modid))}\n'
        f'version = {json.dumps(manifest_version)}\n'
        'description = "Asset/data carry from a Java mod; Java code is not included."\n'
        'api = "0.2"\nside = "both"\ncapabilities = ["registries"]\n'
    )
    (project / "horizon-mod.toml").write_text(manifest, encoding="utf-8")
    run(["cargo", "horizon-mod", "build"], cwd=project)
    built = project / "target" / "horizon-mod" / f"{modid}.hmod"
    if not built.is_file():
        raise RuntimeError(f"Expected HMOD was not produced: {built}")
    run(["cargo", "horizon-mod", "check", built], cwd=project)
    final = OUTPUT / f"{modid}.hmod"
    shutil.copy2(built, final)
    report = {"jar": jar.name, "mod_id": modid, "name": name, "version": version, "horizon_version": manifest_version,
              "status": "CONTENT_ASSETS_BUILT_NOT_JAVA_BEHAVIOR",
              "note": "Only Horizon-supported assets/data were carried. Java gameplay logic was not converted.",
              "hmod": final.name}
    (OUTPUT / f"{slug}-report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))

if __name__ == "__main__":
    OUTPUT.mkdir(parents=True, exist_ok=True)
    jars = sorted(INPUT.glob("*.jar"))
    if not jars:
        note = "No .jar files found in hmod-input/. Upload a supported Fabric/Forge/NeoForge mod JAR and push the commit to run conversion."
        (OUTPUT / "NO_JARS.txt").write_text(note, encoding="utf-8")
        print(note)
        sys.exit(0)
    failed = 0
    for jar in jars:
        try:
            main(jar)
        except Exception as exc:
            failed += 1
            print(f"FAILED {jar.name}: {exc}", file=sys.stderr)
            (OUTPUT / f"{jar.stem}-FAILED.txt").write_text(str(exc), encoding="utf-8")
    if failed:
        sys.exit(1)
