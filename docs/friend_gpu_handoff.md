# Friend GPU Handoff

## Situation

Vinayan has prepared the ALA1-like target locally. The sequence and AlphaFold structure match exactly, and the current target site is the explicit `DKTGT` phosphorylation motif at residues `A311-A315`.

The Mac can validate and package the target, but real RFdiffusion and complex prediction need a Linux/NVIDIA GPU environment.

## Vinayan Does Locally

1. Run the dry run:

```bash
scripts/run_ala1_like_dry_run.sh
```

2. Build the GPU handoff package:

```bash
scripts/package_gpu_handoff.sh
```

3. Send this file to the friend:

```text
handoff/oliforge_ala1_like_gpu_handoff.tar.gz
```

4. Decide the first RFdiffusion binder length range before the friend runs the real job.

Current config intentionally has:

```yaml
design:
  rfdiffusion:
    binder_contig: null
```

For a tiny smoke test, choose one explicit range such as `60-80`, then edit `configs/targets/ala1_like.yaml`.

## Friend Does On Remote GPU Desktop

1. Confirm the machine has an NVIDIA GPU:

```bash
nvidia-smi
```

2. Use Linux, WSL2 Ubuntu, or a Docker environment with NVIDIA GPU access.

3. Unpack the handoff package:

```bash
mkdir -p oliforge_gpu
tar -xzf oliforge_ala1_like_gpu_handoff.tar.gz -C oliforge_gpu
cd oliforge_gpu
```

4. Install RFdiffusion following the official RosettaCommons instructions.

Important expected files after install:

```text
external/RFdiffusion/scripts/run_inference.py
external/RFdiffusion/models/ActiveSite_ckpt.pt
external/RFdiffusion/models/Complex_base_ckpt.pt
```

5. Install ProteinMPNN following the official ProteinMPNN instructions.

Important expected file after install:

```text
external/ProteinMPNN/protein_mpnn_run.py
```

6. Optional for the first pass: install ColabFold locally, or leave complex prediction for later.

Important expected command after install:

```bash
colabfold_batch --help
```

7. From the unpacked repo, run:

```bash
PYTHONPATH=src python3 -m oliforge.cli smoke-run --target-config configs/targets/ala1_like.yaml --dry-run --json
```

8. Open the newest generated RFdiffusion script:

```text
runs/<latest-smoke-run>/ala1_like/rfdiffusion/run_rfdiffusion.sh
```

9. If the script still reports blockers, fix those first.

10. Run the RFdiffusion script only after blockers are gone.

11. Send the generated RFdiffusion backbone PDB files back to Vinayan.

## Minimum First GPU Goal

Only generate `1-3` RFdiffusion backbones first. Do not start a large run until one small run works.

## What Comes Back To Vinayan

The friend should return:

```text
runs/<run-id>/ala1_like/rfdiffusion/backbones/*.pdb
runs/<run-id>/manifest.json
runs/<run-id>/ala1_like/rfdiffusion/rfdiffusion_plan.json
```

After that, Vinayan can continue with ProteinMPNN planning, sequence design, complex prediction, scoring, and presentation figures.

## Official References

- RFdiffusion: https://github.com/RosettaCommons/RFdiffusion
- ProteinMPNN: https://github.com/dauparas/ProteinMPNN
- ColabFold: https://github.com/sokrypton/ColabFold
