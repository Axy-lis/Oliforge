# OliForge

OliForge is a target-agnostic scaffold for a UCLA COSMOS mini-protein binder-design side project. This repository does not run RFdiffusion, ProteinMPNN, or ColabFold yet. The current milestone focuses on:

- validating FASTA and structure inputs;
- preserving residue numbering through target preparation;
- exporting prepared target PDB files for binder-design tools;
- defining target and run configuration in YAML;
- emitting reproducible run manifests;
- packaging downstream RFdiffusion, ProteinMPNN, and ColabFold commands in dry-run/mock mode.

## Current CLI

```bash
python3 -m oliforge.cli audit
python3 -m oliforge.cli import-alphafold-server --bundle-dir path/to/af_bundle --target-id ala1_like --config-path configs/targets/ala1_like.yaml --model-index 0
python3 -m oliforge.cli validate-fasta path/to/target.fasta
python3 -m oliforge.cli validate-structure path/to/target.pdb --chain A
python3 -m oliforge.cli map-residues path/to/target.pdb --chain A --output residue_map.json
python3 -m oliforge.cli prepare-target --target-config configs/targets/alis.yaml
python3 -m oliforge.cli smoke-run --target-config configs/targets/alis.yaml --dry-run
```

## What Is Safe Right Now

- Repository and config scaffolding
- Environment audit
- FASTA validation
- PDB/mmCIF validation
- Residue mapping
- Hotspot validation against mapped or excluded residues
- Prepared target PDB export
- Dry-run run-package generation for RFdiffusion, ProteinMPNN, and ColabFold

## What Is Not Implemented Yet

- Local real RFdiffusion execution
- Local real ProteinMPNN execution
- Local real ColabFold/AlphaFold-Multimer execution
- Automated interface ranking across actual model outputs
- UI or presentation artifacts

## Notes

- Imported target configs preserve the full AlphaFold model by default and intentionally leave hotspots empty until you define them explicitly.
- The current primary target is `alis`; its first rerun uses the ectodomain crop `A76-A309` and hotspot patch `A195,A196,A197,A198,A200`.
- Every CLI command writes a manifest to `runs/` so you can track exactly what was attempted and what remains missing.
