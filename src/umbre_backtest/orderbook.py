"""L2 order-book depth walking and slippage calculation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class DepthLevel:
    price: float
    size: float


@dataclass(frozen=True)
class FillResult:
    requested_shares: float
    filled_shares: float
    unfilled_shares: float
    best_price: float
    avg_fill_price: float
    worst_fill_price: float
    slippage: float
    total_notional: float

    @property
    def fully_filled(self) -> bool:
        return self.unfilled_shares <= 1e-9


def walk_orderbook_asks(levels: Iterable[DepthLevel], target_shares: float) -> FillResult:
    """Walk ascending L2 ask levels to compute realistic VWAP fill and depth slippage."""
    if target_shares <= 0:
        raise ValueError(f"target_shares must be positive, got {target_shares}")

    ordered = sorted(
        (lvl for lvl in levels if lvl.size > 0 and 0.0 < lvl.price < 1.0),
        key=lambda lvl: lvl.price,
    )
    if not ordered:
        return FillResult(
            requested_shares=target_shares,
            filled_shares=0.0,
            unfilled_shares=target_shares,
            best_price=0.0,
            avg_fill_price=0.0,
            worst_fill_price=0.0,
            slippage=0.0,
            total_notional=0.0,
        )

    best_price = ordered[0].price
    remaining = target_shares
    filled = 0.0
    notional = 0.0
    worst_price = best_price

    for level in ordered:
        take = min(remaining, level.size)
        notional += take * level.price
        filled += take
        remaining -= take
        worst_price = level.price
        if remaining <= 1e-9:
            remaining = 0.0
            break

    avg_fill = notional / filled if filled > 0 else 0.0
    return FillResult(
        requested_shares=target_shares,
        filled_shares=filled,
        unfilled_shares=remaining,
        best_price=best_price,
        avg_fill_price=avg_fill,
        worst_fill_price=worst_price,
        slippage=max(0.0, avg_fill - best_price),
        total_notional=notional,
    )
