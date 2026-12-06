---
trigger: model_decision
description: Load when designing or running Monte Carlo DFS contest simulations, calculating GPP leverage, scaling builds by contest size, or executing FanDuel Late Swap.
---

# GPP Game Theory, Monte Carlo Simulation & Late Swap Doctrine

## Simulation Mathematics (`src/sim/`)

1. **Marginals**: Fit right-skewed shifted lognormal distributions matching player mean, volatility, and prop-derived ceiling; cap tails at realistic football maxima.
2. **Thresholds**: Calibrate position-specific boom/bust thresholds dynamically from the slate (reject naive 5x fixed multipliers).
3. **Correlations**: Apply a verified positive semi-definite (PSD) Gaussian copula (Cholesky) encoding same-team QB-WR1/TE1/WR2/RB, opposing bring-back, and negative DEF-vs-offense correlations, mapping draws back to skewed marginals.
4. **Opponent Field**: Never normalize ownership to 100%. Fill scarce positions (DEF, TE) first. Enforce hard exposure tolerance bands (`min(2 pp, 15% relative)`, keeping `<1%` strictly `<1%`).
5. **Prize Sharing**: Apply expected duplication multiplicity `m >= 1.0` (derived from joint/product ownership) to split rank-band payouts realistically.

## Mandatory Pre-Export Validation Invariants

Every sim run MUST pass all 5 assertions in `tests/test_sim_invariants.py`:

1. **Conservation**: Entry-weighted mean simulated ROI across field `== -contest_rake`.
2. **Leverage**: Negative correlation between ownership and simulated ROI within each projected-score decile.
3. **Ownership Fidelity**: Every player's simulated field exposure sits within tolerance band.
4. **Marginal Integrity**: Simulated moments match fitted inputs and respect position maxima.
5. **Reproducibility**: Pinned seed produces bit-identical output.

## Contest-Size Scaling & Late Swap

- **Single-Entry**: High conviction core + 1–2 leverage pivots; avoid spray diversification.
- **3-Max**: 3 distinct game-script theses around a tight player pool.
- **20-Max / 150-Max MME**: Hard pre-build max exposure caps, unique-player rules, positive Leverage (`Optimal % - Projected Ownership %`), and simulated ROI ranking.
- **Late Swap (Unlocked Padlock Contests)**: Zero out variance on finished games; react strictly to confirmed official 4:05/4:25 PM ET or late CFB inactive/availability reports; pivot toward ceiling when trailing top-1% pace and toward floor protection when leading.
