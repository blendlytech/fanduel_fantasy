"""Positive Semi-Definite (PSD) Gaussian copula correlation engine."""

from __future__ import annotations

import numpy as np

from src.models import PlayerRecord
from src.sim.marginals import FittedMarginal


def _pair_correlation(a: PlayerRecord, b: PlayerRecord) -> float:
    """Return empirically calibrated latent Gaussian correlation between two players."""
    if a.player_id == b.player_id:
        return 1.0
    if a.game != b.game:
        return 0.0

    same_team = a.effective_team == b.effective_team
    pa, pb = a.position, b.position

    if same_team:
        pair = {pa, pb}
        if pair == {"QB", "WR"}:
            wr = a if pb == "QB" else b
            return 0.42 if wr.is_wr1 else 0.28
        if pair == {"QB", "TE"}:
            te = a if pb == "QB" else b
            return 0.31 if te.is_te1 else 0.20
        if pair == {"QB", "RB"}:
            return 0.05
        if pair == {"WR"}:
            return -0.06
        if pair == {"RB"}:
            return -0.15
        if pair == {"DEF", "RB"}:
            return 0.10
        if pair == {"WR", "TE"}:
            return -0.04
        return 0.0

    # Same game, opposing teams: shootouts & DEF negative correlations.
    pair = {pa, pb}
    if pair == {"QB"}:
        return 0.24
    if pair == {"QB", "WR"}:
        wr = a if pb == "QB" else b
        return 0.19 if wr.is_wr1 else 0.11
    if pair == {"QB", "TE"}:
        te = a if pb == "QB" else b
        return 0.14 if te.is_te1 else 0.08
    if pair == {"WR"} and a.is_wr1 and b.is_wr1:
        return 0.12
    if "DEF" in pair:
        other = b if pa == "DEF" else a
        if other.position == "QB":
            return -0.35
        if other.position == "RB":
            return -0.25
        if other.position in {"WR", "TE"}:
            return -0.20
        return -0.12
    return 0.0


def ensure_psd_correlation(matrix: np.ndarray, eps: float = 1e-6) -> np.ndarray:
    """Project an arbitrary symmetric matrix onto the PSD correlation manifold."""
    corr = 0.5 * (matrix + matrix.T)
    np.fill_diagonal(corr, 1.0)

    for _ in range(12):
        eigvals, eigvecs = np.linalg.eigh(corr)
        if float(eigvals.min()) >= eps:
            break
        clipped = np.maximum(eigvals, eps)
        corr = (eigvecs * clipped) @ eigvecs.T
        corr = 0.5 * (corr + corr.T)
        diag = np.sqrt(np.maximum(np.diag(corr), eps))
        corr = corr / np.outer(diag, diag)
        np.fill_diagonal(corr, 1.0)

    # Final safety ridge if numerical rounding sits right near eps.
    min_eig = float(np.linalg.eigvalsh(corr).min())
    if min_eig < eps:
        alpha = (eps - min_eig) + 1e-7
        corr = (corr + alpha * np.eye(corr.shape[0])) / (1.0 + alpha)
        np.fill_diagonal(corr, 1.0)
    return corr


def build_copula_cholesky(
    players: list[PlayerRecord], eps: float = 1e-6
) -> tuple[np.ndarray, np.ndarray]:
    """Build verified PSD correlation matrix and its Cholesky lower factor L."""
    n = len(players)
    raw = np.eye(n, dtype=float)
    for i in range(n):
        for j in range(i + 1, n):
            rho = _pair_correlation(players[i], players[j])
            if rho != 0.0:
                raw[i, j] = rho
                raw[j, i] = rho
    psd_corr = ensure_psd_correlation(raw, eps=eps)
    chol = np.linalg.cholesky(psd_corr)
    return psd_corr, chol


def sample_correlated_scores(
    marginals: list[FittedMarginal],
    cholesky_l: np.ndarray,
    players: list[PlayerRecord],
    n_sims: int,
    rng: np.random.Generator,
) -> np.ndarray:
    """Sample correlated fantasy scores preserving exact locked-game zero variance."""
    n_players = len(marginals)
    z_indep = rng.standard_normal((n_sims, n_players))
    z_corr = z_indep @ cholesky_l.T

    mu_vec = np.array([m.mu_log for m in marginals], dtype=float)
    sigma_vec = np.array([m.sigma_log for m in marginals], dtype=float)
    shift_vec = np.array([m.shift for m in marginals], dtype=float)
    max_vec = np.array([m.maximum for m in marginals], dtype=float)

    scores = np.minimum(shift_vec + np.exp(mu_vec + sigma_vec * z_corr), max_vec)

    for idx, player in enumerate(players):
        if player.game_locked and player.realized_points is not None:
            scores[:, idx] = float(player.realized_points)

    return scores
