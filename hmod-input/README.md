# HMOD input folder

Upload Java mod `.jar` files directly into this folder and commit/push them.

The **Java JAR to Horizon HMOD** GitHub Action runs automatically when files here change. Automatic runs are strict: if Horizon says the Java behavior cannot run, the workflow fails and does not publish a misleading HMOD. You can also run it manually from **Actions → Java JAR to Horizon HMOD (assets/data only) → Run workflow**. The manual `allow_assets_only` option deliberately permits a visuals/data-only package; it does not convert Java gameplay logic.

When it finishes, open the workflow run and download the **hmod-conversion-results** artifact.

## Building a native Horizon source HMOD

For the uploaded Proximity Voice project, add the original source archive as:

`hmod-input/proximity_voice-0.5.4.hmod`

Then commit it. The separate **Build Proximity Voice HMOD** workflow extracts the source project, installs Horizon's Rust builder and Linux audio headers, runs `cargo horizon-mod build`, and validates the generated package with `cargo horizon-mod check`. Download the artifact named **proximity-voice-0.5.4-build** from that workflow run.

This is a **native** Horizon mod, not a WebAssembly mod. Its source is packaged for the Horizon launcher to compile against the installed game build; the GitHub Linux build cannot prove it will run on every Starling device. It specifically targets Minecraft 26.3 and Plasmo Voice 2.x. It is not compatible with Simple Voice Chat unless separately ported.

## Limits

- Uses Horizon's `horizon-port-pack check` and `cargo horizon-mod build/check`.
- Supported metadata detection: Fabric, Quilt, Forge, and NeoForge JARs. The Horizon porter determines which assets/data can be carried.
- Java bytecode is never translated or executed. Events, commands, keybind handlers, GUIs, rendering hooks, mixins and custom gameplay behavior need a native Horizon/Rust implementation.
- The default workflow is strict and refuses to publish an HMOD when Horizon reports that the mod has no runnable port. `allow_assets_only` is an explicit opt-in for a visuals/data-only package.
- There is no universal converter for every mod loader, game version, or arbitrary Java behavior. Unsupported formats are reported instead of being claimed as converted.
- Bukkit/Paper plugin JARs are rejected. This repository's current Maven project is a Paper plugin, so its own plugin JAR cannot become a working Horizon mod through this pipeline.
- A successful content build does not mean all original Java features work. Read the JSON report in the artifact.

A workflow run with an empty folder validates that the Horizon tools install and the pipeline starts; it does not test conversion of a real mod JAR.

Version handling: four-component mod versions such as `26.4.0.1` are normalized to `26.4.0+build.1` for Horizon's SemVer manifest; the original version is retained in the report.
