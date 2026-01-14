"""Use-cases (business logic) for ValutaTrade Hub.

This module implements:
- user registration and login
- portfolio loading/saving
- buy/sell simulation
- rate retrieval (cache + stub fallback)

Persistence is implemented using local JSON files under `data/`.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from ..decorators import log_action
from ..infra.database import DatabaseManager
from ..infra.settings import SettingsLoader
from .currencies import get_currency
from .exceptions import ApiRequestError, InsufficientFundsError
from .models import Portfolio, TradeResult, User
from .utils import (
    RateInfo,
    format_dt,
    generate_salt,
    is_rate_fresh,
    now_utc,
    parse_dt,
    pseudo_hash_password,
    validate_amount,
    validate_currency_code,
    validate_password,
    validate_username,
)

USERS_FILE = "users.json"
PORTFOLIOS_FILE = "portfolios.json"
RATES_FILE = "rates.json"
SESSION_FILE = "session.json"

STUB_RATES_USD: dict[str, float] = {
    "USD_USD": 1.0,
    "EUR_USD": 1.0786,
    "BTC_USD": 59337.21,
    "RUB_USD": 0.01016,
    "ETH_USD": 3720.00,
}

def _seconds(value: int) -> timedelta:
    """Convert seconds int to timedelta."""
    return timedelta(seconds=int(value))


def _load_users_raw() -> list[dict]:
    """Load raw users list from storage.

    Returns:
        list[dict]: Users list (possibly empty).
    """
    db = DatabaseManager()
    return db.read(USERS_FILE, default=[])


def _save_users_raw(users: list[dict]) -> None:
    """Save raw users list to storage.

    Args:
        users: Users list to persist.
    """
    DatabaseManager().write(USERS_FILE, users)


def _load_portfolios_raw() -> list[dict]:
    """Load raw portfolios list from storage.

    Returns:
        list[dict]: Portfolios list (possibly empty).
    """
    return DatabaseManager().read(PORTFOLIOS_FILE, default=[])


def _save_portfolios_raw(portfolios: list[dict]) -> None:
    """Save raw portfolios list to storage.

    Args:
        portfolios: Portfolios list to persist.
    """
    DatabaseManager().write(PORTFOLIOS_FILE, portfolios)


def _load_rates_raw() -> dict:
    """Load raw rates dict from storage.

    Returns:
        dict: Rates dict (possibly empty).
    """
    data = DatabaseManager().read(RATES_FILE, default={})
    # Normalize legacy format to dict
    return data or {}


def _save_rates_raw(rates: dict) -> None:
    """Save raw rates dict to storage.

    Args:
        rates: Rates dict to persist.
    """
    # Persist in latest snapshot format if possible.
    if "pairs" in rates and isinstance(rates["pairs"], dict):
        DatabaseManager().write(RATES_FILE, rates)
    else:
        # Backward-compat: wrap legacy flat keys under "pairs".
        pairs = {k: v for k, v in rates.items() if isinstance(v, dict) and "rate" in v}
        last_refresh = rates.get("last_refresh")
        DatabaseManager().write(RATES_FILE, {"pairs": pairs, "last_refresh": last_refresh})


def _load_session_raw() -> dict | None:
    """Load session info from storage.

    Returns:
        dict | None: Session dict if exists.
    """
    data = DatabaseManager().read(SESSION_FILE, default=None)
    if not data:
        return None
    return data


def _save_session_raw(session: dict) -> None:
    """Save session info to storage.

    Args:
        session: Session dict to persist.
    """
    DatabaseManager().write(SESSION_FILE, session)


def _clear_session() -> None:
    """Remove session file if it exists."""
    DatabaseManager().write(SESSION_FILE, {})


def _find_user_by_username(users: list[dict], username: str) -> dict | None:
    """Find user dict by username.

    Args:
        users: Raw users list.
        username: Username to search.

    Returns:
        dict | None: Found user dict or None.
    """
    username = username.strip()
    for u in users:
        if u.get("username") == username:
            return u
    return None


def _find_user_by_id(users: list[dict], user_id: int) -> dict | None:
    """Find user dict by user_id."""
    for u in users:
        if int(u.get("user_id")) == int(user_id):
            return u
    return None


def _find_portfolio_by_user_id(portfolios: list[dict], user_id: int) -> dict | None:
    """Find portfolio dict by user_id."""
    for p in portfolios:
        if int(p.get("user_id")) == int(user_id):
            return p
    return None


def _next_user_id(users: list[dict]) -> int:
    """Generate next user id (auto-increment)."""
    if not users:
        return 1
    return max(int(u.get("user_id", 0)) for u in users) + 1


def _get_logged_in_user_id() -> int | None:
    """Return logged-in user id from session file."""
    session = _load_session_raw()
    if not session:
        return None
    try:
        return int(session["user_id"])
    except Exception:
        return None


def require_login() -> int:
    """Ensure there is an active session.

    Returns:
        int: Logged-in user id.

    Raises:
        ValueError: If no user is logged in.
    """
    user_id = _get_logged_in_user_id()
    if user_id is None:
        raise ValueError("Сначала выполните login")
    return user_id


@log_action("REGISTER")
def register(username: str, password: str) -> str:
    """Register a new user and create an initial portfolio.

    Args:
        username: Desired username (must be unique).
        password: Plain password (len >= 4).

    Returns:
        str: Success message for CLI output.

    Raises:
        ValueError: If validation fails or username is taken.
    """
    username = validate_username(username)
    password = validate_password(password)

    users = _load_users_raw()
    if _find_user_by_username(users, username) is not None:
        raise ValueError(f"Имя пользователя '{username}' уже занято")

    user_id = _next_user_id(users)
    salt = generate_salt()
    hashed_password = pseudo_hash_password(password, salt)
    reg_date = now_utc()

    user = User(
        user_id=user_id,
        username=username,
        hashed_password=hashed_password,
        salt=salt,
        registration_date=reg_date,
    )
    users.append(user.to_json())
    _save_users_raw(users)

    settings = SettingsLoader()
    base_currency = settings.default_base_currency()
    get_currency(base_currency)
    initial_balance = settings.initial_usd_balance()

    portfolios = _load_portfolios_raw()
    portfolios.append(
        {
            "user_id": user_id,
            "wallets": {base_currency: {"balance": initial_balance}},
        }
    )
    _save_portfolios_raw(portfolios)

    return (
        f"Пользователь '{username}' зарегистрирован (id={user_id}). "
        f"Войдите: login --username {username} --password ****"
    )


@log_action("LOGIN")
def login(username: str, password: str) -> str:
    """Log in user and persist session.

    Args:
        username: Username.
        password: Plain password.

    Returns:
        str: Success message for CLI output.

    Raises:
        ValueError: If user not found or password mismatch.
    """
    username = validate_username(username)
    password = validate_password(password)

    users = _load_users_raw()
    raw = _find_user_by_username(users, username)
    if raw is None:
        raise ValueError(f"Пользователь '{username}' не найден")

    user = User.from_json(raw)
    if not user.verify_password(password):
        raise ValueError("Неверный пароль")

    _save_session_raw(
        {"user_id": user.user_id, "username": user.username, "logged_in_at": format_dt(now_utc())}
    )
    return f"Вы вошли как '{user.username}'"


def get_current_user() -> User:
    """Return currently logged-in user.

    Returns:
        User: Current user.

    Raises:
        ValueError: If no user is logged in.
    """
    user_id = require_login()
    users = _load_users_raw()
    raw = _find_user_by_id(users, user_id)
    if raw is None:
        _clear_session()
        raise ValueError("Сначала выполните login")
    return User.from_json(raw)


def get_current_portfolio() -> Portfolio:
    """Return portfolio of the current user.

    Returns:
        Portfolio: Current user's portfolio.

    Raises:
        ValueError: If no user is logged in.
    """
    user = get_current_user()
    portfolios = _load_portfolios_raw()
    raw = _find_portfolio_by_user_id(portfolios, user.user_id)
    if raw is None:
        raw = {"user_id": user.user_id, "wallets": {}}
        portfolios.append(raw)
        _save_portfolios_raw(portfolios)
    return Portfolio.from_json(user=user, data=raw)


def save_portfolio(portfolio: Portfolio) -> None:
    """Persist portfolio to storage.

    Args:
        portfolio: Portfolio to save.
    """
    portfolios = _load_portfolios_raw()
    raw = _find_portfolio_by_user_id(portfolios, portfolio.user_id)
    if raw is None:
        portfolios.append(portfolio.to_json())
    else:
        raw["wallets"] = portfolio.to_json()["wallets"]
    _save_portfolios_raw(portfolios)


def _rate_key(frm: str, to: str) -> str:
    """Build rate key like 'BTC_USD'."""
    return f"{frm}_{to}"


def _extract_rate(rates_raw: dict, frm: str, to: str) -> RateInfo | None:
    """Extract rate info from raw rates dict."""
    key = _rate_key(frm, to)
    pairs = rates_raw.get("pairs") if isinstance(rates_raw, dict) else None
    if isinstance(pairs, dict):
        entry = pairs.get(key)
    else:
        entry = rates_raw.get(key)
    if not isinstance(entry, dict):
        return None
    rate = entry.get("rate")
    updated_at = entry.get("updated_at")
    if rate is None or updated_at is None:
        return None
    try:
        return RateInfo(rate=float(rate), updated_at=parse_dt(str(updated_at)))
    except Exception:
        return None


def _set_rate(rates_raw: dict, frm: str, to: str, rate: float, updated_at: datetime) -> None:
    """Set rate in raw rates dict."""
    rates_raw.setdefault("pairs", {})
    pairs = rates_raw["pairs"]
    if not isinstance(pairs, dict):
        pairs = {}
        rates_raw["pairs"] = pairs
    pairs[_rate_key(frm, to)] = {
        "rate": float(rate),
        "updated_at": format_dt(updated_at),
        "source": "Stub",
    }


def _resolve_rate_with_stub(frm: str, to: str) -> float | None:
    """Resolve rate using stub table.

    Args:
        frm: Source currency.
        to: Target currency.

    Returns:
        float | None: Rate if resolvable, otherwise None.
    """
    direct_key = _rate_key(frm, to)
    if direct_key in STUB_RATES_USD:
        return float(STUB_RATES_USD[direct_key])

    inv_key = _rate_key(to, frm)
    if inv_key in STUB_RATES_USD and float(STUB_RATES_USD[inv_key]) != 0:
        return 1.0 / float(STUB_RATES_USD[inv_key])

    if frm != "USD" and to != "USD":
        a = _resolve_rate_with_stub(frm, "USD")
        b = _resolve_rate_with_stub("USD", to)
        if a is not None and b is not None:
            return a * b
    return None


def get_rate(frm: str, to: str) -> RateInfo:
    """Get current conversion rate from one currency to another.

    The function first tries to use cached values from `data/rates.json` if they are fresh.
    Otherwise it falls back to stub rates and updates the cache.

    Args:
        frm: Source currency.
        to: Target currency.

    Returns:
        RateInfo: Rate and update timestamp.

    Raises:
        CurrencyNotFoundError: If currency code is not registered.
        ApiRequestError: If rate is not available or update failed.
    """
    frm = validate_currency_code(frm)
    to = validate_currency_code(to)
    get_currency(frm)
    get_currency(to)

    if frm == to:
        return RateInfo(rate=1.0, updated_at=now_utc())

    rates_raw = _load_rates_raw()
    settings = SettingsLoader()
    ttl = max(0, settings.rates_ttl_seconds())

    cached = _extract_rate(rates_raw, frm, to)
    if cached and is_rate_fresh(cached.updated_at, max_age=_seconds(ttl)):
        return cached

    inv_cached = _extract_rate(rates_raw, to, frm)
    if (
        inv_cached
        and is_rate_fresh(inv_cached.updated_at, max_age=_seconds(ttl))
        and inv_cached.rate != 0
    ):
        return RateInfo(rate=1.0 / inv_cached.rate, updated_at=inv_cached.updated_at)

    rate = _resolve_rate_with_stub(frm, to)
    if rate is None:
        raise ApiRequestError(f"Курс {frm}->{to} недоступен")

    updated_at = now_utc()
    _set_rate(rates_raw, frm, to, rate, updated_at)
    if rate != 0:
        _set_rate(rates_raw, to, frm, 1.0 / rate, updated_at)
    rates_raw["last_refresh"] = format_dt(updated_at)
    _save_rates_raw(rates_raw)

    return RateInfo(rate=rate, updated_at=updated_at)


def show_portfolio(base_currency: str = "USD") -> str:
    """Render portfolio view for CLI.

    Args:
        base_currency: Currency code to show totals in.

    Returns:
        str: Human-readable portfolio output.

    Raises:
        ValueError: If user is not logged in or base currency is invalid.
    """
    base_currency = validate_currency_code(base_currency)
    get_currency(base_currency)
    portfolio = get_current_portfolio()

    wallets = portfolio.wallets
    if not wallets:
        return f"Портфель пользователя '{portfolio.user.username}' пуст. Добавьте валюту через buy."

    lines: list[str] = []
    lines.append(f"Портфель пользователя '{portfolio.user.username}' (база: {base_currency}):")

    total = 0.0
    for code in sorted(wallets.keys()):
        w = wallets[code]
        if code == base_currency:
            value = w.balance
        else:
            ri = get_rate(code, base_currency)
            value = w.balance * ri.rate
        total += value
        line = f"- {code}: {w.balance:.4f}  -> {value:,.2f} {base_currency}".replace(
            ",", " "
        )
        lines.append(line)

    lines.append("---------------------------------")
    lines.append(f"ИТОГО: {total:,.2f} {base_currency}".replace(",", " "))
    return "\n".join(lines)


@log_action("BUY", verbose=True)
def buy(currency: str, amount: Any, base_currency: str = "USD") -> TradeResult:
    """Buy currency using base currency funds.

    Buying increases `currency` wallet balance and decreases `base_currency` wallet balance
    by `amount * rate`.

    Args:
        currency: Currency code to buy.
        amount: Amount of currency to buy (> 0).
        base_currency: Base currency to pay with (default USD).

    Returns:
        TradeResult: Trade summary object.

    Raises:
        ValueError: If not logged in, invalid input, rate unavailable, or insufficient funds.
    """
    currency = validate_currency_code(currency)
    base_currency = validate_currency_code(base_currency)
    get_currency(currency)
    get_currency(base_currency)
    amount_f = validate_amount(amount)

    portfolio = get_current_portfolio()

    wallet = portfolio.get_wallet(currency)
    if wallet is None:
        wallet = portfolio.add_currency(currency)

    usd_wallet = portfolio.get_wallet(base_currency)
    if usd_wallet is None:
        usd_wallet = portfolio.add_currency(base_currency)

    rate_info = get_rate(currency, base_currency)
    cost = amount_f * rate_info.rate

    before = wallet.balance

    if cost > 0:
        if usd_wallet.balance < cost:
            raise InsufficientFundsError(
                available=usd_wallet.balance,
                required=cost,
                code=base_currency,
            )
        usd_wallet.withdraw(cost)
    wallet.deposit(amount_f)

    save_portfolio(portfolio)

    after = wallet.balance
    return TradeResult(
        currency=currency,
        amount=amount_f,
        rate=rate_info.rate,
        base_currency=base_currency,
        wallet_before=before,
        wallet_after=after,
        estimated_base_value=cost,
    )


@log_action("SELL", verbose=True)
def sell(currency: str, amount: Any, base_currency: str = "USD") -> TradeResult:
    """Sell currency and receive base currency funds.

    Selling decreases `currency` wallet balance and increases `base_currency` wallet balance
    by `amount * rate`.

    Args:
        currency: Currency code to sell.
        amount: Amount of currency to sell (> 0).
        base_currency: Base currency to receive (default USD).

    Returns:
        TradeResult: Trade summary object.

    Raises:
        ValueError: If not logged in or wallet is missing.
        InsufficientFundsError: If there are not enough funds.
        CurrencyNotFoundError: If currency code is not registered.
        ApiRequestError: If rate is unavailable.
    """
    currency = validate_currency_code(currency)
    base_currency = validate_currency_code(base_currency)
    get_currency(currency)
    get_currency(base_currency)
    amount_f = validate_amount(amount)

    portfolio = get_current_portfolio()
    wallet = portfolio.get_wallet(currency)
    if wallet is None:
        raise ValueError(
            f"У вас нет кошелька '{currency}'. "
            "Добавьте валюту: она создаётся автоматически при первой покупке."
        )

    usd_wallet = portfolio.get_wallet(base_currency)
    if usd_wallet is None:
        usd_wallet = portfolio.add_currency(base_currency)

    rate_info = get_rate(currency, base_currency)
    revenue = amount_f * rate_info.rate

    before = wallet.balance

    wallet.withdraw(amount_f)
    usd_wallet.deposit(revenue)

    save_portfolio(portfolio)

    after = wallet.balance
    return TradeResult(
        currency=currency,
        amount=amount_f,
        rate=rate_info.rate,
        base_currency=base_currency,
        wallet_before=before,
        wallet_after=after,
        estimated_base_value=revenue,
    )


def get_rate_text(frm: str, to: str) -> str:
    """Render rate info for CLI.

    Args:
        frm: Source currency.
        to: Target currency.

    Returns:
        str: Human-readable output containing direct and inverse rates.

    Raises:
        ValueError: If currency codes are invalid or rate is unavailable.
    """
    frm = validate_currency_code(frm)
    to = validate_currency_code(to)

    def _fmt_rate(rate: float) -> str:
        # Keep small rates readable (e.g. USD->BTC) and large rates compact (e.g. BTC->USD).
        if rate == 0:
            return "0"
        if abs(rate) < 0.01:
            return f"{rate:.8f}"
        if abs(rate) < 1000:
            return f"{rate:.6f}".rstrip("0").rstrip(".")
        return f"{rate:,.2f}".replace(",", " ")

    ri = get_rate(frm, to)
    inv = get_rate(to, frm)

    updated = ri.updated_at.astimezone(UTC).strftime("%Y-%m-%d %H:%M:%S")
    lines = [
        f"Курс {frm}->{to}: {_fmt_rate(ri.rate)} (обновлено: {updated})",
        f"Обратный курс {to}->{frm}: {_fmt_rate(inv.rate)}",
    ]
    return "\n".join(lines)



