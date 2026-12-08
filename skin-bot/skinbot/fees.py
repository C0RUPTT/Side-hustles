"""All-in fee math: what you actually keep, and what a deal must clear."""

from __future__ import annotations

from .config import VenueFees


def buy_cost(price: float, fees: VenueFees) -> float:
    return price * (1.0 + fees.buy_fee)


def net_proceeds(sell_price: float, fees: VenueFees) -> float:
    """Cash in your bank after the sale fee and the payout fee."""
    after_sale = sell_price * (1.0 - fees.sell_fee_for(sell_price))
    return after_sale * (1.0 - fees.withdraw_fee)


def break_even_sell_price(cost: float, fees: VenueFees) -> float:
    """Lowest sell price that returns your cost after all fees."""
    keep = (1.0 - fees.sell_fee) * (1.0 - fees.withdraw_fee)
    price = cost / keep
    # If the high-value tier applies at that price, recompute with its fee.
    if fees.sell_fee_for(price) != fees.sell_fee:
        keep = (1.0 - fees.sell_fee_for(price)) * (1.0 - fees.withdraw_fee)
        price = cost / keep
    return price


def max_buy_price(
    expected_sell_price: float, fees_sell: VenueFees, fees_buy: VenueFees, min_margin: float, risk_charge: float = 0.0
) -> float:
    """Highest price worth paying to hit min_margin after fees and risk.

    Used for placing buy orders: bid = this value (rounded down).
    """
    proceeds = net_proceeds(expected_sell_price, fees_sell) - risk_charge
    return max(0.0, proceeds / ((1.0 + min_margin) * (1.0 + fees_buy.buy_fee)))
