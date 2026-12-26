"""Polymarket probability-dependent crypto fee helpers."""

from __future__ import annotations


def polymarket_crypto_taker_fee(
    price: float,
    shares: float,
    fee_rate: float = 0.25,
    exponent: int = 2,
) -> float:
    """Estimate Polymarket's probability-dependent crypto taker fee in USDC.

    Fees peak around p = 0.50 (~1.56% of notional at fee_rate=0.25, exponent=2)
    and taper smoothly toward $0.00 and $1.00.
    """
    if not (0.0 < price < 1.0):
        raise ValueError(f"Binary share price must be strictly between 0 and 1, got {price}")
    if shares < 0.0:
        raise ValueError(f"Shares must be non-negative, got {shares}")
    if fee_rate < 0.0:
        raise ValueError(f"Fee rate must be non-negative, got {fee_rate}")
    return shares * price * fee_rate * (price * (1.0 - price)) ** exponent


def breakeven_win_rate(entry_price: float, fee_per_share: float = 0.0) -> float:
    """Minimum binary win rate required for zero expected value on a $1.00 payoff."""
    if not (0.0 < entry_price < 1.0):
        raise ValueError(f"Entry price must be strictly between 0 and 1, got {entry_price}")
    return min(1.0, entry_price + fee_per_share)
