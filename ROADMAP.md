# VAM Assistant — Roadmap

Planned features and active research items for future releases of **VAM Assistant**.

## Under Research / Next Up

### Scene → Preset Extractor (with CUA / CUAManager Auto-Trigger)
- [ ] **Offline `.vap` extraction from Scene `.json`**: Parse `Person` atoms directly from `.var` Scene JSON files inside the Vault without launching VaM or mounting packages.
  - Rewrite `SELF:/` asset references to `<SourceVarUID>:/` and track the source `.var` as a dependency.
  - Support multi-`Person` selection when a scene contains multiple characters.
  - Offer extraction modes: full appearance (with clothing/hair) vs look-only (strip clothing items and matching storables to reduce dependencies).
- [ ] **Hybrid `ParentLink` / `PhysicsLink` CUA extraction via `VaMVaultBridge.cs`**:
  - Detect CUA hair/accessory atoms attached to a `Person` atom in the scene.
  - Load the scene inside VaM via the sandbox-safe `VaMVaultBridge.cs` plugin, capture exact Unity bone-local `cuabLinkTo` transforms using Blazedust's `InverseTransformPoint` and `Quaternion.Inverse` math, and export to `Saves/PluginData/VaMVaultBridge/cua_extract_result.json`.
  - Optional: auto-offload the temporarily mounted scene package after extraction completes to keep `AddonPackages` clean.
- [ ] **Python post-processing & Blazedust CUAManager integration**:
  - Rewrite `SELF:/` → `<SourceVarUID>:/` in both the extracted `.vap` and the CUAManager preset.
  - Write the CUAManager preset (`"type": "linkedAsset"`) to `Custom/Scripts/Blazedust/CUAManager/presets/preset_<Name>.json` with matching thumbnail (`preset_<Name>.jpg`).
  - Write a zero-conflict external auto-load trigger file to `Saves/PluginData/Blazedust/CUAManager/options_VAMA_<Name>.json` using `"type": "CUAMPreset"` in `autoMorphLoaders`.
  - Support choosing an existing unique morph or auto-generating a tiny 0-delta dummy trigger morph (`VAMA_CUA_<Name>.vmi` + 4-byte `00 00 00 00` `.vmb` in `Custom/Atom/Person/Morphs/<female|male>/VAMA_Triggers/`), injected into the `.vap` at `value: "1"`.
  - Remind the user to reload CUAManager (or restart the VaM session) so newly written `options_VAMA_*.json` files take effect.
- [ ] **Saved Profiles CUA dependency chaining**:
  - Update `get_profile_deps_detail` and `mount_profile` to automatically resolve and mount `.var` dependencies referenced by any linked `options_VAMA_*.json` → `preset_*.json` CUAManager preset.

## Planned

### VAM PNG Character Cards (`vam-card-v1`)
- **Shareable PNG preset format**: Embed a zlib-compressed character `.vap` preset, metadata (name, author, notes), and full `.var` dependency manifest (with VaM Hub URLs, direct download links, and optional creator source notes) inside a standard PNG `zTXt` chunk (~7–12 KB overhead).
- **Drag-and-drop PNG import**:
  - Inspect card portrait, notes, and dependency status compared against the local `vault.db`.
  - One-click hardlink mounting for dependencies already in the Vault.
  - One-click download to `Install_New_Mods` for missing/older VaM Hub dependencies.
  - One-click install of the `.vap` and preview image into `Custom/Atom/Person/Appearance/` with optional VaM `RescanPackages()`.
- **Future extensions**:
  - Bundle CUAManager CUA presets and trigger morphs inside the PNG card for CUA-based characters.
  - Standalone client-side web decoder so users without VAM Assistant can extract `.vap` files and view dependency links.
