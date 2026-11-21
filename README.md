# Instrumented seats

Rebuild kit, not a running platform.

Laflamme's AC1-LLM / Laflamme-3T essays described a loop and did not ship a
codebase. This laboratory rebuilt that loop clean-room for the replication
papers, then added measurement around an ordinary tool-using LLM. Anyone
repeating the work should do the same: read the papers, wire a generic
LLM + tools loop, drop these modules onto it. They should not receive a
copy of the golden box.

Not a consciousness claim. No Ψ* crossing, no Landauer accounting, no P3.
Nothing here is Lark's source. Nothing here is the live Husk host, panel,
registry, secrets, or model weights.

## Papers

- Wilson, G. (2026). *A Controlled Replication of a Self-Model Loop for Language-Model Agents: Controls, Confounds, and Finite-Horizon Path Dependence* (v1.1). https://doi.org/10.5281/zenodo.22236002
- Wilson, G. (2026). *A Controlled Replication of a Self-Model Loop for Language-Model Agents: Calibration, Causal Attribution, and Closed-Loop Hysteresis* (v1.0, archived). https://doi.org/10.5281/zenodo.22214088
- Wilson, G. (2026). *Instrumented Tool Agents Are Not a Different Kind of Mind*. https://doi.org/10.5281/zenodo.22947510
- Wilson, G. (2026). *Persistence Without Improvement: A Negative Result from Three Self-Modelling LLM Agents*. https://doi.org/10.5281/zenodo.24414455

Replication experiment code (E1–E6, frozen):
https://github.com/reps9960/ac1-loop-replication

## What you have to bring

You already need what we needed before these files existed:

1. Any OpenAI-compatible `/v1/chat/completions` endpoint.
2. A tool loop (ReAct / function-calling). This repo does not include one.
3. Somewhere to persist small JSON files.
4. Your own seats, names, and policy.

Then attach the modules below. Paths are environment variables, not a LAN.

## Modules

See `instruments/`. `nskill_base.py` is a stub. Write your own catalogue.

## What is not here (on purpose)

`.env`, API keys, mail, Apify, rummy, control-panel HTML, `graph.db`, live
state files, systemd units, model weights, operator IPs.

## Environment

```
export SELF_STATE_DIR=./data/self_state
export PEP_DIR=./data/pep
export GRAPH_DB=./data/graph.db
export OPENAI_BASE_URL=http://127.0.0.1:8001/v1
export OPENAI_MODEL=your-model
export HUSK_URL=http://127.0.0.1:8080
```

See `examples/four_arm.md` for the contrast specified in 22947510.

License: MIT.
